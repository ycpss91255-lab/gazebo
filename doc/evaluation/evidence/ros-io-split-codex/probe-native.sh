#!/usr/bin/env bash
set -uo pipefail
export PYTHONPATH=/repo/framework PYTHONDONTWRITEBYTECODE=1 PATH=/evidence:$PATH
export LIBGL_ALWAYS_SOFTWARE=1
export GZ_PARTITION=r19-native GZ_VERBOSE=2
status=0
run() {
  local title=$1 result=0
  shift
  "$@" || result=$?
  printf 'CHECK %s exit=%s\n' "$title" "$result"
  if (( result != 0 )); then status=1; fi
}
scene() { exec python3 -B -m gz_devkit.run_scene "$@"; }
stop_scene() {
  kill -INT "$scene_pid" 2>/dev/null || true
  wait "$scene_pid"
}
test -z "$(dpkg-query -W -f='${Package}\n' | sed -n '/^ros-/p')" || exit 1
test ! -e /opt/ros && ! command -v ros2 || exit 1
echo 'ROS package prefix, /opt/ros and ros2: absent'
dpkg-query -W gz-harmonic gz-sim8-cli gz-launch7-cli libgz-transport13
run units bash script/ci/unit.sh
if bash script/run_scene.sh example/worlds/pendulum.sdf; then
  echo 'Unexpected success from the ROS-sourcing shell wrapper'
  status=1
else
  echo 'Unmodified shell wrapper requires the Jazzy setup file'
fi
sed 's@bash script/run_scene.sh@python3 -B -m gz_devkit.run_scene@g' \
  test/integration/physics_engine.sh > /tmp/physics-native.sh
run physics timeout 75 bash /tmp/physics-native.sh
run visibility timeout 45 python3 -B -m gz_devkit.run_scene example/worlds/pendulum.sdf \
  --driver test/integration/visibility_driver.py
run camera timeout 75 python3 -B -m gz_devkit.run_scene example/camera_bot.yaml \
  --driver test/integration/camera_output_driver.py
run lidar timeout 75 python3 -B -m gz_devkit.run_scene test/integration/planar_lidar.sdf \
  --driver test/integration/planar_lidar_driver.py
scene example/worlds/pendulum.sdf &
scene_pid=$!
run headless-clock timeout 30 bash -ec 'until gz topic -l | grep -Fxq /clock; do sleep 1; done
gz topic -e --json-output -t /clock -n 2 > /tmp/r19-clock.log'
run headless-clock-assert python3 - /tmp/r19-clock.log <<'PYTHON'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as log:
    remaining = log.read().strip()
decoder = json.JSONDecoder()
clocks = []
while remaining:
    value, end = decoder.raw_decode(remaining)
    clocks.append(value["sim"])
    remaining = remaining[end:].lstrip()
stamps = [int(clock.get("sec", 0)) * 10**9 + int(clock.get("nsec", 0)) for clock in clocks]
assert len(stamps) == 2 and stamps[1] > stamps[0], stamps
print(f"Native pendulum clock advanced {stamps[1] - stamps[0]} ns")
PYTHON
run headless-shutdown stop_scene
scene example/worlds/pendulum.sdf --stage stream &
scene_pid=$!
run stream timeout 35 bash -ec 'until grep -qE ":232A .* 0A " /proc/net/tcp /proc/net/tcp6; do sleep 1; done; exec python3 /evidence/websocket.py'
run stream-shutdown stop_scene
scene example/warehouse_pushback.yaml &
scene_pid=$!
run imu timeout 35 bash -ec 'until gz topic -l | grep -Fxq /warehouse_robot/imu; do sleep 1; done
sample=$(gz topic -e -t /warehouse_robot/imu -n 1)
grep -E "orientation|angular_velocity|linear_acceleration" <<< "$sample"
for field in orientation angular_velocity linear_acceleration; do grep -q "^$field" <<< "$sample"; done'
run imu-shutdown stop_scene
exit "$status"
