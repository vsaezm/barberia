"""Valida Swarm manager/worker dentro de nodos DinD propios; no modifica Swarm host."""
import argparse
import concurrent.futures
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import statistics
import subprocess
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence/phase09"
LOCAL = ROOT / ".local/phase09"
PROJECT = "barberia-eft-phase09"
STACK = "eft09"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--docker", default="docker")
    parser.add_argument("--resume-finalize", action="store_true", help="Completar sólo limpieza/evidencias después del fallo conocido al parsear HTTP 204")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, BARBERIA_EFT_WORKSPACE=str(ROOT))
    outer = [args.docker, "--context", "desktop-linux"]
    checks, loads = [], []
    result = {"phase": "09", "startedAtUtc": datetime.now(timezone.utc).isoformat(),
              "status": "RUNNING", "checks": checks, "loads": loads}
    if args.resume_finalize:
        previous = json.loads((OUT / "result.json").read_text(encoding="utf-8"))
        if previous.get("status") != "FAILED" or "not enough values to unpack" not in previous.get("error", "") or len(previous.get("loads", [])) != 3:
            raise RuntimeError("No existe el resultado recuperable esperado; no se omitirán pruebas")
        (OUT / "result-before-cleanup-fix.json").write_text(json.dumps(previous, indent=2, ensure_ascii=False), encoding="utf-8")
        checks.extend(previous["checks"])
        loads.extend(previous["loads"])
        result["startedAtUtc"] = previous["startedAtUtc"]
        result["resumedAtUtc"] = datetime.now(timezone.utc).isoformat()
        result["resolvedHarnessIssue"] = "Parser HTTP 204 sin cuerpo; se retienen las pruebas aprobadas y se completa sólo limpieza/evidencias."

    def run(command, log=None, input=None):
        completed = subprocess.run(command, cwd=ROOT, env=env, input=input,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if log:
            (OUT / log).write_text(completed.stdout + completed.stderr, encoding="utf-8")
        if completed.returncode:
            # No registra argumentos que puedan contener un token Swarm o secreto.
            raise RuntimeError(f"Comando Docker falló ({completed.returncode}): {completed.stderr[-2000:]}")
        return completed.stdout.strip()

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        if name not in checks:
            checks.append(name)
        print("PASS:", name, flush=True)

    compose = outer + ["compose", "-p", PROJECT, "-f", str(ROOT / "compose.phase09-nodes.yml")]
    nodes = {}
    try:
        before = run(outer + ["info", "--format", "{{.Swarm.LocalNodeState}}"])
        for role in ("manager", "worker"):
            cid = run(compose + ["ps", "-q", role])
            if not cid:
                raise RuntimeError("Inicie primero compose.phase09-nodes.yml")
            info = json.loads(run(outer + ["inspect", cid]))[0]
            owner = info["Config"]["Labels"].get("com.docker.compose.project.working_dir", "")
            check(f"Nodo {role} pertenece al workspace", owner.replace("\\", "/").lower() == str(ROOT).replace("\\", "/").lower())
            nodes[role] = cid

        def node(role, *command, **kwargs):
            return run(outer + ["exec", "-i", nodes[role], "docker"] + list(command), **kwargs)

        if args.resume_finalize:
            cid = node("manager", "ps", "-q", "--filter", "label=com.docker.swarm.service.name=eft09_api").splitlines()[0]
            def endpoint(method, url, expected):
                text = node("manager", "exec", cid, "curl", "-sS", "--max-time", "15", "-X", method, "-w", "\n%{http_code}", url)
                body, _, code = text.rpartition("\n")
                if int(code) != expected:
                    raise AssertionError(f"HTTP {code}, esperado {expected}")
                return json.loads(body) if body else None
            barbers = endpoint("GET", "http://api:8080/api/barberos", 200)
            check("Borrado de datos propios confirmado tras HTTP 204", not any(b["nombre"].startswith("phase09-") for b in barbers))
            endpoint("DELETE", "http://notificaciones:8081/api/notificaciones/1/lectura", 204)
            endpoint("GET", "http://notificaciones:8081/api/notificaciones/1/lectura", 404)
            check("Parser 204 corregido y limpieza de lectura confirmada", True)
            node("manager", "stack", "services", STACK, log="services-final.txt")
            node("manager", "stack", "ps", "--no-trunc", STACK, log="tasks-final.txt")
            node("manager", "node", "ls", log="nodes-final.txt")
            services = [json.loads(line) for line in node("manager", "stack", "services", STACK, "--format", "{{json .}}").splitlines()]
            check("Stack final 2 API, 1 PostgreSQL y 1 notificaciones", {s["Name"]: s["Replicas"] for s in services} == {"eft09_api": "2/2", "eft09_db": "1/1", "eft09_notificaciones": "1/1"})
            check("Modo Swarm del motor principal sin cambios", before == "inactive")
            result["status"] = "PASS"
            return

        manager_ip = json.loads(run(outer + ["inspect", nodes["manager"]]))[0]["NetworkSettings"]["Networks"][PROJECT + "_control"]["IPAddress"]
        if node("manager", "info", "--format", "{{.Swarm.LocalNodeState}}") == "inactive":
            node("manager", "swarm", "init", "--advertise-addr", manager_ip)
        if node("worker", "info", "--format", "{{.Swarm.LocalNodeState}}") == "inactive":
            token = node("manager", "swarm", "join-token", "-q", "worker")
            node("worker", "swarm", "join", "--token", token, manager_ip + ":2377")
        worker_id = node("worker", "info", "--format", "{{.Swarm.NodeID}}")
        check("Worker integrado al manager propio", bool(node("manager", "node", "inspect", worker_id)))
        node("manager", "node", "ls", log="nodes.txt")

        images = ["barberia-eft-phase08-api:local", "barberia-eft-phase08-notificaciones:local", "postgres:16-alpine"]
        sources = json.loads(run(outer + ["image", "inspect"] + images))
        ids = [i["Id"] for i in sources]
        marker = LOCAL / "loaded-images.json"
        if not marker.exists() or json.loads(marker.read_text()) != ids:
            archive = LOCAL / "images.tar"
            run(outer + ["image", "save", "-o", str(archive)] + images)
            for role in nodes:
                # DinD monta su propio namespace: streaming evita docker cp sobre mounts internos.
                with archive.open("rb") as stream, (OUT / f"images-{role}.txt").open("wb") as log:
                    loaded = subprocess.run(outer + ["exec", "-i", nodes[role], "docker", "image", "load"],
                        stdin=stream, stdout=log, stderr=subprocess.STDOUT,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                if loaded.returncode:
                    raise RuntimeError(f"No se pudieron cargar las imágenes en {role}")
            marker.write_text(json.dumps(ids), encoding="utf-8")
        check("Imágenes de Fase 08 reutilizadas en ambos nodos", all(node(role, "image", "inspect", image) for role in nodes for image in images))

        secret_name = PROJECT + "-db-password"
        secret_file = LOCAL / "db_password"
        if secret_name not in node("manager", "secret", "ls", "--format", "{{.Name}}").splitlines():
            if not secret_file.exists():
                secret_file.write_text(secrets.token_hex(32), encoding="utf-8")
            node("manager", "secret", "create", secret_name, "-", input=secret_file.read_text())
        run(outer + ["exec", "-i", nodes["manager"], "sh", "-c", "cat > /tmp/eft09-stack.yml"],
            input=(ROOT / "stack.phase09.yml").read_text(encoding="utf-8"))
        node("manager", "stack", "config", "-c", "/tmp/eft09-stack.yml", log="stack-rendered.yml")
        node("manager", "stack", "deploy", "--resolve-image", "never", "-c", "/tmp/eft09-stack.yml", STACK, log="stack-deploy.txt")

        def wait(replicas):
            for _ in range(120):
                services = [json.loads(line) for line in node("manager", "stack", "services", STACK, "--format", "{{json .}}").splitlines()]
                expected = {STACK + "_db": "1/1", STACK + "_api": f"{replicas}/{replicas}", STACK + "_notificaciones": "1/1"}
                if {s["Name"]: s["Replicas"] for s in services} == expected:
                    containers = []
                    for role in nodes:
                        cids = node(role, "ps", "-q", "--filter", f"label=com.docker.stack.namespace={STACK}").splitlines()
                        if cids:
                            containers += json.loads(node(role, "inspect", *cids))
                    if len(containers) == replicas + 2 and all(c["State"].get("Health", {}).get("Status") == "healthy" for c in containers):
                        return
                time.sleep(2)
            node("manager", "stack", "ps", "--no-trunc", STACK, log="failed-tasks.txt")
            raise TimeoutError("Stack no converge con healthchecks en 240 segundos")

        def api_container():
            for role in nodes:
                cids = node(role, "ps", "-q", "--filter", f"label=com.docker.swarm.service.name={STACK}_api").splitlines()
                if cids:
                    return role, cids[0]
            raise RuntimeError("No hay tarea API activa")

        def call(method, path, data=None, notification=False, status=200):
            role, cid = api_container()
            url = ("http://notificaciones:8081" if notification else "http://api:8080") + path
            command = ["exec", cid, "curl", "-sS", "--max-time", "15", "-X", method, "-H", "Content-Type: application/json", "-w", "\n%{http_code}"]
            if data is not None:
                command += ["--data", json.dumps(data)]
            output = node(role, *(command + [url]))
            body, _, code = output.rpartition("\n")
            if int(code) != status:
                raise AssertionError(f"{method} {path}: {code}, esperado {status}, {body[:200]}")
            return json.loads(body) if body else None

        wait(2)
        check("Stack de tres servicios saludable", call("GET", "/actuator/health")["status"] == "UP"
              and call("GET", "/actuator/health", notification=True)["status"] == "UP")
        worker_tasks = node("worker", "ps", "--format", "{{.Names}}")
        check("Notificaciones en worker conectado a PostgreSQL en manager", "eft09_notificaciones" in worker_tasks)
        marker_name = "phase09-" + uuid.uuid4().hex
        barber = call("POST", "/api/barberos", {"nombre": marker_name, "telefono": "12345678"}, status=201)
        bid = barber["id"]
        cita = call("POST", "/api/citas", {"nombreCliente": marker_name, "servicio": "Corte", "fechaHora": "2026-12-20T10:00:00", "precio": 10000, "barbero": {"id": bid}}, status=201)
        check("CRUD a través del VIP overlay", call("GET", f"/api/citas/{cita['id']}")["barbero"]["id"] == bid)
        read = call("PUT", "/api/notificaciones/1/lectura", notification=True)
        check("Lectura desde worker persistida en manager", call("GET", "/api/notificaciones/1/lectura", notification=True) == read)

        for replicas, concurrency, count in ((1, 2, 20), (2, 4, 40), (3, 6, 60)):
            node("manager", "service", "scale", f"{STACK}_api={replicas}")
            wait(replicas)
            role, cid = api_container()
            def sample(_):
                text = node(role, "exec", cid, "curl", "-sS", "--max-time", "15", "-o", "/dev/null", "-w", "%{http_code} %{time_total}", "http://api:8080/api/barberos")
                code, seconds = text.split()
                return int(code), float(seconds) * 1000
            with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
                samples = list(pool.map(sample, range(count)))
            times = sorted(t for _, t in samples)
            errors = sum(code != 200 for code, _ in samples)
            loads.append({"replicas": replicas, "concurrency": concurrency, "requests": count, "errors": errors,
                "p50_ms": round(statistics.median(times), 3), "p95_ms": round(times[int(.95 * (count - 1))], 3),
                "measurement": "curl time_total via VIP; excludes Docker CLI overhead; one run"})
            check(f"Carga con {replicas} réplicas: {count} respuestas correctas", errors == 0)
            for role in nodes:
                node(role, "stats", "--no-stream", "--format", "{{json .}}", log=f"stats-{replicas}-{role}.jsonl")
            node("manager", "service", "ps", STACK + "_api", log=f"tasks-api-{replicas}.txt")
        node("manager", "service", "scale", STACK + "_api=2")
        wait(2)
        check("Persistencia al escalar tareas", call("GET", f"/api/citas/{cita['id']}")["precio"] == 10000)
        call("DELETE", f"/api/barberos/{bid}", status=204)
        call("DELETE", "/api/notificaciones/1/lectura", notification=True, status=204)
        node("manager", "stack", "services", STACK, log="services-final.txt")
        node("manager", "stack", "ps", "--no-trunc", STACK, log="tasks-final.txt")
        node("manager", "node", "ls", log="nodes-final.txt")
        check("Modo Swarm del motor principal sin cambios", run(outer + ["info", "--format", "{{.Swarm.LocalNodeState}}"] ) == before)
        result["status"] = "PASS"
    except BaseException as error:
        result["status"] = "FAILED"
        result["error"] = str(error)
        raise
    finally:
        result["finishedAtUtc"] = datetime.now(timezone.utc).isoformat()
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
