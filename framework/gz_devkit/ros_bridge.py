"""Reference IO plugin using the Jazzy ros_gz_bridge executable."""

import subprocess
import sys

from .driver import stop_process


_KNOWN_KINDS = {
    'rgb', 'depth', 'lidar_2d', 'lidar_3d', 'imu', 'joint_state', 'cmd_vel',
    'camera_info', 'joint_command', 'clock', 'tf',
}

_ROS_TYPES = {
    'Image': 'sensor_msgs/msg/Image',
    'Model': 'sensor_msgs/msg/JointState',
    'IMU': 'sensor_msgs/msg/Imu',
    'LaserScan': 'sensor_msgs/msg/LaserScan',
    'Twist': 'geometry_msgs/msg/Twist',
}


def start_bridge(path, env):
    from pathlib import Path

    if not Path(path).is_file():
        raise FileNotFoundError(f'GZ_BRIDGE_CONFIG file does not exist: {path}')
    process = subprocess.Popen(
        ['ros2', 'run', 'ros_gz_bridge', 'parameter_bridge', '--ros-args',
         '-p', f'config_file:={path}'], env=env, start_new_session=True,
    )
    return lambda: stop_process(process)


def setup(world_name, model_name, config):
    """Bridge discovered sensors to ROS and velocity commands to Gazebo."""
    import yaml

    bridges = {}
    for sensor in config['sensors']:
        if sensor.kind not in _KNOWN_KINDS:
            print(f'Warning: skipping unknown sensor kind {sensor.kind!r}', file=sys.stderr)
            continue
        if sensor.message not in _ROS_TYPES:
            continue
        command = sensor.kind == 'cmd_vel'
        ros_topic = '/joint_states' if sensor.kind == 'joint_state' and (
            sensor.name == model_name) else sensor.topic
        bridges[sensor.topic] = {
            'ros_topic_name': ros_topic,
            'gz_topic_name': sensor.topic,
            'ros_type_name': _ROS_TYPES[sensor.message],
            'gz_type_name': f'gz.msgs.{sensor.message}',
            'direction': 'ROS_TO_GZ' if command else 'GZ_TO_ROS',
        }
    path = config['directory'] / 'ros-bridge.yaml'
    path.write_text(yaml.safe_dump(list(bridges.values())))
    return start_bridge(path, config['env'])
