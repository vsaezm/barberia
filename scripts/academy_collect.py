"""Download and verify the evidence/backup before any infrastructure retirement."""
from pathlib import Path
import hashlib
import json
import shutil
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from academy import ACCOUNT, ROOT, EVIDENCE, aws, outputs, save

assert aws('sts', 'get-caller-identity')['Account'] == ACCOUNT
bucket = outputs('cloud')['ArtifactBucket']
local = ROOT / '.local/academy'
capture = local / 'capture'
capture.mkdir(parents=True, exist_ok=True)
aws('s3', 'cp', 's3://' + bucket + '/capture/', str(capture), '--recursive', '--only-show-errors')
aws('s3', 'cp', 's3://' + bucket + '/postgres-backup.dump', str(local / 'postgres-backup.dump'), '--only-show-errors')
expected = (capture / 'postgres-backup.sha256').read_text().split()[0]
actual = hashlib.file_digest((local / 'postgres-backup.dump').open('rb'), 'sha256').hexdigest()
assert actual == expected, 'Backup checksum mismatch'
result = json.loads((capture / 'integration-result.json').read_text())
assert result['status'] == 'PASS' and len(result['checks']) == 11
for file in capture.iterdir():
    if file.suffix != '.log':
        shutil.copyfile(file, EVIDENCE / file.name)
save('backup-verification', {'sha256': actual, 'bytes': (local / 'postgres-backup.dump').stat().st_size,
    'localPath': '.local/academy/postgres-backup.dump', 'archiveListedSuccessfully': (capture / 'backup-contents.txt').is_file()})
for name in ('api', 'notifications'):
    lines = (capture / (name + '.log')).read_text().splitlines()
    selected = [line for line in lines if any(term in line for term in ('using Java', 'profile is active', 'Successfully validated', 'Successfully applied', 'up to date', 'Started ', 'UnknownHostException'))]
    (EVIDENCE / (name + '-selected-log.txt')).write_text('\n'.join(selected) + '\n', encoding='utf-8')
print('11 passing checks and PostgreSQL backup downloaded; SHA-256 verified.')
