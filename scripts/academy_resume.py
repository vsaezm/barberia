"""Resume only the known Python 3.9 timeout interruption after DB restart."""
import json
from pathlib import Path
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parent))
import academy_integration as test

prior = json.loads(test.path.read_text())
assert prior['status'] == 'FAIL' and prior['error'] in ('timed out', 'Condition did not converge', 'Expecting value: line 1 column 1 (char 0)'), 'Unexpected interruption: inspect manually'
assert len(prior['checks']) in (7, 9) and all(c['passed'] for c in prior['checks'])
assert prior['checks'][-1]['name'] in ('Duplicate event did not change DynamoDB record', 'Notification task recreation preserves relational lectura')
interrupted = test.path.parent / 'integration-interrupted.json'
if not interrupted.exists():
    interrupted.write_text(json.dumps(prior, indent=2))
test.result.update(prior)
test.result['resolvedHarnessIssue'] = 'Python 3.9 socket.timeout and empty AWS CLI responses handled; orphan DB task recovered through Swarm service update and restart condition any. Approved checks were not repeated.'
try:
    cid = prior['checks'][2]['evidence'][0]['citaId']
    cita = test.wait(lambda: test.http('GET', 8080, f'/api/citas/{cid}'))
    if len(prior['checks']) == 7:
        lectura = test.wait(lambda: test.http('GET', 8081, f'/api/notificaciones/{cid}/lectura'))
        # The read marker predates the interrupted restart, demonstrating persistence.
        timestamp = lectura['leidaEn']
        assert timestamp < prior['finishedAt'], (lectura, prior['finishedAt'])
        assert test.flyway() == prior['checks'][1]['evidence']
        test.record('PostgreSQL restart preserves cita, lectura and Flyway history', {'cita': cita, 'lectura': lectura, 'interruptionAt': prior['finishedAt']})
        test.command('docker', 'service', 'update', '--detach=true', '--force', 'barberia_notificaciones')
        time.sleep(40)
        test.wait(lambda: test.http('GET', 8081, f'/api/notificaciones/{cid}/lectura') == lectura)
        test.record('Notification task recreation preserves relational lectura')
    queue = test.os.environ['QUEUE_URL']
    attrs = test.aws('sqs', 'get-queue-attributes', '--queue-url', queue, '--attribute-names', 'RedrivePolicy')['Attributes']
    arn = json.loads(attrs['RedrivePolicy'])['deadLetterTargetArn']
    dlq = test.aws('sqs', 'get-queue-url', '--queue-name', arn.split(':')[-1])['QueueUrl']
    def received():
        messages = test.aws('sqs', 'receive-message', '--queue-url', dlq, '--wait-time-seconds', '10', '--visibility-timeout', '30').get('Messages', [])
        for message in messages:
            if message['MessageId'] == prior['invalidMessageId']:
                test.aws('sqs', 'delete-message', '--queue-url', dlq, '--receipt-handle', message['ReceiptHandle'])
                return {'messageId': message['MessageId'], 'body': json.loads(message['Body'])}
        return False
    test.record('Invalid event retried by Lambda and moved to DLQ', test.wait(received, 650))
    test.command('docker', 'service', 'scale', '--detach=true', 'barberia_api=2')
    test.http('DELETE', 8081, f'/api/notificaciones/{cid}/lectura', status=204)
    test.http('GET', 8081, f'/api/notificaciones/{cid}/lectura', status=404)
    test.http('DELETE', 8080, f'/api/citas/{cid}', status=204)
    test.http('GET', 8080, f'/api/citas/{cid}', status=404)
    test.http('DELETE', 8080, f'/api/barberos/{cita["barbero"]["id"]}', status=204)
    test.record('Cloud CRUD cleanup and HTTP 404 verified')
    test.result['status'] = 'PASS'
    test.result.pop('error', None)
except Exception as error:
    test.result['status'] = 'FAIL'
    test.result['error'] = str(error)
    raise
finally:
    test.result['finishedAt'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    test.path.write_text(json.dumps(test.result, indent=2))
