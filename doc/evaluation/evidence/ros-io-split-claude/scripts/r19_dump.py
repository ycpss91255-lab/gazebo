"""GZ_IO_PLUGIN for the evaluation: run the repo's ros_bridge.setup() unchanged,
but instead of spawning ros2 (absent in the ROS-free image) copy the generated
parameter_bridge YAML to /out so a separate ROS container can serve it."""

import shutil

import gz_devkit.ros_bridge as ros_bridge


def setup(world, model, config):
    def dump(path, env):
        shutil.copy(path, '/out/ros-bridge.yaml')
        return lambda: None

    ros_bridge.start_bridge = dump
    return ros_bridge.setup(world, model, config)
