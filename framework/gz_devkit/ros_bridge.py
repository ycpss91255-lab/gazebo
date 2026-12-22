"""Reference IO plugin generating configuration for the Jazzy sidecar."""


_ROS_TYPES = {
    'Image': 'sensor_msgs/msg/Image',
    'Model': 'sensor_msgs/msg/JointState',
    'IMU': 'sensor_msgs/msg/Imu',
    'LaserScan': 'sensor_msgs/msg/LaserScan',
    'Twist': 'geometry_msgs/msg/Twist',
}


def setup(world_name, model_name, config):
    """Write mappings for the external Jazzy parameter bridge."""
    import yaml

    bridges = {}
    for sensor in config['sensors']:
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
    data = yaml.safe_dump(list(bridges.values()))
    if 'write_io_file' in config:
        config['write_io_file']('ros-bridge.yaml', data)
        config['mark_ready']()
        return
    path = config['directory'] / 'ros-bridge.yaml'
    pending = path.with_suffix('.tmp')
    pending.write_text(data)
    pending.replace(path)
