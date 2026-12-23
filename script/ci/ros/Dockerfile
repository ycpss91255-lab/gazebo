ARG ROS_IMAGE=ros:jazzy@sha256:72ddfbf080e5aa3f12270626523dbfd8f38a2becb494ef19d40850196bf33adb
FROM ${ROS_IMAGE}
ARG ROS_IMAGE
RUN printf '%s\n' "$ROS_IMAGE" | grep -Eq ':[^/@:]+@sha256:[0-9a-f]{64}$' || { echo "ROS_IMAGE requires name:tag@sha256:<digest>" >&2; exit 1; }
ARG ROS_APT_SNAPSHOT=2026-11-16
ENV ROS_APT_SNAPSHOT=${ROS_APT_SNAPSHOT}
COPY snapshot.asc /etc/apt/keyrings/ros-snapshot.asc
COPY install-jazzy.sh /install-jazzy.sh
RUN bash /install-jazzy.sh ros-jazzy-ament-lint-auto \
      ros-jazzy-ament-lint-common ros-jazzy-ament-cmake ros-jazzy-rclcpp \
      ros-jazzy-rclpy ros-jazzy-sensor-msgs ros-jazzy-geometry-msgs \
      python3-colcon-common-extensions python3-pytest
