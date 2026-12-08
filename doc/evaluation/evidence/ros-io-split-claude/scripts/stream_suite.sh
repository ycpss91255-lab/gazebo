#!/usr/bin/env bash
# Usage: stream_suite.sh <image> <repo-dir> <tag>
# R19_EXTRA_ENV (optional, word-split) adds docker run flags, e.g. the
# ROS_DOMAIN_ID / ROS_AUTOMATIC_DISCOVERY_RANGE that main (after #58) requires.
# Same flow as script/ci/stream_smoke.sh, but without sourcing ROS for the
# gz CLI, and with the Node probe run from a node:22-slim container because
# the host has no Node. The probe connects to the gz-launch WebsocketServer,
# checks the connection limit, the spawned URDF mesh asset, and pendulum motion.
set -uo pipefail
image=$1 repo=$2 tag=$3
name="r19-claude-stream-$tag-$$"
probe="$HOME/r19-eval-claude/probe-$tag"
rm -rf "$probe"; cp -a "$repo/script/ci/stream_probe" "$probe"
port=$(python3 -c 'import socket
s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
trap 'docker rm -f "$name" >/dev/null 2>&1' EXIT
docker run -d --init --label owner=claude-r19-eval --name "$name" ${R19_EXTRA_ENV:-} --network host \
  -e "GZ_PARTITION=$name" -e "GZ_WS_PORT=$port" -e GZ_WS_MAX_CONNECTIONS=1 \
  -e GZ_WORLD=pendulum.sdf -e GZ_RUN=1 -e GZ_PHYSICS_ENGINE=dart \
  -e MODEL_PATH=/smoke/sim_asset -e GZ_SIM_RESOURCE_PATH=/smoke/models \
  -v "$repo/example/worlds:/smoke/sim_asset:ro" -v "$repo/models:/smoke/models:ro" \
  -w /smoke "$image" >/dev/null
src='[[ -r /opt/ros/jazzy/setup.bash ]] && source /opt/ros/jazzy/setup.bash; '
docker exec -d "$name" bash -c 'gz-up stream > /tmp/gz-up.log 2>&1'
start=$SECONDS
for _ in $(seq 60); do
  docker exec "$name" bash -c "$src"'gz service -l | grep -Fxq /world/pendulum/create' && break
  sleep 1
done
echo "world up after $((SECONDS - start))s"
docker exec "$name" bash -c "$src"'gz service -s /world/pendulum/create --reqtype gz.msgs.EntityFactory --reptype gz.msgs.Boolean --timeout 5000 --req "sdf_filename: \"/smoke/models/gz_smoke_mesh/smoke.urdf\", name: \"gz_smoke_mesh\""'
docker exec "$name" bash -c 'pgrep -af "gz launch|gz-launch|ruby" | head -3'
docker run --rm --label owner=claude-r19-eval --network host --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$probe:/probe" \
  -v "$repo/models:/models:ro" -w /probe node:22-slim bash -c \
  "npm ci --omit=dev --ignore-scripts --no-audit --no-fund >/dev/null && node probe.mjs ws://127.0.0.1:$port /models/gz_smoke_mesh/meshes/tetrahedron.obj --check-connection-limit"
rc=$?
echo "== probe rc=$rc"
docker exec "$name" cat /tmp/gz-up.log | sed 's/\x1b\[[0-9;]*m//g' | grep -E 'gz-up|Physics.cc|websocket|Websocket' | head -8
rm -rf "$probe"
exit $rc
