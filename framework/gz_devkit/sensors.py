"""Discover Harmonic sensor topics from SDF models and includes."""

from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from .scene import model_file, resolve_model


@dataclass(frozen=True)
class Sensor:
    name: str
    kind: str
    topic: str
    message: str
    frame: str | None = None
    rate: float | None = None
    mode: str | None = None


_TYPES = {
    'camera': ('rgb', 'image', 'Image'),
    'depth_camera': ('depth', 'depth_image', 'Image'),
    'imu': ('imu', 'imu', 'IMU'),
    'gpu_lidar': ('lidar_2d', 'scan', 'LaserScan'),
}


_CONTROLLERS = {
    'JointPositionController': ('joint-position-controller', 'position'),
    'JointController': ('joint-controller', 'velocity'),
    'ApplyJointForce': ('apply-joint-force', 'effort'),
}


def _joint_commands(plugin, model):
    system = plugin.get('name', '').split('::')[-1]
    filename = plugin.get('filename', '')
    for cls, (stem, mode) in _CONTROLLERS.items():
        if system == cls or f'-{stem}-system' in filename:
            break
    else:
        return
    joints = [j.text.strip() for j in plugin.findall('joint_name') if j.text and j.text.strip()]
    if not joints:
        return
    prefix = f'/model/{model}'
    base = f'{prefix}/joint/{joints[0]}'
    if mode == 'effort':
        yield Sensor(joints[0], 'joint_command', f'{base}/cmd_force', 'Double', mode=mode)
        return
    actuators = (plugin.find('actuator_number') is not None and
                 plugin.findtext('use_actuator_msg', '').strip().lower() in ('true', '1'))
    topic = plugin.findtext('topic')
    if not topic:
        sub = plugin.findtext('sub_topic')
        if sub:
            topic = f'{prefix}/{sub}'
        elif actuators:
            topic = '/actuators'
        elif mode == 'position':
            topic = f"{base}/{plugin.findtext('joint_index', '0')}/cmd_pos"
        else:
            topic = f'{base}/cmd_vel'
    for joint in joints:
        yield Sensor(joint, 'joint_command', '/' + topic.lstrip('/'),
                     'Actuators' if actuators else 'Double', mode=mode)


def _pose_topic(plugin, name, scope):
    custom = plugin.findtext('topic')
    if custom is None:
        return '/' + scope.split('/', 3)[-1].lstrip('/') + '/pose'
    custom = custom.strip()
    if (custom in ('', '/') or len(custom.encode('utf-8')) > 65535 or
            any(token in custom for token in ('~', ' ', '//', '@', ':='))):
        raise ValueError(f'PosePublisher on model {name!r}: invalid <topic>{custom}</topic>')
    return '/' + custom.removeprefix('/')


def _model_sensors(model, name, scope, roots):
    scope = f'{scope}/model/{name}'
    for link in model.findall('link'):
        for sensor in link.findall('sensor'):
            entry = _TYPES.get(sensor.get('type'))
            if entry is None:
                continue
            kind, suffix, message = entry
            sensor_name = sensor.attrib['name']
            topic = sensor.findtext('topic') or (
                f'{scope}/link/{link.attrib["name"]}/sensor/{sensor_name}/{suffix}')
            topic = '/' + topic.lstrip('/')
            frame = sensor.findtext('gz_frame_id') or sensor.findtext('frame_id') or sensor_name
            rate = float(sensor.findtext('update_rate') or 0)
            yield Sensor(sensor_name, kind, topic, message, frame, rate)
            if kind in ('rgb', 'depth'):
                info = sensor.findtext('camera/camera_info_topic') or (
                    topic.rpartition('/')[0] + '/camera_info')
                yield Sensor(sensor_name, 'camera_info', '/' + info.lstrip('/'),
                             'CameraInfo', frame, rate)
            if kind == 'lidar_2d':
                yield Sensor(sensor_name, 'lidar_3d', topic, message, frame, rate)
    for plugin in model.findall('plugin'):
        filename = plugin.get('filename', '')
        yield from _joint_commands(plugin, name)
        if 'joint-state-publisher' in filename:
            topic = plugin.findtext('topic') or f'{scope}/joint_state'
            yield Sensor(name, 'joint_state', '/' + topic.lstrip('/'), 'Model')
        system = plugin.get('name', '').split('::')[-1]
        if 'diff-drive' in filename or system == 'DiffDrive':
            topic = plugin.findtext('topic') or f'/model/{name}/cmd_vel'
            yield Sensor(name, 'cmd_vel', '/' + topic.lstrip('/'), 'Twist')
            tf = plugin.findtext('tf_topic') or f'/model/{name}/tf'
            yield Sensor(name, 'tf', '/' + tf.lstrip('/'), 'Pose_V')
        if 'pose-publisher' in filename or system == 'PosePublisher':
            topic = _pose_topic(plugin, name, scope)
            vector = plugin.findtext('use_pose_vector_msg', '').strip().lower() in ('true', '1')
            message = 'Pose_V' if vector else 'Pose'
            yield Sensor(name, 'tf', topic.removesuffix('/'), message)
            if plugin.findtext('static_publisher', '').strip().lower() in ('true', '1'):
                yield Sensor(name, 'tf', topic + '_static', message)
    yield from _children(model, scope, roots)


def _children(parent, scope, roots):
    for model in parent.findall('model'):
        yield from _model_sensors(model, model.attrib['name'], scope, roots)
    for include in parent.findall('include'):
        try:
            path, _ = resolve_model(include.findtext('uri'), roots)
        except (FileNotFoundError, ValueError):
            # Gazebo can resolve Fuel assets or resources unknown to this checkout.
            continue
        path = model_file(path)
        model = ET.parse(path).getroot().find('model')
        if model is not None:
            name = include.findtext('name') or model.attrib['name']
            yield from _model_sensors(model, name, scope, (*roots, Path(path).parent))


def discover(world, roots):
    sensors = []
    extras = []
    for entry in _children(world, f'/world/{world.attrib["name"]}', roots):
        if entry.kind in ('camera_info', 'joint_command', 'tf'):
            extras.append(entry)
        else:
            sensors.append(entry)
    return [*sensors, *extras, Sensor('clock', 'clock', '/clock', 'Clock')]
