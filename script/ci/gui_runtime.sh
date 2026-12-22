#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/../.."
run_id="gazebo-gui-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-$$}"
artifacts="${GUI_TEST_ARTIFACTS:-.demo-artifacts/gui-runtime}"
mkdir -p "$artifacts"
artifacts="$(realpath "$artifacts")"
rm -f -- "$artifacts/gazebo-gui.png" "$artifacts/gazebo-server.log" "$artifacts/gazebo-gui.log"

cleanup_images() {
  docker rmi "${run_id}:test" "${run_id}:gui" || true
}
trap cleanup_images EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

docker build --label "owner=${GUI_TEST_OWNER:-$run_id}" --target gui --build-arg TEST_TOOLS_IMAGE=scratch \
  --build-arg APT_MIRROR_UBUNTU=archive.ubuntu.com \
  --build-arg USER_NAME="$(id -un)" --build-arg USER_UID="$(id -u)" \
  --build-arg USER_GROUP="$(id -gn)" --build-arg USER_GID="$(id -g)" \
  --tag "${run_id}:gui" .
docker build --label "owner=${GUI_TEST_OWNER:-$run_id}" --build-arg "GUI_IMAGE=${run_id}:gui" --build-arg "RUN_USER=$(id -un)" \
  --tag "${run_id}:test" test/gui

docker run --rm --init --name "$run_id" --label "owner=${GUI_TEST_OWNER:-$run_id}" --shm-size=512m \
  -e GZ_PARTITION="$run_id" -e LIBGL_ALWAYS_SOFTWARE=1 -e QT_QPA_PLATFORM=xcb -e PYTHONDONTWRITEBYTECODE=1 \
  -e GUI_TEST_ARTIFACTS=/evidence \
  -v "${PWD}/test/gui:/workspace/test/gui:ro" \
  -v "${PWD}/example/worlds:/workspace/example/worlds:ro" \
  -v "${artifacts}:/evidence" --entrypoint xvfb-run "${run_id}:test" \
  -a -s '-screen 0 1280x960x24 +extension GLX +render -noreset' \
  timeout -k 10s 150s /usr/bin/python3 -m pytest -p no:cacheprovider -qs \
  /workspace/test/gui/test_gui_runtime.py
