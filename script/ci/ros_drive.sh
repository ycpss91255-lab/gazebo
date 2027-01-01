#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
source script/ci/ros_io.sh
source script/checkout_identity.sh
name="gazebo-ros-drive-$$-$RANDOM"
session=$(cat /proc/sys/kernel/random/uuid)
domain=${GZ_CI_ROS_DOMAIN_ID:-}
if [[ -z "$domain" ]]; then
  domain=0
  while [[ "$domain" == 0 ]]; do domain=$(gazebo_random_ros_domain); done
fi
discovery=${ROS_AUTOMATIC_DISCOVERY_RANGE:-LOCALHOST}
case "$discovery" in
  LOCALHOST) network=bridge ;;
  SUBNET) network=host ;;
  *) echo 'Expected ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST or SUBNET' >&2; exit 2 ;;
esac
scratch=$(mktemp -d)
run_dir=$scratch/run
mkdir "$run_dir" "$scratch/ws"
chmod 1777 "$run_dir"
log=$scratch/driver.log
frames=$scratch/frames.log
touch "$log" "$frames"
cleanup() {
  if (( $? != 0 )); then tail -45 "$log" >&2; cat "$frames" >&2; fi
  if [[ -n ${bridge:-} ]]; then
    docker logs --tail 30 "$bridge" >&2 || true
    docker rm -f "$bridge" >/dev/null || true
  fi
  if [[ -n ${sim:-} ]]; then
    docker rm -f "$sim" >/dev/null || true
  fi
  rm -rf -- "$scratch"
}
trap cleanup EXIT
shared=(--init --label ws=gazebo_ws --label "owner=${GZ_CI_OWNER:-gazebo-ci}"
  -e GZ_IP=127.0.0.1 -e "GZ_PARTITION=$name" -e "ROS_AUTOMATIC_DISCOVERY_RANGE=$discovery"
  -e "ROS_DOMAIN_ID=$domain" -e GZ_IO_DIR=/io -e "GZ_IO_SESSION=$session")
sim=$(docker run -d "${shared[@]}" --network "$network" --name "$name" -v "$run_dir:/io" \
  -e GZ_IO_PLUGIN=gz_ros_io:plugin -v "$PWD:/repo:ro" -w /repo "$ROS_LAYER_IMAGE")
gz() {
  docker exec "$sim" "$@"
}
gz test ! -d /opt/ros
timeout 300 docker exec "$sim" bash -ec \
  'echo $$ >/tmp/driver.pid; exec bash script/run_scene.sh "$@"' bash \
  example/camera_bot.yaml >"$log" 2>&1 &
driver=$!
models=$(gz timeout 40 bash -ec '
  until gz model --list | grep -q camera_bot; do sleep 1; done
  gz model --list
')
grep -q 'marker_0' <<<"$models"
grep -q 'marker_1' <<<"$models"
if [[ "$discovery" == LOCALHOST ]]; then network="container:$sim"; fi
bridge=$(docker run -d "${shared[@]}" --network "$network" --ipc=none --user "$(gz id -u):$(gz id -g)" \
  -e HOME=/tmp -v "$run_dir:/io:ro" -v "$PWD:/repo:ro" -v "$scratch/ws:/ws:ro" "$ROS_SIDECAR_IMAGE")
ros() {
  docker exec "$bridge" bash /bridge/start.sh "$@"
}
ros timeout 45 ros2 topic echo /joint_states sensor_msgs/msg/JointState --once \
  --qos-reliability best_effort
if [[ -n ${1:-} ]]; then
  docker run --rm --label ws=gazebo_ws --label "owner=${GZ_CI_OWNER:-gazebo-ci}" \
    --user "$(gz stat -c %u:%g /io)" -e HOME=/tmp -v "$PWD/example/ros2/src:/src:ro" \
    -v "$scratch/ws:/ws" -w /ws "$1" bash -ec '
      colcon build --base-paths /src --packages-select example_app_cpp example_app_py
      status=0
      colcon test --base-paths /src --packages-select example_app_cpp example_app_py --return-code-on-test-failure || status=$?
      colcon test-result --all --verbose
      test "$status" = 0
      test -s build/example_app_py/pytest.xml
      test -n "$(find build/example_app_cpp/test_results -name "*.xml" -print -quit)"
    '
  subscriber_cmd=(ros2 run example_app_py camera_subscriber)
  publisher_cmd=(ros2 run example_app_cpp cmd_vel_publisher)
else
  subscriber_cmd=(python3 -B -m example_app_py.camera_subscriber)
  publisher_cmd=(python3 -B -m example_app_py.cmd_vel_publisher)
fi
client() {
  ros timeout "$1" bash -ec '
    if [[ -f /ws/install/setup.bash ]]; then
      source /ws/install/setup.bash
    else
      export PYTHONPATH="/repo/example/ros2/src/example_app_py${PYTHONPATH:+:$PYTHONPATH}"
    fi
    exec "$@"
  ' bash "${@:2}"
}
client 18 "${subscriber_cmd[@]}" --ros-args -p camera_topic:=/camera/image >"$frames" 2>&1 &
subscriber=$!
before=$(gz timeout 15 gz model -m camera_bot --pose)
client 5 "${publisher_cmd[@]}" --ros-args -p linear_x:=0.5 -p angular_z:=0.0 || [[ $? == 124 ]]
after=$(gz timeout 15 gz model -m camera_bot --pose)
python3 -c '
import math, re, sys
def position(text):
    return list(map(float, re.search(r"Pose .*:\s*\[([^]]+)\]", text)[1].split()))
distance = math.dist(position(sys.argv[1])[:2], position(sys.argv[2])[:2])
assert distance > 0.05, distance
print(f"camera_bot moved {distance:.3f} m")
' "$before" "$after"
wait "$subscriber" || [[ $? == 124 ]]
grep -m 1 -E '\[FRAME OK\].*640x480 encoding=[^ ]+' "$frames"
docker exec "$sim" bash -ec 'kill -INT "$(cat /tmp/driver.pid)"'
wait "$driver"
