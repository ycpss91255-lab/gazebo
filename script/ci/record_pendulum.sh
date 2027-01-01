#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
capture="${1:?Pass the absolute capture directory}"
suffix="$$-$RANDOM"
source script/checkout_identity.sh
ros_domain_id=${GZ_CI_ROS_DOMAIN_ID:-$(gazebo_random_ros_domain)}

capture_viewer() {
  docker run --rm --label "owner=${GZ_CI_OWNER:-gazebo-ci}" --init --network host --ipc host --name "gazebo-demo-browser-$suffix" \
    --mount "type=bind,source=$capture,target=/capture" \
    --mount "type=bind,source=$PWD/script/ci/stream_probe,target=/probe,readonly" \
    --mount "type=bind,source=$PWD/test/e2e/record_scene.mjs,target=/record_scene.mjs,readonly" \
    mcr.microsoft.com/playwright:v1.55.1-noble@sha256:2f29369043d81d6d69a815ceb80760f55e85f5020371ad06a4d996f18503ad1c bash -euc '
      mkdir /work
      cp /probe/package{,-lock}.json /probe/pendulum.mjs /record_scene.mjs /work/
      cd /work
      npm ci --ignore-scripts --no-audit --no-fund
      node record_scene.mjs "$3" "$4" /capture "$1" "$2"
    ' bash "${GZ_VISUAL_ONLY:-}" "${GZ_DEMO_TARGET:-pendulum}" "$1" "$2"
}

if [[ -n ${GZ_DEMO_SERVE_PORT:-} || -n ${GZ_DEMO_WS_PORT:-} ]]; then
  capture_viewer "${GZ_DEMO_SERVE_PORT:?Set both recording ports}" "${GZ_DEMO_WS_PORT:?Set both recording ports}"
  exit 0
fi

viewer_image="${VIEWER_IMAGE:-${GZ_VIEWER_IMAGE:-}}"
if [[ -z "$viewer_image" ]]; then
  viewer_src="${VIEWER_SRC:-../gazebo_web_viewer}"
  if [[ ! -f "$viewer_src/Dockerfile" ]]; then
    echo 'Set VIEWER_SRC to the gazebo_web_viewer checkout or VIEWER_IMAGE to a built runtime image.' >&2
    exit 1
  fi
  viewer_image="gazebo-web-viewer:gazebo-demo-$suffix"
  docker build --label "owner=${GZ_CI_OWNER:-gazebo-ci}" --target runtime -t "$viewer_image" "$viewer_src"
fi

sim_image="${GZ_DEMO_IMAGE:-gazebo:demo-stream-$suffix}"
if [[ -z "${GZ_DEMO_IMAGE:-}" ]]; then
  docker build --label "owner=${GZ_CI_OWNER:-gazebo-ci}" --target stream --build-arg TEST_TOOLS_IMAGE=scratch \
    --build-arg APT_MIRROR_UBUNTU=archive.ubuntu.com -t "$sim_image" .
fi

sim="gazebo-demo-sim-$suffix"
viewer="gazebo-demo-viewer-$suffix"
read -r ws_port serve_port < <(python3 -c '
import socket
with socket.socket() as ws, socket.socket() as serve:
    for listener in (ws, serve):
        listener.bind(("127.0.0.1", 0))
    print(ws.getsockname()[1], serve.getsockname()[1])
')
cleanup() {
  if (( $? != 0 )); then
    docker logs --tail 50 "$viewer" >&2 || true
    docker logs --tail 50 "$sim" >&2 || true
  fi
  docker rm -f "$viewer" "$sim" >/dev/null 2>&1 || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

docker run -d --label "owner=${GZ_CI_OWNER:-gazebo-ci}" --init -p "127.0.0.1:$ws_port:$ws_port" -p "127.0.0.1:$serve_port:$serve_port" --name "$sim" \
  -e GZ_IP=127.0.0.1 -e ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST -e "ROS_DOMAIN_ID=$ros_domain_id" -e "GZ_PARTITION=$sim" -e "GZ_WS_PORT=$ws_port" \
  -e GZ_WORLD=example/worlds/pendulum.sdf -e "GZ_RUN=${GZ_RUN:-1}" \
  --mount "type=bind,source=$PWD/example,target=/demo/example,readonly" \
  --workdir /demo "$sim_image" gz-up stream
docker run -d --label "owner=${GZ_CI_OWNER:-gazebo-ci}" --init --network "container:$sim" --name "$viewer" \
  -e "SERVE_PORT=$serve_port" -e "GZ_WS_PORT=$ws_port" "$viewer_image"

capture_viewer "$serve_port" "$ws_port"

docker stop --signal SIGINT --time 15 "$sim" >/dev/null
status=$(docker wait "$sim")
if [[ "$status" != 0 ]]; then
  printf 'Stream shutdown exited with status %s\n' "$status" >&2
  exit 1
fi
