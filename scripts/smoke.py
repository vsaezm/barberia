#!/usr/bin/env python3
import json, sys, time, urllib.request, urllib.error, uuid
from datetime import datetime, timezone
api = sys.argv[1].rstrip("/") if len(sys.argv)>1 else "http://127.0.0.1:8080"
notification = sys.argv[2].rstrip("/") if len(sys.argv)>2 else "http://127.0.0.1:8081"
def call(method, url, data=None, expected=200):
    req=urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
        method=method, headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=20) as r:
            assert r.status==expected,(r.status,expected)
            body=r.read()
            return json.loads(body) if body else None
    except urllib.error.HTTPError as e:
        if e.code != expected: raise
started = datetime.now(timezone.utc)
barber=call("POST",api+"/api/barberos",{"nombre":"EFT "+str(uuid.uuid4()),"telefono":"12345678"},201)
try:
    cita=call("POST",api+"/api/citas",{"nombreCliente":"Prueba EFT","servicio":"Corte","fechaHora":"2026-12-20T15:30:00","precio":12000,"barbero":{"id":barber["id"]}},201)
    cid=cita["id"]
    assert call("GET",api+f"/api/citas/{cid}")["barbero"]["id"] == barber["id"]
    for _ in range(60):
        events=call("GET",notification+f"/api/notificaciones/{cid}")
        current = [e for e in events if e["estado"]=="PROCESADA" and
                   datetime.fromisoformat(e["procesadoEn"].replace("Z", "+00:00")) >= started]
        if current:
            print(json.dumps(current,indent=2)); break
        time.sleep(3)
    else: raise TimeoutError("Lambda no procesó la cita")
    lectura=notification+f"/api/notificaciones/{cid}/lectura"
    assert call("PUT",lectura)["citaId"] == cid
    assert call("GET",lectura)["citaId"] == cid
    call("DELETE",lectura,expected=204)
    call("GET",lectura,expected=404)
    call("DELETE",api+f"/api/citas/{cid}",expected=204)
    call("GET",api+f"/api/citas/{cid}",expected=404)
finally:
    call("DELETE",api+f"/api/barberos/{barber['id']}",expected=204)
print("SMOKE CRUD + SQS + LAMBDA + DYNAMODB: OK")
