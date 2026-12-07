"""Deployment stage for a dedicated Windows runner with the local Academy profile.

Does not provision instances, register runners, publish GitHub content or copy keys.
Requires the explicitly approved, running Academy infrastructure.
"""
import os
from pathlib import Path
import runpy
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from academy import ACCOUNT, ROOT, aws, outputs, remote

assert aws('sts', 'get-caller-identity')['Account'] == ACCOUNT
compute = outputs('compute')
ids = [compute['ManagerInstanceId'], compute['WorkerInstanceId']]
instances = aws('ec2', 'describe-instances', '--instance-ids', *ids)
assert all(i['State']['Name'] == 'running' for r in instances['Reservations'] for i in r['Instances']), 'Nodes must already be running under an approved budget window'
revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
docker = os.environ.get('DOCKER_EXE', 'docker')
def run(*args):
    subprocess.run(args, check=True, cwd=ROOT)
api, notification = 'barberia-eft-api:' + revision, 'barberia-eft-notificaciones:' + revision
run(docker, '--context', 'desktop-linux', 'build', '-t', api, '.')
run(docker, '--context', 'desktop-linux', 'build', '-f', 'notificaciones/Dockerfile', '-t', notification, '.')
run(docker, '--context', 'desktop-linux', 'pull', 'postgres:16-alpine')
archive = ROOT / '.local/academy/images.tar'
archive.parent.mkdir(parents=True, exist_ok=True)
run(docker, '--context', 'desktop-linux', 'save', '-o', str(archive), api, notification, 'postgres:16-alpine')
os.environ.update(ACADEMY_IMAGE_ARCHIVE=str(archive), API_IMAGE=api, NOTIFICATION_IMAGE=notification)
runpy.run_path(str(ROOT / 'scripts/academy_prepare_artifacts.py'))
bucket = outputs('cloud')['ArtifactBucket']
for name, source in [('images.tar', archive), ('deployment.tar.gz', archive.parent / 'deployment.tar.gz')]:
    aws('s3', 'cp', str(source), 's3://' + bucket + '/' + name, '--only-show-errors')
setup = (archive.parent / 'setup.sh').read_text()
for node in ('worker', 'manager'):
    remote(node, setup)
remote('manager', (archive.parent / 'bootstrap.sh').read_text())
import time
time.sleep(10)
remote('manager', (archive.parent / 'deploy.sh').read_text())
remote('manager', 'cd /opt/barberia\npython3 scripts/smoke.py')
print('Academy deployment and end-to-end smoke passed for ' + revision)
