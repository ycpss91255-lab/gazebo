#!/usr/bin/env bash
set -euo pipefail
scratch=$(mktemp -d)
suffix="isolation-${scratch##*.}"
containers=()
cleanup() {
  local status=$? container directory domain
  for container in "${containers[@]}"; do
    if (( status != 0 )); then docker logs --tail 60 "$container" >&2 || true; fi
    docker rm -f "$container" >/dev/null || true
  done
  for directory in "${GZ_ROS_DOMAIN_RUNTIME_DIR:-/tmp}" "${GZ_ROS_DOMAIN_STATE_DIR:-/var/tmp}"; do
    for domain in "$directory"/gazebo-ros-domain-*; do
      if [[ "$(readlink -- "$domain")" == "$scratch/"* ]]; then rm -- "$domain"; fi
    done
  done
  rm -rf -- "$scratch"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
domains=() partitions=()
for instance in 0 1; do
  root="$scratch/$instance"
  mkdir -- "$root"
  bash script/checkout_identity.sh isolate "$root"
  domains+=("$(sed -n 's/^ROS_DOMAIN_ID=//p' "$root/.env.local")")
  partitions+=("$(sed -n 's/^GZ_PARTITION=//p' "$root/.env.local")")
  grep -Fxq ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST "$root/.env.local"
  grep -Fxq GZ_IP=127.0.0.1 "$root/.env.local"
done
[[ "${domains[0]}" != "${domains[1]}" && "${partitions[0]}" != "${partitions[1]}" ]]
