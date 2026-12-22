#!/usr/bin/env bash
set -euo pipefail
docker build --label "owner=${GZ_CI_OWNER:-gazebo-ci}" \
  --build-arg "ROS_IMAGE=${GZ_ROS_EXAMPLE_IMAGE:-ros:jazzy@sha256:72ddfbf080e5aa3f12270626523dbfd8f38a2becb494ef19d40850196bf33adb}" \
  -t "${GZ_BRIDGE_IMAGE:?}" script/ci/ros
