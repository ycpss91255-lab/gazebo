#!/usr/bin/env bash
set -euo pipefail
docker build --label "owner=${GZ_CI_OWNER:-gazebo-ci}" \
  --build-arg "ROS_IMAGE=${GZ_ROS_EXAMPLE_IMAGE:-ros:jazzy}" \
  -t "${GZ_BRIDGE_IMAGE:?}" script/ci/ros
