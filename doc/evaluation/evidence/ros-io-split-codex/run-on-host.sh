#!/usr/bin/env bash
set -euo pipefail
cd ~/r19-eval-codex
owner=owner=codex-r19-eval
native=r19-eval-codex:ros-free
jazzy=r19-eval-codex:jazzy
mounts=(-v "$PWD:/repo:ro" -v "$PWD/evidence:/evidence:ro" -w /repo)
wait_image() {
  while ! docker image inspect "$1" >/dev/null 2>&1; do
    if grep -q 'ERROR: failed to build:' "$2"; then return 1; fi
    sleep 3
  done
}
if [[ $1 == native ]]; then
  wait_image "$native" ros-free-build.log
  docker run --rm --init --label "$owner" --name gazebo-r19-codex-native \
    "${mounts[@]}" "$native" bash /evidence/probe-native.sh
  exit
fi

wait_image "$jazzy" jazzy-build.log
wait_image "$native" ros-free-build.log
export GZ_PARTITION="r19-codex-$$-$RANDOM"
domain=$((RANDOM % 100 + 100))
sim_id=''
bridge_id=''
cleanup() {
  if [[ -n $bridge_id ]]; then docker rm -f "$bridge_id" >/dev/null; fi
  if [[ -n $sim_id ]]; then docker rm -f "$sim_id" >/dev/null; fi
}
trap cleanup EXIT
common=(--init --network host --label "$owner" -e GZ_PARTITION "${mounts[@]}")
sim_id=$(docker run -d "${common[@]}" --name gazebo-r19-codex-cross-sim \
  -e PYTHONPATH=/repo/framework -e LIBGL_ALWAYS_SOFTWARE=1 -e GZ_VERBOSE=1 "$native" \
  python3 -B -m gz_devkit.run_scene example/warehouse_pushback.yaml)
bridge_id=$(docker run -d "${common[@]}" --name gazebo-r19-codex-cross-bridge \
  -e "ROS_DOMAIN_ID=$domain" -e ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST \
  --user 0 --entrypoint /bin/bash "$jazzy" -c 'exec sleep infinity')
gz() { docker exec "$sim_id" gz "$@"; }
ros() {
  docker exec "$bridge_id" bash -ec 'source /opt/ros/jazzy/setup.bash; exec "$@"' bash "$@"
}
for attempt in {1..20}; do
  if gz topic -l | grep -Fxq /warehouse_robot/imu; then break; fi
  sleep 1
done
gz topic -l
ros dpkg-query -W ros-jazzy-ros-gz-bridge ros-jazzy-gz-launch-vendor
ros ros2 run ros_gz_bridge parameter_bridge --ros-args -p config_file:=/evidence/bridge.yaml \
  > bridge-process.log 2>&1 &
docker exec "$sim_id" timeout 35 gz topic -e -t /r19/joint_command_model -n 1 > joint-wire.log 2>&1 &
listener=$!
result=0
ros timeout 38 python3 /evidence/bridge-client.py || result=$?
wire_status=0
wait "$listener" || wire_status=$?
printf 'JointState-to-Model wire capture exit=%s\n' "$wire_status"
cat joint-wire.log
test "$wire_status" -eq 0
grep -q 'r19_velocity_only' joint-wire.log
if grep -q '^joint {' joint-wire.log; then
  echo 'Velocity-only command unexpectedly produced a Gazebo joint entry'
  exit 1
fi
exit "$result"
