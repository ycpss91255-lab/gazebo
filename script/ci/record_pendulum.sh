#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
capture="${1:?Pass the absolute capture directory}"
suffix="$$-$RANDOM"
ros_domain_id=${GZ_CI_ROS_DOMAIN_ID:-$((RANDOM % 102))}

# Replace this placeholder with the first published viewer runtime version.
viewer_pin='ghcr.io/ycpss91255-lab/gazebo_web_viewer:FIRST_RELEASE_VERSION'
viewer_image="${VIEWER_IMAGE:-$viewer_pin}"
if [[ -z "${VIEWER_IMAGE:-}" && "${GITHUB_ACTIONS:-}" != true ]]; then
  viewer_src="${VIEWER_SRC:-../gazebo_web_viewer}"
  if [[ ! -f "$viewer_src/Dockerfile" ]]; then
    echo 'Set VIEWER_SRC to the gazebo_web_viewer checkout or VIEWER_IMAGE to a built runtime image.' >&2
    exit 1
  fi
  viewer_image="gazebo-web-viewer:gazebo-demo-$suffix"
  docker build --label owner=gazebo-ci --target runtime -t "$viewer_image" "$viewer_src"
elif [[ "$viewer_image" == *:FIRST_RELEASE_VERSION ]]; then
  echo 'demo-video needs a published gazebo_web_viewer runtime. Publish the first viewer release and replace FIRST_RELEASE_VERSION or set VIEWER_IMAGE to its pinned image.' >&2
  exit 1
elif [[ "${GITHUB_ACTIONS:-}" == true ]] && ! docker pull "$viewer_image"; then
  echo "Could not pull viewer runtime $viewer_image. Check the published version and package access." >&2
  exit 1
fi

sim_image="${GZ_DEMO_IMAGE:-gazebo:demo-stream-$suffix}"
if [[ -z "${GZ_DEMO_IMAGE:-}" ]]; then
  docker build --label owner=gazebo-ci --target stream --build-arg TEST_TOOLS_IMAGE=scratch \
    --build-arg APT_MIRROR_UBUNTU=archive.ubuntu.com -t "$sim_image" .
fi

sim="gazebo-demo-sim-$suffix"
viewer="gazebo-demo-viewer-$suffix"
browser="gazebo-demo-browser-$suffix"
read -r ws_port serve_port < <(node --input-type=module -e '
  import { createServer } from "node:net";
  import { once } from "node:events";
  const servers = [createServer(), createServer()];
  for (const server of servers) {
    server.listen(0, "127.0.0.1");
    await once(server, "listening");
  }
  console.log(...servers.map((server) => server.address().port));
  servers.forEach((server) => server.close());
')
cleanup() {
  if (( $? != 0 )); then
    docker logs --tail 50 "$viewer" >&2 || true
    docker logs --tail 50 "$sim" >&2 || true
  fi
  docker rm -f "$browser" "$viewer" "$sim" >/dev/null 2>&1 || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

docker run -d --label owner=gazebo-ci --init --network host --name "$sim" \
  -e "ROS_DOMAIN_ID=$ros_domain_id" -e "GZ_PARTITION=$sim" -e "GZ_WS_PORT=$ws_port" \
  -e GZ_WORLD=example/worlds/pendulum.sdf -e GZ_RUN=1 \
  --mount "type=bind,source=$PWD/example,target=/demo/example,readonly" \
  --workdir /demo "$sim_image"
docker run -d --label owner=gazebo-ci --init --network host --name "$viewer" \
  -e "SERVE_PORT=$serve_port" -e "GZ_WS_PORT=$ws_port" "$viewer_image"

docker run --rm --label owner=gazebo-ci --init --network host --ipc host --name "$browser" \
  --mount "type=bind,source=$capture,target=/capture" \
  --mount "type=bind,source=$PWD/script/ci/stream_probe,target=/probe,readonly" \
  --mount "type=bind,source=$PWD/test/e2e/record_scene.mjs,target=/record_scene.mjs,readonly" \
  mcr.microsoft.com/playwright:v1.55.1-noble bash -euc '
    mkdir /work
    cp /probe/package{,-lock}.json /probe/pendulum.mjs /record_scene.mjs /work/
    cd /work
    npm ci --ignore-scripts --no-audit --no-fund
    node record_scene.mjs "$@" /capture
  ' bash "$serve_port" "$ws_port"
