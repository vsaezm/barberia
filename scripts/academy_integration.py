"""Real cloud integration, executed on the owned manager via SSM (no mocks)."""
import concurrent.futures
import json
import os
from pathlib import Path
import statistics
import socket
import subprocess
import time
import urllib.error
import urllib.request
import uuid

result = {'startedAt': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'checks': [], 'scaling': []}
path = Path('/opt/barberia/integration-result.json')
def record(name, data=True):
    result['checks'].append({'name': name, 'passed': True, 'evidence': data})
    path.write_text(json.dumps(result, indent=2))
    print('PASS: ' + name, flush=True)

def command(*args):
    return subprocess.check_output(args, text=True).strip()

def aws(*args):
    raw = command('aws', *args, '--region', 'us-east-1', '--output', 'json')
    return json.loads(raw) if raw else {}

def http(method, port, route, data=None, status=200):
    request = urllib.request.Request(f'http://127.0.0.1:{port}{route}', method=method,
        data=json.dumps(data).encode() if data is not None else None, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            assert response.status == status, (response.status, status)
            body = response.read()
            return json.loads(body) if body else None
    except urllib.error.HTTPError as error:
        if error.code != status:
            raise

def wait(test, seconds=180):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            value = test()
            if value:
                return value
        except (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError, AssertionError):
            pass
        time.sleep(3)
    raise TimeoutError('Condition did not converge')

def db(sql):
    container = command('docker', 'ps', '-q', '--filter', 'label=com.docker.swarm.service.name=barberia_db')
    return command('docker', 'exec', container, 'psql', '-U', 'barberia', '-d', 'barberia', '-Atc', sql)

def flyway():
    return db("SELECT 'public',version,checksum,success FROM public.flyway_schema_history WHERE version IS NOT NULL UNION ALL SELECT 'notificaciones',version,checksum,success FROM notificaciones.flyway_schema_history WHERE version IS NOT NULL ORDER BY 1,2")

def run():
    try:
        queue, table = os.environ['QUEUE_URL'], os.environ['TABLE_NAME']
        assert aws('sts', 'get-caller-identity')['Account'] == '214325065388'
        health = [http('GET', p, '/actuator/health') for p in (8080, 8081)]
        assert all(h['status'] == 'UP' for h in health), health
        record('Both cloud health endpoints UP', health)
        initial = flyway()
        assert initial.count('|t') == 3, initial
        record('PostgreSQL Flyway three successful migrations', initial)
        bad_id = 'invalid-' + str(uuid.uuid4())
        bad = aws('sqs', 'send-message', '--queue-url', queue, '--message-body', json.dumps({'eventId': bad_id, 'tipo': 'INVALID', 'citaId': -1}))
        result['invalidMessageId'] = bad['MessageId']
        barber = http('POST', 8080, '/api/barberos', {'nombre': 'Academy integration', 'telefono': '12345678'}, 201)
        cita = http('POST', 8080, '/api/citas', {'nombreCliente': 'Academy synthetic test', 'servicio': 'Corte', 'fechaHora': '2026-12-20T15:30:00', 'precio': 12000, 'barbero': {'id': barber['id']}}, 201)
        cid = cita['id']
        events = wait(lambda: http('GET', 8081, f'/api/notificaciones/{cid}'))
        assert events[0]['estado'] == 'PROCESADA', events
        record('API transactional outbox -> SQS -> Lambda -> DynamoDB -> notifications', events)
        event = events[0]
        key = json.dumps({'eventId': {'S': event['eventId']}})
        before = aws('dynamodb', 'get-item', '--table-name', table, '--key', key, '--consistent-read')['Item']
        aws('sqs', 'send-message', '--queue-url', queue, '--message-body', json.dumps({'eventId': event['eventId'], 'tipo': 'CITA_CREADA', 'citaId': cid}))
        lectura = http('PUT', 8081, f'/api/notificaciones/{cid}/lectura')
        result['context'] = {'citaId': cid, 'barberoId': barber['id'], 'lectura': lectura, 'flyway': initial}
        for replicas in (1, 2, 3):
            command('docker', 'service', 'scale', '--detach=true', f'barberia_api={replicas}')
            def converged():
                states = command('docker', 'service', 'ps', 'barberia_api', '--filter', 'desired-state=running', '--format', '{{.CurrentState}}').splitlines()
                return len(states) == replicas and all(s.startswith('Running') for s in states)
            wait(converged)
            # Healthchecks start after Java startup; a running task alone is insufficient.
            time.sleep(35)
            wait(lambda: http('GET', 8080, '/actuator/health').get('status') == 'UP')
            def load(_):
                start = time.perf_counter()
                try:
                    http('GET', 8080, '/api/barberos')
                    return (time.perf_counter() - start) * 1000, True
                except Exception:
                    return (time.perf_counter() - start) * 1000, False
            with concurrent.futures.ThreadPoolExecutor(max_workers=replicas * 2) as pool:
                samples = list(pool.map(load, range(replicas * 30)))
            latencies = sorted(s[0] for s in samples)
            item = {'replicas': replicas, 'requests': len(samples), 'errors': sum(not s[1] for s in samples),
                    'p50Ms': statistics.median(latencies), 'p95Ms': latencies[(95 * len(samples) + 99)//100 - 1],
                    'tasks': command('docker', 'service', 'ps', 'barberia_api', '--filter', 'desired-state=running', '--format', '{{.Name}}|{{.Node}}|{{.CurrentState}}')}
            result['scaling'].append(item)
            assert item['errors'] == 0, item
            assert http('GET', 8080, f'/api/citas/{cid}')['id'] == cid
            record(f'{replicas} replicas under real HTTP load, persisted cita retained', item)
        after = aws('dynamodb', 'get-item', '--table-name', table, '--key', key, '--consistent-read')['Item']
        assert before == after
        record('Duplicate event did not change DynamoDB record', {'eventId': event['eventId'], 'item': after})
        # Swarm owns task lifecycle: recreating a service keeps its DNS/VIP valid.
        command('docker', 'service', 'update', '--detach=true', '--force', 'barberia_db')
        wait(lambda: http('GET', 8080, f'/api/citas/{cid}')['id'] == cid)
        assert http('GET', 8081, f'/api/notificaciones/{cid}/lectura') == lectura
        assert flyway() == initial
        record('PostgreSQL restart preserves cita, lectura and Flyway history')
        command('docker', 'service', 'update', '--detach=true', '--force', 'barberia_notificaciones')
        time.sleep(40)
        wait(lambda: http('GET', 8081, f'/api/notificaciones/{cid}/lectura') == lectura)
        record('Notification task recreation preserves relational lectura')
        attrs = aws('sqs', 'get-queue-attributes', '--queue-url', queue, '--attribute-names', 'RedrivePolicy')['Attributes']
        dlq_arn = json.loads(attrs['RedrivePolicy'])['deadLetterTargetArn']
        dlq = aws('sqs', 'get-queue-url', '--queue-name', dlq_arn.split(':')[-1])['QueueUrl']
        def deadletter():
            messages = aws('sqs', 'receive-message', '--queue-url', dlq, '--wait-time-seconds', '10', '--visibility-timeout', '30').get('Messages', [])
            for message in messages:
                if json.loads(message['Body']).get('eventId') == bad_id:
                    # ReceiptHandle is operational only: never persisted in evidence.
                    aws('sqs', 'delete-message', '--queue-url', dlq, '--receipt-handle', message['ReceiptHandle'])
                    return {'messageId': message['MessageId'], 'body': json.loads(message['Body'])}
            return False
        record('Invalid event retried by Lambda and moved to DLQ', wait(deadletter, 650))
        command('docker', 'service', 'scale', '--detach=true', 'barberia_api=2')
        http('DELETE', 8081, f'/api/notificaciones/{cid}/lectura', status=204)
        http('GET', 8081, f'/api/notificaciones/{cid}/lectura', status=404)
        http('DELETE', 8080, f'/api/citas/{cid}', status=204)
        http('GET', 8080, f'/api/citas/{cid}', status=404)
        http('DELETE', 8080, f'/api/barberos/{barber["id"]}', status=204)
        record('Cloud CRUD cleanup and HTTP 404 verified')
        result['status'] = 'PASS'
    except Exception as error:
        result['status'] = 'FAIL'
        result['error'] = str(error)
        raise
    finally:
        result['finishedAt'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        path.write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    run()
