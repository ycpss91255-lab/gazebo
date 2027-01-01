#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
source script/checkout_identity.sh
name="gazebo-r2-headless-$$-$RANDOM"
ros_domain_id=${GZ_CI_ROS_DOMAIN_ID:-${GZ_CHECKOUT_ROS_DOMAIN_ID:-}}
if [[ -z "$ros_domain_id" ]]; then ros_domain_id=$(gazebo_random_ros_domain); fi
image="${GZ_HEADLESS_IMAGE:-gazebo:$name}"
log=$(mktemp)
cleanup() {
  if (( $? != 0 )); then tail -45 "$log" >&2; fi
  docker rm -f "$name" >/dev/null 2>&1 || true
  rm -f "$log"
}
trap cleanup EXIT
if [[ ! -v GZ_HEADLESS_IMAGE ]]; then
  docker build --label "owner=${GZ_CI_OWNER:-gazebo-ci}" --target headless --build-arg TEST_TOOLS_IMAGE=scratch \
    --build-arg APT_MIRROR_UBUNTU=archive.ubuntu.com -t "$image" .
fi
docker run -d --init --network none --label ws=gazebo_ws --label "owner=${GZ_CI_OWNER:-gazebo-ci}" --name "$name" \
  -e GZ_IP=127.0.0.1 -e "GZ_PARTITION=$name" -e "GZ_RUN=${GZ_RUN:-1}"  \
  -e ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST -e "ROS_DOMAIN_ID=$ros_domain_id" \
  -v "$PWD:/repo:ro" -w /repo "$image"
gz() {
  docker exec "$name" "$@"
}
if [[ $(docker top "$name" -eo pid,args) == *'gz sim'* ]]; then
  echo 'Expected an idle container' >&2
  exit 1
fi
timeout 90 docker exec "$name" bash -ec \
  'echo $$ >/tmp/driver.pid; exec bash script/run_scene.sh "$@"' bash \
  example/worlds/pendulum.sdf >"$log" 2>&1 &
driver=$!
gz timeout 40 bash -ec 'until gz topic -l | grep -Fxq /clock; do sleep 1; done; exec gz topic -e --json-output -t /clock -n 2' | python3 -c '
import json, sys
decoder = json.JSONDecoder()
text = sys.stdin.read().lstrip()
first, offset = decoder.raw_decode(text)
second, _ = decoder.raw_decode(text[offset:].lstrip())
def value(clock):
    return clock.get("sim", {}).get("sec", "0"), clock.get("sim", {}).get("nsec", 0)
def stamp(clock):
    sec, nsec = value(clock)
    return int(sec) * 10**9 + int(nsec)
if stamp(second) <= stamp(first):
    sys.exit(f"Simulation clock did not advance: {first}, {second}")
print("Simulation clock advanced")
'
docker exec "$name" bash -ec 'kill -INT "$(cat /tmp/driver.pid)"'
wait "$driver"
echo 'Driver exited 0 after SIGINT'
if [[ ${GZ_HEADLESS_CLOCK_ONLY:-0} == 1 ]]; then exit 0; fi
gz timeout 75 bash test/integration/physics_engine.sh
gz timeout 45 bash script/run_scene.sh example/worlds/pendulum.sdf \
  --driver test/integration/visibility_driver.py
gz timeout 75 bash script/run_scene.sh example/camera_bot.yaml \
  --driver test/integration/camera_output_driver.py
gz timeout 75 bash script/run_scene.sh test/integration/planar_lidar.sdf \
  --driver test/integration/planar_lidar_driver.py
