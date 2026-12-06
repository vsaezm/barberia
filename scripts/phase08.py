"""Fase 08: Docker Desktop/PostgreSQL real, recursos limitados al proyecto EFT."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import time
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "barberia-eft-phase08"
EVIDENCE = ROOT / "evidence/phase08"
LOCAL = ROOT / ".local/phase08"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--docker", default="docker")
    parser.add_argument("--context", default="desktop-linux")
    parser.add_argument("--skip-build", action="store_true", help="Sólo para imágenes ya construidas en esta fase")
    args = parser.parse_args()
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["BARBERIA_EFT_WORKSPACE"] = str(ROOT)
    docker = [args.docker, "--context", args.context]
    compose = docker + ["compose", "-p", PROJECT, "-f", str(ROOT / "compose.phase08.yml")]
    checks = []
    result = {"phase": "08", "status": "RUNNING", "checks": checks}
    (EVIDENCE / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")

    def run(command, logfile=None):
        completed = subprocess.run(command, cwd=ROOT, env=env, text=True, encoding="utf-8",
            errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if logfile:
            (EVIDENCE / logfile).write_text(completed.stdout, encoding="utf-8")
        if completed.returncode:
            raise RuntimeError(f"Comando falló ({completed.returncode}): {' '.join(command[:8])}\n{completed.stdout[-2500:]}")
        return completed.stdout.strip()

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)
        print("PASS:", name, flush=True)

    def call(service, method, path, data=None, expected=200):
        port = 18080 if service == "api" else 18081
        req = urllib.request.Request(f"http://127.0.0.1:{port}" + path, method=method,
            data=json.dumps(data).encode() if data is not None else None,
            headers={"Content-Type": "application/json"})
        try:
            response = urllib.request.urlopen(req, timeout=20)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            body = response.read()
            if response.code != expected:
                raise AssertionError(f"{method} {path}: HTTP {response.code}, esperado {expected}; {body[:300]!r}")
            if body and expected < 400:
                return json.loads(body)

    def sql(query):
        return run(compose + ["exec", "-T", "db", "psql", "-U", "barberia", "-d", "barberia",
            "-At", "-v", "ON_ERROR_STOP=1", "-c", query])

    def healthy():
        for _ in range(120):
            ids = run(compose + ["ps", "-aq"]).splitlines()
            if len(ids) == 3:
                containers = json.loads(run(docker + ["inspect"] + ids))
                if all(c["State"].get("Health", {}).get("Status") == "healthy" for c in containers):
                    return
            time.sleep(2)
        raise TimeoutError("Los tres healthchecks no convergieron en 240 segundos")

    def normalized(path):
        return str(path).replace("\\", "/").rstrip("/").lower()

    try:
        run(docker + ["version"], "docker-version.log")
        run(docker + ["info", "--format", "{{.OSType}}"], "docker-info.log")
        check("Motor Docker Linux disponible", (EVIDENCE / "docker-info.log").read_text().strip() == "linux")
        # Sólo inspección del inventario global: nunca stop/rm/prune de otros proyectos.
        before = run(docker + ["ps", "-aq"])
        (EVIDENCE / "containers-before.txt").write_text(before, encoding="utf-8")
        existing = run(docker + ["ps", "-aq", "--filter", f"label=com.docker.compose.project={PROJECT}"]).splitlines()
        for cid in existing:
            labels = json.loads(run(docker + ["inspect", cid]))[0]["Config"]["Labels"]
            if normalized(labels.get("com.docker.compose.project.working_dir", "")) != normalized(ROOT):
                raise RuntimeError("Colisión de proyecto Docker: el contenedor pertenece a otro directorio")
        volume = PROJECT + "_pgdata"
        network = PROJECT + "_default"
        if network in run(docker + ["network", "ls", "--format", "{{.Name}}"]).splitlines():
            labels = json.loads(run(docker + ["network", "inspect", network]))[0].get("Labels") or {}
            if normalized(labels.get("com.barberia.eft.workspace", "")) != normalized(ROOT):
                raise RuntimeError("Red existente sin identificación de este workspace: no se modificará")
        volumes = run(docker + ["volume", "ls", "-q"]).splitlines()
        if volume in volumes:
            labels = json.loads(run(docker + ["volume", "inspect", volume]))[0].get("Labels") or {}
            if normalized(labels.get("com.barberia.eft.workspace", "")) != normalized(ROOT):
                raise RuntimeError("Volumen existente sin identificación de este workspace: no se modificará")
        LOCAL.mkdir(parents=True, exist_ok=True)
        password = LOCAL / "db_password"
        if not password.exists():
            if volume in volumes:
                raise RuntimeError("Falta el secreto del volumen existente; no se reemplazará")
            password.write_text(secrets.token_hex(32), encoding="utf-8")
        run(compose + ["config", "--quiet"], "compose-config.log")
        if not args.skip_build:
            run(compose + ["build"], "build-images.log")
            checks.append("Construcción de ambas imágenes")
        run(compose + ["up", "-d", "--wait", "--wait-timeout", "240"], "compose-up.log")
        healthy()
        check("Healthchecks Docker y HTTP de ambos servicios", all(
            call(s, "GET", "/actuator/health")["status"] == "UP" for s in ("api", "notificaciones")))
        for service in ("api", "notificaciones"):
            version = run(compose + ["exec", "-T", service, "java", "-version"], service + "-java.log")
            check(service + " ejecutándose en Java 17", 'version "17.' in version)
        migrations_query = "SELECT 'public',version,checksum,success FROM public.flyway_schema_history WHERE version IS NOT NULL UNION ALL SELECT 'notificaciones',version,checksum,success FROM notificaciones.flyway_schema_history WHERE version IS NOT NULL ORDER BY 1,2;"
        migrations = sql(migrations_query)
        (EVIDENCE / "flyway-before.txt").write_text(migrations, encoding="utf-8")
        check("Flyway V1/V2 API y V1 notificaciones aplicadas", {tuple(row.split("|")[:2]) for row in migrations.splitlines()} == {("public", "1"), ("public", "2"), ("notificaciones", "1")}
              and all(row.endswith("|t") for row in migrations.splitlines()))
        marker = "phase08-" + uuid.uuid4().hex
        barber = call("api", "POST", "/api/barberos", {"nombre": marker, "telefono": "12345678"}, 201)
        bid = int(barber["id"])
        call("api", "PUT", f"/api/barberos/{bid}", {"nombre": marker, "telefono": "87654321"})
        check("CRUD barbero: creación/consulta/actualización", call("api", "GET", f"/api/barberos/{bid}")["telefono"] == "87654321")
        body = {"nombreCliente": marker, "servicio": "Corte", "fechaHora": "2026-12-20T15:30:00",
            "precio": 12000, "barbero": {"id": bid}}
        cita = call("api", "POST", "/api/citas", body, 201)
        cid = int(cita["id"])
        body["precio"] = 13000
        call("api", "PUT", f"/api/citas/{cid}", body)
        check("CRUD cita y relación JPA", call("api", "GET", f"/api/citas/{cid}")["barbero"]["id"] == bid)
        check("Outbox guardado en PostgreSQL con la cita", sql(f"SELECT count(*) FROM public.outbox WHERE cita_id={cid}") == "1")
        call("api", "POST", "/api/citas", dict(body, precio=0), 400)
        call("api", "POST", "/api/citas", dict(body, barbero={"id": 9223372036854775807}), 400)
        check("Entradas inválidas no crean filas ni eventos", sql(f"SELECT count(*) FROM public.citas WHERE id_barbero={bid}") == "1"
              and sql(f"SELECT count(*) FROM public.outbox WHERE cita_id={cid}") == "1")
        fixture = call("notificaciones", "GET", "/api/notificaciones/1")
        check("Notificación identificada como fixture, sin AWS", fixture[0]["estado"] == "FIXTURE_LOCAL")
        reading = call("notificaciones", "PUT", "/api/notificaciones/1/lectura")
        check("Lectura idempotente en PostgreSQL", call("notificaciones", "PUT", "/api/notificaciones/1/lectura") == reading)
        check("Lectura almacenada en esquema propio", sql("SELECT count(*) FROM notificaciones.lecturas WHERE cita_id=1") == "1")
        # Reinicia sólo PostgreSQL propio y recrea sólo los dos contenedores de la fase.
        run(compose + ["restart", "db"], "restart-db.log")
        run(compose + ["up", "-d", "--no-deps", "--force-recreate", "api", "notificaciones"], "recreate-services.log")
        healthy()
        check("Cita y barbero sobreviven al reinicio/recreación", call("api", "GET", f"/api/citas/{cid}")["precio"] == 13000
              and call("api", "GET", f"/api/barberos/{bid}")["telefono"] == "87654321")
        check("Lectura sobrevive al reinicio/recreación", call("notificaciones", "GET", "/api/notificaciones/1/lectura") == reading)
        check("Outbox sobrevive al reinicio", sql(f"SELECT count(*) FROM public.outbox WHERE cita_id={cid}") == "1")
        after = sql(migrations_query)
        (EVIDENCE / "flyway-after.txt").write_text(after, encoding="utf-8")
        check("Flyway valida sin repetir migraciones ni cambiar checksums", after == migrations)
        call("api", "DELETE", f"/api/citas/{cid}", expected=204)
        call("api", "GET", f"/api/citas/{cid}", expected=404)
        second = call("api", "POST", "/api/citas", body, 201)
        call("api", "DELETE", f"/api/barberos/{bid}", expected=204)
        call("api", "GET", f"/api/citas/{int(second['id'])}", expected=404)
        call("api", "GET", f"/api/barberos/{bid}", expected=404)
        call("notificaciones", "DELETE", "/api/notificaciones/1/lectura", expected=204)
        call("notificaciones", "GET", "/api/notificaciones/1/lectura", expected=404)
        checks.append("DELETE de cita, cascada de barbero y DELETE de lectura verificados")
        run(compose + ["ps", "--format", "json"], "containers-after.json")
        run(docker + ["image", "inspect", "barberia-eft-phase08-api:local", "barberia-eft-phase08-notificaciones:local"], "images.json")
        result["status"] = "PASS"
    except BaseException as error:
        result["status"] = "BLOCKED_OR_FAILED"
        result["error"] = str(error)
        raise
    finally:
        (EVIDENCE / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        subprocess.run(compose + ["logs", "--no-color"], cwd=ROOT, env=env,
            stdout=(EVIDENCE / "containers.log").open("w", encoding="utf-8"), stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


if __name__ == "__main__":
    main()
