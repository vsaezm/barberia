"""Prepare non-secret artifacts and SSM scripts for the owned Academy stacks."""
import hashlib
import json
import os
from pathlib import Path
import tarfile
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from academy import ROOT, outputs, ACCOUNT, REGION, aws

out = ROOT / '.local/academy'
out.mkdir(parents=True, exist_ok=True)
assert aws('sts', 'get-caller-identity')['Account'] == ACCOUNT, 'Unauthorized AWS account'
cloud, compute = outputs('cloud'), outputs('compute')
bucket = cloud['ArtifactBucket']
archive = Path(os.environ.get('ACADEMY_IMAGE_ARCHIVE', ROOT / '.local/phase09/images.tar'))
digest = hashlib.file_digest(archive.open('rb'), 'sha256').hexdigest()
with tarfile.open(out / 'deployment.tar.gz', 'w:gz') as tar:
    for name in ('docker-compose.yml', 'scripts/bootstrap-swarm.sh', 'scripts/smoke.py', 'scripts/load.py', 'scripts/academy_integration.py'):
        tar.add(ROOT / name, arcname=name)
    env = out / 'cloud.env'
    env.write_text('\n'.join(f'export {key}={value}' for key, value in {
        'API_IMAGE': os.environ.get('API_IMAGE', 'barberia-eft-phase08-api:local'),
        'NOTIFICATION_IMAGE': os.environ.get('NOTIFICATION_IMAGE', 'barberia-eft-phase08-notificaciones:local'),
        'AWS_REGION': REGION, 'QUEUE_URL': cloud['QueueUrl'], 'TABLE_NAME': cloud['TableName']}.items()) + '\n', newline='\n')
    tar.add(env, arcname='cloud.env')
setup = f'''cloud-init status --wait
systemctl is-active docker
systemctl is-active barberia-autostop.timer
test "$(aws sts get-caller-identity --region {REGION} --query Account --output text)" = {ACCOUNT}
mkdir -p /opt/barberia
cd /opt/barberia
aws s3 cp s3://{bucket}/images.tar images.tar --region {REGION} --only-show-errors
echo '{digest}  images.tar' | sha256sum -c -
docker load -i images.tar
aws s3 cp s3://{bucket}/deployment.tar.gz deployment.tar.gz --region {REGION} --only-show-errors
tar -xzf deployment.tar.gz
docker image ls --format '{{{{.Repository}}}}:{{{{.Tag}}}} {{{{.ID}}}}'
'''
(out / 'setup.sh').write_text(setup, newline='\n')
bootstrap = f'''cd /opt/barberia
bash scripts/bootstrap-swarm.sh manager {compute['ManagerPrivateIp']}
python3 - <<'PY'
import json, subprocess
# Join credential stays in process memory and is sent only to the authorized worker.
# Never include it in local evidence, console output, Git or artifacts.
token = subprocess.check_output(['docker','swarm','join-token','-q','worker'],text=True).strip()
command = 'docker swarm join --token ' + token + ' {compute['ManagerPrivateIp']}:2377 >/dev/null'
response = subprocess.check_output(['aws','ssm','send-command','--region','{REGION}',
    '--instance-ids','{compute['WorkerInstanceId']}','--document-name','AWS-RunShellScript',
    '--parameters',json.dumps({{'commands':[command]}}),'--output','json'],text=True)
print('Worker join command ID: ' + json.loads(response)['Command']['CommandId'])
PY
'''
(out / 'bootstrap.sh').write_text(bootstrap, newline='\n')
deploy = '''cd /opt/barberia
. ./cloud.env
docker node ls
docker stack config -c docker-compose.yml >/dev/null
docker stack deploy --resolve-image never -c docker-compose.yml barberia
for i in $(seq 1 90); do
  if curl --connect-timeout 3 --max-time 10 -fsS http://127.0.0.1:8080/actuator/health && curl --connect-timeout 3 --max-time 10 -fsS http://127.0.0.1:8081/actuator/health &&
    docker stack services barberia --format '{{.Replicas}}' | awk -F/ '$1!=$2 {bad=1} END{exit bad || NR!=3}' &&
    docker service inspect barberia_api barberia_notificaciones --format '{{if .UpdateStatus}}{{.UpdateStatus.State}}{{else}}completed{{end}}' | awk '$0!="completed" {bad=1} END{exit bad}'; then
    docker stack services barberia
    docker stack ps --no-trunc barberia
    exit 0
  fi
  sleep 5
done
docker stack ps --no-trunc barberia
docker service logs --tail 40 barberia_api
docker service logs --tail 40 barberia_notificaciones
exit 1
'''
(out / 'deploy.sh').write_text(deploy, newline='\n')
print('Prepared archive and scripts; no credentials in artifacts.')
