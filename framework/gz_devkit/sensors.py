"""Discover Harmonic sensor topics from SDF models and includes."""

from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

from .scene import resolve_model


@dataclass(frozen=True)
class Sensor:
    name: str
    kind: str
    topic: str
    message: str


_TYPES = {
    'camera': ('rgb', 'image', 'Image'),
    'depth_camera': ('depth', 'depth_image', 'Image'),
    'imu': ('imu', 'imu', 'IMU'),
    'gpu_lidar': ('lidar_2d', 'scan', 'LaserScan'),
}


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
            yield Sensor(sensor_name, kind, topic, message)
            if kind == 'lidar_2d':
                yield Sensor(sensor_name, 'lidar_3d', topic, message)
    for plugin in model.findall('plugin'):
        filename = plugin.get('filename', '')
        if 'joint-state-publisher' in filename:
            topic = plugin.findtext('topic') or f'{scope}/joint_state'
            yield Sensor(name, 'joint_state', '/' + topic.lstrip('/'), 'Model')
        if 'diff-drive' in filename:
            topic = plugin.findtext('topic') or f'/model/{name}/cmd_vel'
            yield Sensor(name, 'cmd_vel', '/' + topic.lstrip('/'), 'Twist')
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
        if path.is_dir():
            config = ET.parse(path / 'model.config').getroot()
            path /= config.findtext('sdf', 'model.sdf')
        model = ET.parse(path).getroot().find('model')
        if model is not None:
            name = include.findtext('name') or model.attrib['name']
            yield from _model_sensors(model, name, scope, (*roots, Path(path).parent))


def discover(world, roots):
    return list(_children(world, f'/world/{world.attrib["name"]}', roots))
