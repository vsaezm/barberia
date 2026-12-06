#!/usr/bin/env bash
# Ejecutar sólo en nodos EC2 dedicados y autorizados. Nunca imprime el token.
set -euo pipefail
role="${1:?manager o worker}"
manager_ip="${2:?IP privada del manager}"
[[ "$manager_ip" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]
state=$(docker info --format '{{.Swarm.LocalNodeState}}')
case "$role" in
  manager)
    if [ "$state" = inactive ]; then
      docker swarm init --advertise-addr "$manager_ip" >/dev/null
      node_id=$(docker info --format '{{.Swarm.NodeID}}')
      docker node update --label-add barberia-eft.project=true --label-add barberia-db=true "$node_id" >/dev/null
    else
      test "$(docker info --format '{{.Swarm.ControlAvailable}}')" = true
      node_id=$(docker info --format '{{.Swarm.NodeID}}')
      test "$(docker node inspect "$node_id" --format '{{index .Spec.Labels "barberia-eft.project"}}')" = true
    fi
    if ! docker secret inspect barberia-eft-db-password >/dev/null 2>&1; then
      openssl rand -hex 32 | docker secret create barberia-eft-db-password - >/dev/null
    fi
    echo 'Manager EFT listo; secreto conservado en Swarm.'
    ;;
  worker)
    if [ "$state" != inactive ]; then
      echo 'Worker ya pertenece a un Swarm; comprobar identidad antes de continuar.' >&2
      exit 1
    fi
    read -r token
    [[ "$token" == SWMTKN-* ]]
    docker swarm join --token "$token" "$manager_ip:2377" >/dev/null
    unset token
    echo 'Worker incorporado.'
    ;;
  *) echo 'Rol inválido' >&2; exit 2 ;;
esac
