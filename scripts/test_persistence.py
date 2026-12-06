"""Verifica el JAR real y persistencia H2 en disco entre dos procesos Java."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request

root = Path(__file__).resolve().parents[1]
java = sys.argv[1] if len(sys.argv) > 1 else "java"
port = sys.argv[2] if len(sys.argv) > 2 else "18082"
base = "http://127.0.0.1:" + port


def call(method, path, data=None):
    request = urllib.request.Request(base + path, method=method,
        data=json.dumps(data).encode() if data is not None else None,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=5) as response:
        body = response.read()
        return json.loads(body) if body else None


def start(database, log):
    process = subprocess.Popen([java, "-jar", str(root / "target/api_barberia-0.0.1-SNAPSHOT.jar"),
        "--spring.profiles.active=persistent", "--server.address=127.0.0.1", "--server.port=" + port,
        "--spring.datasource.url=jdbc:h2:file:" + database + ";WRITE_DELAY=0",
        "--spring.jpa.hibernate.ddl-auto=update", "--spring.sql.init.mode=never",
        "--spring.h2.console.enabled=false", "--spring.jpa.show-sql=false"],
        stdout=log, stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        for _ in range(90):
            if process.poll() is not None:
                raise RuntimeError("El JAR terminó antes de estar disponible")
            try:
                if call("GET", "/actuator/health")["status"] == "UP":
                    return process
            except OSError:
                pass
            time.sleep(1)
        raise TimeoutError("Arranque excedió 90 segundos")
    except BaseException:
        process.terminate()
        process.wait(timeout=30)
        raise


def stop(process):
    process.terminate()
    try:
        process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


(root / "evidence").mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix="persistence-", dir=root / "evidence") as directory:
    with (root / "evidence/persistence-server.log").open("w", encoding="utf-8") as log:
        database = str(Path(directory) / "barberia").replace("\\", "/")
        process = start(database, log)
        try:
            barber = call("POST", "/api/barberos", {"nombre": "Persistencia", "telefono": "12345678"})
            cita = call("POST", "/api/citas", {"nombreCliente": "Prueba", "servicio": "Corte",
                "fechaHora": "2026-12-20T15:30:00", "precio": 10000, "barbero": {"id": barber["id"]}})
        finally:
            stop(process)
        process = start(database, log)
        try:
            stored = call("GET", "/api/citas/" + str(cita["id"]))
            assert stored["barbero"]["id"] == barber["id"]
            assert stored["precio"] == 10000
            stored["precio"] = 11000
            assert call("PUT", "/api/citas/" + str(cita["id"]), stored)["precio"] == 11000
            call("DELETE", "/api/barberos/" + str(barber["id"]))
            assert call("GET", "/api/citas") == []
            print("PASS: JAR ejecutable, persistencia tras reinicio, relación, actualización y borrado en cascada (H2 disco)")
        finally:
            stop(process)
