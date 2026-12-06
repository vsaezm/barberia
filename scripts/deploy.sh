#!/usr/bin/env bash
set -euo pipefail
: "${API_IMAGE:?}" "${NOTIFICATION_IMAGE:?}" "${AWS_REGION:?}" "${QUEUE_URL:?}" "${TABLE_NAME:?}"
test "$(docker info --format '{{.Swarm.ControlAvailable}}')" = true
test "$(docker node ls -q | wc -l)" -ge 2
docker secret inspect db_password >/dev/null
docker stack config --compose-file docker-compose.yml >/dev/null
docker stack deploy --with-registry-auth -c docker-compose.yml barberia
for i in $(seq 1 90); do
  if curl -fsS http://localhost:8080/actuator/health && curl -fsS http://localhost:8081/actuator/health &&
    docker stack services barberia --format '{{.Replicas}}' | awk -F/ '$1!=$2 {bad=1} END{exit bad || NR!=3}'; then
    docker stack services barberia
    docker stack ps barberia
    exit 0
  fi
  sleep 5
done
docker stack ps --no-trunc barberia
exit 1
