#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
source script/ci/ros_io.sh
source script/ci/isolation_pair.sh
publishers=()
network=bridge
for instance in 0 1; do
  publishers+=("isolation_publisher_$instance")
  container=$(docker run -d --init --network "$network" --ipc=none --label ws=gazebo_ws --label "owner=${GZ_CI_OWNER:-gazebo-ci}" \
    --env-file "$scratch/$instance/.env.local" "$ROS_SIDECAR_IMAGE" \
    ros2 topic pub -r 5 /cmd_vel geometry_msgs/msg/Twist "{}" --node-name "${publishers[instance]}")
  network="container:$container"
  containers+=("$container")
done

probe() {
  local observer=$1 identity=$2
  docker exec -i -e "ROS_DOMAIN_ID=${domains[identity]}" "${containers[observer]}" \
    bash /bridge/start.sh timeout 40 python3 - "${publishers[identity]}" "${publishers[1-identity]}" <<'PY'
import sys
import time

import rclpy
from geometry_msgs.msg import Twist

expected_publisher, foreign_publisher = sys.argv[1:]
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
        if foreign_publisher in publishers:
            sys.exit(f'Foreign publisher visible: {publishers}')
        if expected_publisher in publishers and received:
            if ready_since is None:
                ready_since = time.monotonic()
            if time.monotonic() - ready_since >= 3:
                break
        else:
            ready_since = None
    else:
        sys.exit(f'Expected traffic missing: {expected_publisher}, publishers={publishers}')
    print(f'Received /cmd_vel from domain with {expected_publisher}, no {foreign_publisher}')
finally:
    node.destroy_subscription(subscription)
    node.destroy_node()
    rclpy.shutdown()
PY
}

for instance in 0 1; do
  probe "$instance" "$instance"
  probe "$instance" "$((1 - instance))"
done
