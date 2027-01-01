#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
source script/ci/ros_io.sh
bash script/ci/ros_isolation.sh
client="gzws/${GZ_CI_OWNER:-gazebo-ci}:jazzy-$$-$RANDOM"
docker build --label ws=gazebo_ws --label "owner=${GZ_CI_OWNER:-gazebo-ci}" -t "$client" script/ci/ros
trap 'docker image rm "$client" >/dev/null' EXIT
bash script/ci/ros_drive.sh "$client"
