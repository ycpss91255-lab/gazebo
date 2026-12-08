#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
image="${GZ_HEADLESS_IMAGE:?Set GZ_HEADLESS_IMAGE to the built headless image}"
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
domains=() partitions=() worlds=() publishers=()
for instance in 0 1; do
  root="$scratch/$instance"
  mkdir -- "$root"
  bash script/checkout_identity.sh isolate "$root"
  domains+=("$(sed -n 's/^ROS_DOMAIN_ID=//p' "$root/.env.local")")
  partitions+=("$(sed -n 's/^GZ_PARTITION=//p' "$root/.env.local")")
  grep -Fxq ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST "$root/.env.local"
  worlds+=("isolation_$instance")
  publishers+=("isolation_publisher_$instance")
  sed "s/<world name=\"pendulum\">/<world name=\"${worlds[instance]}\">/" \
    example/worlds/pendulum.sdf > "$root/world.sdf"
  container=$(docker run -d --init --network host --ipc host --label "owner=${GZ_CI_OWNER:-gazebo-ci}" \
    --name "gazebo-$suffix-$instance" --env-file "$root/.env.local" \
    --mount "type=bind,src=$root,dst=/worlds,readonly" \
    -e GZ_WORLD=/worlds/world.sdf "$image" gz-up headless)
  containers+=("$container")
  docker exec -d "$container" bash -ec '
    source /opt/ros/jazzy/setup.bash
    exec ros2 topic pub -r 5 /cmd_vel geometry_msgs/msg/Twist "{}" --node-name "$1"
  ' bash "${publishers[instance]}"
done
[[ "${domains[0]}" != "${domains[1]}" && "${partitions[0]}" != "${partitions[1]}" ]]

probe() {
  local observer=$1 identity=$2
  docker exec -i -e "ROS_DOMAIN_ID=${domains[identity]}" -e "GZ_PARTITION=${partitions[identity]}" \
    "${containers[observer]}" bash -ec 'source /opt/ros/jazzy/setup.bash; exec timeout 40 python3 - "$@"' bash \
    "${publishers[identity]}" "/world/${worlds[identity]}/stats" \
    "${publishers[1-identity]}" "/world/${worlds[1-identity]}/stats" <<'PY'
import subprocess
import sys
import time

import rclpy
from geometry_msgs.msg import Twist

expected_publisher, expected_topic, foreign_publisher, foreign_topic = sys.argv[1:]
rclpy.init()
node = rclpy.create_node('gazebo_isolation_probe')
received = []
subscription = node.create_subscription(Twist, '/cmd_vel', received.append, 10)
deadline = time.monotonic() + 25
ready_since = None
try:
    while time.monotonic() < deadline:
        rclpy.spin_once(node, timeout_sec=0.1)
        publishers = {endpoint.node_name for endpoint in node.get_publishers_info_by_topic('/cmd_vel')}
        topics = set(subprocess.check_output(['gz', 'topic', '-l'], text=True, timeout=5).splitlines())
        if foreign_publisher in publishers or foreign_topic in topics:
            sys.exit(f'Foreign traffic visible: publishers={publishers}, Gazebo topics={topics}')
        if expected_publisher in publishers and expected_topic in topics and received:
            if ready_since is None:
                ready_since = time.monotonic()
            if time.monotonic() - ready_since >= 3:
                break
        else:
            ready_since = None
    else:
        sys.exit(f'Expected traffic missing: {expected_publisher}, {expected_topic}; '
                 f'publishers={publishers}, messages={len(received)}, Gazebo topics={topics}')
    echo = subprocess.check_output(['gz', 'topic', '-e', '-t', expected_topic, '-n', '1'],
                                   text=True, timeout=8)
    if not echo.strip():
        sys.exit(f'No Gazebo message received on {expected_topic}')
finally:
    node.destroy_subscription(subscription)
    node.destroy_node()
    rclpy.shutdown()
PY
}

printf '| Instance | Domain | Partition | Discovery range | Saw foreign /cmd_vel? | Saw foreign gz topic? |\n'
printf '|---|---|---|---|---|---|\n'
for instance in 0 1; do
  probe "$instance" "$instance"
  printf '| %s | %s | %s | LOCALHOST | No | No |\n' \
    "$instance" "${domains[instance]}" "${partitions[instance]}"
  peer=$((1 - instance))
  probe "$instance" "$peer"
  printf '| %s (matched to %s) | %s | %s | LOCALHOST | Yes | Yes |\n' \
    "$instance" "$peer" "${domains[peer]}" "${partitions[peer]}"
done
