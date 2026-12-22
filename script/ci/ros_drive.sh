#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
source script/checkout_identity.sh
name="gazebo-ros-drive-$$-$RANDOM"
image="${GZ_HEADLESS_IMAGE:-gazebo:$name}"
export GZ_BRIDGE_IMAGE=${GZ_BRIDGE_IMAGE:-gazebo:$name-bridge}
domain=${GZ_CI_ROS_DOMAIN_ID:-}
if [[ -z "$domain" ]]; then domain=$(gazebo_random_ros_domain); fi
scratch=$(mktemp -d)
run_dir=$scratch/run
mkdir "$run_dir"
chmod 1777 "$run_dir"
log=$(mktemp)
frames=$(mktemp)
cleanup() {
  if (( $? != 0 )); then tail -45 "$log" >&2; cat "$frames" >&2; fi
  if [[ -n ${bridge:-} ]]; then
    docker logs --tail 30 "$bridge" >&2 || true
    docker rm -f "$bridge" >/dev/null || true
  fi
  if [[ -n ${sim:-} ]]; then
    docker exec "$sim" bash -c 'rm -rf -- /io/gz-scene-*' || true
    docker rm -f "$sim" >/dev/null || true
  fi
  rmdir "$run_dir" "$scratch" || true
  rm -f "$log" "$frames"
}
trap cleanup EXIT
if [[ ! -v GZ_HEADLESS_IMAGE ]]; then
  docker build --label "owner=${GZ_CI_OWNER:-gazebo-ci}" --target headless --build-arg TEST_TOOLS_IMAGE=scratch \
    --build-arg APT_MIRROR_UBUNTU=archive.ubuntu.com -t "$image" .
fi
bash script/ci/ros_image.sh
sim=$(docker run -d --init --network host --label "owner=${GZ_CI_OWNER:-gazebo-ci}" --name "$name" \
  -e GZ_IP=127.0.0.1 -e "GZ_PARTITION=$name" -v "$run_dir:/io" \
  -e ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST -e "ROS_DOMAIN_ID=$domain" \
  -v "$PWD:/repo:ro" -w /repo "$image")
gz() {
  docker exec "$sim" "$@"
}
timeout 90 docker exec -e XDG_RUNTIME_DIR=/io -e GZ_IO_DIR=/io -e GZ_IO_PLUGIN=gz_devkit.ros_bridge:setup "$sim" bash -ec \
  'echo $$ >/tmp/driver.pid; exec bash script/run_scene.sh "$@"' bash \
  example/camera_bot.yaml >"$log" 2>&1 &
driver=$!
models=$(gz timeout 40 bash -ec '
  until gz model --list | grep -q camera_bot; do sleep 1; done
  gz model --list
')
grep -q 'marker_0' <<<"$models"
grep -q 'marker_1' <<<"$models"
bridge=$(docker run -d --init --network host --label "owner=${GZ_CI_OWNER:-gazebo-ci}" \
  -e GZ_IP=127.0.0.1 -e "GZ_PARTITION=$name" -e "ROS_DOMAIN_ID=$domain" \
  -e ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST -v "$run_dir:/io:ro" -v "$PWD:/repo:ro" \
  "$GZ_BRIDGE_IMAGE" bash -ec '
    until [[ -f /io/ready ]] || compgen -G "/io/gz-scene-*/ros-bridge.yaml" >/dev/null; do sleep 0.2; done
    config=(/io/gz-scene-*/ros-bridge.yaml)
    if [[ -f /io/ready ]]; then config=(/io/ros-bridge.yaml); fi
    exec ros2 run ros_gz_bridge parameter_bridge --ros-args -p "config_file:=${config[0]}"
  ')
ros() {
  docker exec "$bridge" /ros_entrypoint.sh "$@"
}
ros timeout 45 ros2 topic echo /joint_states sensor_msgs/msg/JointState --once \
  --qos-reliability best_effort
ros timeout 18 bash -ec '
  export PYTHONPATH="/repo/example/ros2/src/example_app_py${PYTHONPATH:+:$PYTHONPATH}"
  exec python3 -B -m example_app_py.camera_subscriber
'  >"$frames" 2>&1 &
subscriber=$!
before=$(gz timeout 15 gz model -m camera_bot --pose)
ros timeout 7 ros2 topic pub /cmd_vel geometry_msgs/msg/Twist '{linear: {x: 0.5}}' -r 10 --times 22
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
grep -m 1 -E '\[FRAME OK\].*640.*480' "$frames"
docker exec "$sim" bash -ec 'kill -INT "$(cat /tmp/driver.pid)"'
wait "$driver"
