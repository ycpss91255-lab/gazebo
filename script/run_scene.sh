#!/usr/bin/env bash
set -eo pipefail
# shellcheck disable=SC1090
source "/opt/ros/${ROS_DISTRO:-jazzy}/setup.bash"
export PYTHONPATH="$PWD/framework${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -B -m gz_devkit.run_scene "$@"
