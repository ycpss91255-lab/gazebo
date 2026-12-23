#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/network_identity.sh"
gazebo_check_io_selection
stage=${GZ_SCENE_STAGE:-headless}
tty=(-i)
if [[ ! -t 0 ]]; then tty=(-T); fi
exec ./script/exec.sh -t "$stage" "${tty[@]}" -- bash -euc '
  if [[ ! -f script/run_scene.sh ]]; then
    cd src/gazebo
  fi
  exec bash script/run_scene.sh "$@"
' scene --stage "$stage" "$@"
