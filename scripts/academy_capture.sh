#!/usr/bin/env bash
# Run only on the dedicated Academy manager, after the integration suite.
set -euo pipefail
bucket="${1:?owned project artifact bucket}"
[[ "$bucket" == barberia-eft-academy-cloud-artifacts-* ]]
test "$(aws sts get-caller-identity --region us-east-1 --query Account --output text)" = 214325065388
cd /opt/barberia
mkdir -p capture
docker node ls > capture/swarm-nodes.txt
docker stack services barberia > capture/swarm-services.txt
docker stack ps --no-trunc barberia > capture/swarm-tasks.txt
docker ps --filter label=com.docker.stack.namespace=barberia --format '{{.Names}}|{{.Status}}|{{.Image}}' > capture/manager-containers.txt
docker stats --no-stream --format '{{json .}}' > capture/manager-resources.jsonl
api=$(docker ps -q --filter label=com.docker.swarm.service.name=barberia_api | head -n 1)
if test -z "$api"; then api=$(docker ps -q --filter label=com.docker.swarm.service.name=barberia_notificaciones | head -n 1); fi
docker exec "$api" java -version > capture/java-runtime.txt 2>&1
db=$(docker ps -q --filter label=com.docker.swarm.service.name=barberia_db)
docker exec "$db" psql -U barberia -d barberia -Atc "SELECT 'public',version,checksum,success FROM public.flyway_schema_history WHERE version IS NOT NULL UNION ALL SELECT 'notificaciones',version,checksum,success FROM notificaciones.flyway_schema_history WHERE version IS NOT NULL ORDER BY 1,2" > capture/flyway.txt
docker exec "$db" pg_dump -U barberia -d barberia --no-owner --no-acl -Fc > postgres-backup.dump
docker exec -i "$db" pg_restore --list < postgres-backup.dump > capture/backup-contents.txt
sha256sum postgres-backup.dump > capture/postgres-backup.sha256
cp integration-result.json capture/
if test -f integration-interrupted.json; then cp integration-interrupted.json capture/; fi
for service in api notificaciones; do
  name="$service"
  if test "$service" = notificaciones; then name=notifications; fi
  if timeout 20 docker service logs --timestamps "barberia_$service" > "capture/$name.log" 2>&1; then
    echo complete > "capture/$name-log-status.txt"
  else
    echo 'Partial capture: remote service log collection timed out or returned an error' > "capture/$name-log-status.txt"
  fi
done
aws s3 cp capture/ "s3://$bucket/capture/" --recursive --region us-east-1 --only-show-errors
aws s3 cp postgres-backup.dump "s3://$bucket/postgres-backup.dump" --region us-east-1 --only-show-errors
echo 'Captured project evidence and PostgreSQL backup to its private bucket.'
