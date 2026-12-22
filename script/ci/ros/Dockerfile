ARG ROS_IMAGE=ros:jazzy@sha256:72ddfbf080e5aa3f12270626523dbfd8f38a2becb494ef19d40850196bf33adb
FROM ${ROS_IMAGE}
ARG ROS_IMAGE
RUN printf '%s\n' "$ROS_IMAGE" | grep -Eq ':[^/@:]+@sha256:[0-9a-f]{64}$' || { echo "ROS_IMAGE requires name:tag@sha256:<digest>" >&2; exit 1; }
RUN apt-get update && apt-get install -y --no-install-recommends \
        ros-jazzy-ros-gz-bridge ros-jazzy-ros2topic \
    && rm -rf /var/lib/apt/lists/*
COPY fastdds.xml /fastdds.xml
ENV FASTRTPS_DEFAULT_PROFILES_FILE=/fastdds.xml
