#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
export GZ_BRIDGE_IMAGE=${GZ_BRIDGE_IMAGE:-gazebo:jazzy-$$-$RANDOM}
bash script/ci/ros_image.sh
bash script/ci/ros_isolation.sh
docker run --rm --label "owner=${GZ_CI_OWNER:-gazebo-ci}" \
  -v "$PWD/example/ros2/src:/src:ro" "$GZ_BRIDGE_IMAGE" bash -ec '
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends ros-jazzy-ament-lint-auto \
      ros-jazzy-ament-lint-common ros-jazzy-ament-cmake ros-jazzy-rclcpp \
      ros-jazzy-rclpy ros-jazzy-sensor-msgs ros-jazzy-geometry-msgs \
      python3-colcon-common-extensions python3-pytest
    mkdir /ws
    cd /ws
    colcon build --base-paths /src --packages-select example_app_cpp example_app_py
    status=0
    colcon test --event-handlers console_direct+ --base-paths /src --packages-select example_app_cpp example_app_py --return-code-on-test-failure || status=$?
    colcon test-result --all --verbose
    test "$status" = 0
    test -n "$(find build -name "*.xml" -path "*test_results*" -print -quit)"
  '
