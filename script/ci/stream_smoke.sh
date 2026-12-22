#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."

probe_dir=script/ci/stream_probe
container="gazebo-stream-smoke-$$-$RANDOM"
image="${GZ_SMOKE_IMAGE:-gazebo:${container}}"
source script/checkout_identity.sh
ros_domain_id=${GZ_CI_ROS_DOMAIN_ID:-$(gazebo_random_ros_domain)}
started=false
cleanup() {
  local status=$?
  if [[ "${started}" == true ]]; then
    if (( status != 0 )); then docker logs --tail 100 "${container}" >&2 || true; fi
    docker rm -f "${container}" >/dev/null || true
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

npm ci --prefix "${probe_dir}" --omit=dev --ignore-scripts
if [[ -z "${GZ_SMOKE_IMAGE:-}" ]]; then
  docker build --label "owner=${GZ_CI_OWNER:-gazebo-ci}" --target stream --build-arg TEST_TOOLS_IMAGE=scratch \
    --build-arg APT_MIRROR_UBUNTU=archive.ubuntu.com -t "${image}" .
fi

image_cmd=$(docker image inspect --format '{{json .Config.Cmd}}' "${image}")
if [[ "${image_cmd}" != '["sleep","infinity"]' ]]; then
  printf 'Expected %s CMD to be ["sleep","infinity"], got %s\n' "${image}" "${image_cmd}" >&2
  exit 1
fi

port=$(python3 -c 'import socket
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    print(sock.getsockname()[1])')
printf 'Testing WebSocket on port %s with GZ_PARTITION=%s\n' "${port}" "${container}"
docker run -d --init --label "owner=${GZ_CI_OWNER:-gazebo-ci}" --name "${container}" --network host \
  -e GZ_IP=127.0.0.1 -e ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST -e "ROS_DOMAIN_ID=${ros_domain_id}" -e "GZ_PARTITION=${container}" -e "GZ_WS_PORT=${port}" \
  -e GZ_WS_MAX_CONNECTIONS=1 \
  -e GZ_WORLD=pendulum.sdf -e GZ_RUN=1 -e GZ_PHYSICS_ENGINE=dart \
  -e MODEL_PATH=/smoke/sim_asset \
  -e GZ_SIM_RESOURCE_PATH=/smoke/models \
  -v "$PWD/example/worlds:/smoke/sim_asset:ro" -v "$PWD/models:/smoke/models:ro" \
  -w /smoke "${image}" gz-up stream
started=true
ready=false
for ((attempt = 0; attempt < 60; attempt++)); do
  if docker exec "${container}" bash -c '
    source "/opt/ros/${ROS_DISTRO}/setup.bash"
    gz service -l | grep -Fx /world/pendulum/create
  '; then
    ready=true
    break
  fi
  if [[ $(docker inspect -f '{{.State.Running}}' "${container}") != true ]]; then
    exit 1
  fi
  sleep 1
done
if [[ "${ready}" != true ]]; then
  echo "Gazebo did not advertise /world/pendulum/create" >&2
  exit 1
fi

spawn=$(docker exec "${container}" bash -c '
  source "/opt/ros/${ROS_DISTRO}/setup.bash"
  gz service -s /world/pendulum/create --reqtype gz.msgs.EntityFactory \
    --reptype gz.msgs.Boolean --timeout 5000 --req "$1"
' bash 'sdf_filename: "/smoke/models/gz_smoke_mesh/smoke.urdf", name: "gz_smoke_mesh"')
printf '%s\n' "${spawn}"
if [[ "${spawn}" != 'data: true' ]]; then
  echo "Gazebo did not accept the smoke test URDF" >&2
  exit 1
fi

node "${probe_dir}/probe.mjs" "ws://127.0.0.1:${port}" \
  models/gz_smoke_mesh/meshes/tetrahedron.obj --check-connection-limit

docker stop --time 15 "${container}" >/dev/null
status=$(docker wait "${container}")
if [[ "$status" != 0 ]]; then
  printf 'Stream shutdown exited with status %s\n' "$status" >&2
  exit 1
fi
