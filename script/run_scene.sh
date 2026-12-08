#!/usr/bin/env bash
set -eo pipefail
# shellcheck disable=SC1090
source "/opt/ros/${ROS_DISTRO:-jazzy}/setup.bash"
repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$repo/framework${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -B -m gz_devkit.run_scene "$@"
