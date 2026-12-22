ARG ROS_IMAGE=ros:jazzy
FROM ${ROS_IMAGE}
RUN apt-get update && apt-get install -y --no-install-recommends \
        ros-jazzy-ros-gz-bridge ros-jazzy-ros2topic \
    && rm -rf /var/lib/apt/lists/*
COPY fastdds.xml /fastdds.xml
ENV FASTRTPS_DEFAULT_PROFILES_FILE=/fastdds.xml
