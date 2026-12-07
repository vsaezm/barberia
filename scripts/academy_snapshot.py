"""Collect selected, non-secret AWS evidence for this project's resources only."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from academy import ACCOUNT, PREFIX, ROOT, aws, outputs, save, stack

assert aws('sts', 'get-caller-identity')['Account'] == ACCOUNT
cloud, compute = outputs('cloud'), outputs('compute')
for kind in ('cloud', 'compute'):
    save(kind + '-state', stack(kind))
    save(kind + '-resources', aws('cloudformation', 'list-stack-resources', '--stack-name', PREFIX + '-' + kind))
instances = aws('ec2', 'describe-instances', '--instance-ids', compute['ManagerInstanceId'], compute['WorkerInstanceId'])
save('ec2', [{k: i.get(k) for k in ('InstanceId', 'InstanceType', 'State', 'LaunchTime', 'PrivateIpAddress', 'Placement', 'IamInstanceProfile', 'MetadataOptions', 'SecurityGroups', 'BlockDeviceMappings', 'Tags')} for r in instances['Reservations'] for i in r['Instances']])
save('security-group', aws('ec2', 'describe-security-groups', '--group-ids', compute['SecurityGroupId']))
save('lambda', {k: v for k, v in aws('lambda', 'get-function-configuration', '--function-name', cloud['FunctionName']).items() if k in ('FunctionName', 'Runtime', 'Role', 'Handler', 'CodeSha256', 'State', 'LastUpdateStatus', 'Timeout', 'MemorySize')})
save('event-source', aws('lambda', 'list-event-source-mappings', '--function-name', cloud['FunctionName']))
save('dynamodb', aws('dynamodb', 'describe-table', '--table-name', cloud['TableName']))
for key in ('QueueUrl', 'DeadLetterQueueUrl'):
    save(key, aws('sqs', 'get-queue-attributes', '--queue-url', cloud[key], '--attribute-names', 'All'))
logs = aws('logs', 'filter-log-events', '--log-group-name', '/aws/lambda/' + cloud['FunctionName'])
save('lambda-log-events', logs.get('events', []))
archive = ROOT / '.local/phase09/images.tar'
with tarfile.open(archive) as tar:
    manifest = json.load(tar.extractfile('manifest.json'))
save('image-archive', {'sha256': hashlib.file_digest(archive.open('rb'), 'sha256').hexdigest(), 'bytes': archive.stat().st_size, 'images': manifest})
print('Saved project-only AWS configuration, logs and image provenance.')
