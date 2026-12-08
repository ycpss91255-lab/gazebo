# Throwaway evaluation image: ROS 2 Jazzy + ros_gz_bridge only, no Gazebo server.
FROM ros:jazzy-ros-base
RUN apt-get update && apt-get install -y --no-install-recommends \
        ros-jazzy-ros-gz-bridge \
        ros-jazzy-ros2topic \
    && rm -rf /var/lib/apt/lists/*
