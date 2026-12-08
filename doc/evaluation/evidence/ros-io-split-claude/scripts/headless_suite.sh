#!/usr/bin/env bash
# Usage: headless_suite.sh <image> <repo-dir> <tag>
# R19_EXTRA_ENV (optional, word-split) adds docker run flags, e.g. the
# ROS_DOMAIN_ID / ROS_AUTOMATIC_DISCOVERY_RANGE that main (after #58) requires.
# Runs the ROS-free half of script/ci/headless_smoke.sh against <image>
# without sourcing ROS: environment facts, clock advance + SIGINT,
# physics engine selection, visibility, RGB camera and planar lidar drivers.
set -uo pipefail
image=$1 repo=$2 tag=$3
name="r19-claude-headless-$tag-$$"
docker run -d --init --network host --label owner=claude-r19-eval --name "$name" ${R19_EXTRA_ENV:-} \
  -e "GZ_PARTITION=$name" -e GZ_RUN=1 -v "$repo:/repo:ro" -w /repo "$image" >/dev/null
trap 'docker rm -f "$name" >/dev/null 2>&1' EXIT
x() { docker exec "$name" bash -c "set -o pipefail; $1"; }
step() { local s=$SECONDS; echo "== $1"; x "$2"; local rc=$?; echo "== rc=$rc elapsed=$((SECONDS - s))s :: $1"; }

step facts 'echo "ROS_DISTRO=${ROS_DISTRO:-<unset>}"; command -v ros2 || echo "ros2: not on PATH";
  ls -d /opt/ros 2>&1; python3 -c "import rclpy" 2>&1 | tail -1;
  echo "ros-* debs: $(dpkg-query -W -f "\${Package}\n" | grep -c "^ros-")";
  echo "debs total: $(dpkg-query -W | wc -l)";
  [[ -r /opt/ros/jazzy/setup.bash ]] && source /opt/ros/jazzy/setup.bash;
  echo "gz sim $(gz sim --versions)  gz launch $(gz launch --versions)";
  ls /usr/lib/x86_64-linux-gnu/gz-launch-7/plugins/libgz-launch-websocket-server.so /opt/ros/jazzy/opt/gz_launch_vendor/lib/gz-launch-7/plugins/libgz-launch-websocket-server.so 2>/dev/null;
  dpkg-query -W libgz-sim8 libgz-launch7 libgz-transport13 libgz-msgs10 gz-harmonic ros-jazzy-gz-sim-vendor ros-jazzy-gz-transport-vendor ros-jazzy-gz-launch-vendor ros-jazzy-ros-gz-bridge 2>/dev/null'

src='[[ -r /opt/ros/jazzy/setup.bash ]] && source /opt/ros/jazzy/setup.bash; '
echo "== clock-advance + SIGINT (pendulum.sdf via script/run_scene.sh)"
s=$SECONDS
timeout 90 docker exec "$name" bash -c 'echo $$ >/tmp/driver.pid; exec bash script/run_scene.sh example/worlds/pendulum.sdf' >/tmp/r19-claude-$tag-driver.log 2>&1 &
driver=$!
x "$src"'timeout 40 bash -c "until gz topic -l | grep -Fxq /clock; do sleep 1; done; gz topic -e --json-output -t /clock -n 2"' | python3 -c '
import json, sys
d = json.JSONDecoder(); t = sys.stdin.read().lstrip()
a, o = d.raw_decode(t); b, _ = d.raw_decode(t[o:].lstrip())
st = lambda c: int(c.get("sim", {}).get("sec", "0")) * 10**9 + int(c.get("sim", {}).get("nsec", 0))
print("clock", st(a), "->", st(b), "advanced" if st(b) > st(a) else "NOT advanced")'
x 'kill -INT "$(cat /tmp/driver.pid)"'
wait "$driver"; rc=$?
tail -3 /tmp/r19-claude-$tag-driver.log; rm -f /tmp/r19-claude-$tag-driver.log
echo "== rc=$rc elapsed=$((SECONDS - s))s :: clock-advance + SIGINT (driver exit code)"

step physics_engine "$src"'timeout 75 bash test/integration/physics_engine.sh'
step visibility "$src"'timeout 45 bash script/run_scene.sh example/worlds/pendulum.sdf --driver test/integration/visibility_driver.py 2>&1 | sed "s/\x1b\[[0-9;]*m//g" | grep -vE "^\[(Msg|Dbg|Wrn)\]" | tail -4'
step camera_rgb "$src"'timeout 75 bash script/run_scene.sh example/camera_bot.yaml --driver test/integration/camera_output_driver.py 2>&1 | sed "s/\x1b\[[0-9;]*m//g" | grep -vE "^\[(Msg|Dbg|Wrn)\]" | tail -4'
step planar_lidar "$src"'timeout 75 bash script/run_scene.sh test/integration/planar_lidar.sdf --driver test/integration/planar_lidar_driver.py 2>&1 | sed "s/\x1b\[[0-9;]*m//g" | grep -vE "^\[(Msg|Dbg|Wrn)\]" | tail -4'
