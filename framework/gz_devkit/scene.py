"""Resolve scene assets and assemble an SDF world."""

from dataclasses import dataclass, replace
from math import cos, radians, sin
import os
from pathlib import Path
from urllib.parse import unquote, urlparse
from xml.etree import ElementTree as ET


@dataclass(frozen=True)
class SpawnSpec:
    name: str
    path: Path
    uri: str
    xyz: tuple
    rpy: tuple
    mobility: str | None
    visible: bool = True


def model_roots():
    return tuple(dict.fromkeys(
        Path(root).resolve()
        for root in (os.environ.get('MODEL_PATH', '') + ':' +
                     os.environ.get('GZ_SIM_RESOURCE_PATH', '')).split(':')
        if root
    ))


def resolve_model(model, roots):
    if model.startswith('file://'):
        path = Path(unquote(urlparse(model).path)).resolve()
        if not (path.is_file() or (path / 'model.config').is_file()):
            raise FileNotFoundError(f'Model {model!r} not found')
        return path, path.as_uri()
    relative = model.removeprefix('package://').removeprefix('model://')
    if '://' in relative:
        raise ValueError(f'Unsupported model URI: {model}')
    for root in roots:
        root = Path(root).resolve()
        path = (root / relative).resolve()
        if path.is_file() or (path / 'model.config').is_file():
            uri = ('model://' + path.relative_to(root).as_posix()
                   if path.is_relative_to(root) else path.as_uri())
            return path, uri
    raise FileNotFoundError(f'Model {model!r} not found in roots: {", ".join(map(str, roots))}')


def _reject_sensors(value):
    if isinstance(value, dict):
        if 'sensors' in value:
            raise ValueError('Scene YAML sensors must be authored in the model SDF')
        for child in value.values():
            _reject_sensors(child)
    elif isinstance(value, list):
        for child in value:
            _reject_sensors(child)


def load_scene(path):
    import yaml

    scene = yaml.safe_load(Path(path).read_text())
    if not isinstance(scene, dict):
        raise ValueError(f'Expected a scene mapping in {path}')
    _reject_sensors(scene)
    return scene


def rpy_to_quat(rpy):
    """Convert degrees to a quaternion in w, x, y, z order."""
    cr, cp, cy = [cos(radians(v) / 2) for v in rpy]
    sr, sp, sy = [sin(radians(v) / 2) for v in rpy]
    return (cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy,
            cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy)


def _vector(mapping, key):
    values = mapping.get(key, [0, 0, 0])
    if not isinstance(values, (list, tuple)) or len(values) != 3:
        raise ValueError(f'{key} must contain three numbers')
    return tuple(map(float, values))


def _expand(entry, roots, robot):
    model = entry['model']
    if entry.get('variant'):
        raise ValueError('SDF has no named USD variants. Select the variant through model.')
    path, uri = resolve_model(model, roots)
    pose = entry.get('pose', {})
    xyz, rpy = _vector(pose, 'xyz'), _vector(pose, 'rpy')
    spacing = _vector(entry, 'spacing')
    count = 1 if robot else entry.get('count', 1)
    mobility = entry.get('mobility')
    if type(count) is not int or count < 1:
        raise ValueError('count must be a positive integer')
    if mobility not in (None, 'static', 'dynamic'):
        raise ValueError('mobility must be static or dynamic')
    overrides = entry.get('spawn_overrides', {})
    if not isinstance(overrides, dict):
        raise ValueError('spawn_overrides must be a mapping')
    unknown = overrides.keys() - {'visible'}
    if unknown:
        raise ValueError(f'Unknown spawn_overrides keys {sorted(map(str, unknown))}; allowed: visible')
    visible = overrides.get('visible', True)
    if type(visible) is not bool:
        raise ValueError('spawn_overrides.visible must be a boolean')
    name = entry.get('name', path.parent.name if path.name == 'model.sdf' else path.stem)
    for index in range(count):
        instance = name if count == 1 else f'{name}_{index}'
        yield SpawnSpec(instance, path, uri,
                        tuple(pos + delta * index for pos, delta in zip(xyz, spacing)),
                        rpy, mobility, visible)


def to_spawn_specs(scene, roots):
    _reject_sensors(scene)
    roots = tuple(roots)
    specs = list(_expand(scene['robot'], roots, True)) if 'robot' in scene else []
    for entry in scene.get('objects', []):
        for spec in _expand(entry, roots, False):
            name = spec.name
            suffix = 1
            while any(existing.name == spec.name for existing in specs):
                spec = replace(spec, name=f'{name}_{suffix}')
                suffix += 1
            specs.append(spec)
    return specs


def sun():
    return ET.fromstring('''<light type="directional" name="sun">
      <pose>0 0 10 0 0 0</pose><diffuse>0.9 0.9 0.9 1</diffuse>
      <direction>-0.5 0.1 -0.9</direction><cast_shadows>true</cast_shadows>
    </light>''')


def model_file(path):
    if path.is_dir():
        config = ET.parse(path / 'model.config').getroot()
        return path / config.findtext('sdf', 'model.sdf')
    return path


def _stage_hidden_model(path, roots, directory, staged):
    path = model_file(path).resolve()
    if path in staged:
        return staged[path]
    output = directory / f'hidden-{len(staged)}.sdf'
    staged[path] = output
    sdf = ET.parse(path)
    for link in sdf.iter('link'):
        for visual in link.findall('visual'):
            link.remove(visual)
    # Keep include modifiers and resolve assets relative to their original SDF.
    for uri in sdf.iter('uri'):
        value = uri.text.strip()
        if '://' not in value and not Path(value).is_absolute():
            local = path.parent / value
            if local.exists():
                uri.text = local.resolve().as_uri()
    for include in sdf.iter('include'):
        uri = include.find('uri')
        child, _ = resolve_model(uri.text.strip(), (path.parent, *roots))
        uri.text = _stage_hidden_model(child, roots, directory, staged).as_uri()
    sdf.write(output, encoding='utf-8')
    return output


def build_world(scene, roots, *, staging_dir=None):
    roots = tuple(roots)
    staged = {}
    sdf = ET.Element('sdf', version='1.9')
    world = ET.SubElement(sdf, 'world', name=scene.get('name', 'scene'))
    for system in ('Physics', 'UserCommands', 'SceneBroadcaster', 'Sensors', 'Imu'):
        filename = ''.join(('-' if c.isupper() else '') + c.lower() for c in system).lstrip('-')
        plugin = ET.SubElement(world, 'plugin', filename=f'gz-sim-{filename}-system',
                               name=f'gz::sim::systems::{system}')
        if system == 'Sensors':
            ET.SubElement(plugin, 'render_engine').text = 'ogre2'
    environment = scene.get('environment', {})
    if environment.get('light', True):
        world.append(sun())
    if environment.get('ground_plane', True):
        world.append(ET.fromstring('''<model name="ground_plane">
          <static>true</static><link name="ground">
          <collision name="collision"><geometry><plane><normal>0 0 1</normal>
          <size>100 100</size></plane></geometry></collision>
          <visual name="visual"><geometry><plane><normal>0 0 1</normal>
          <size>100 100</size></plane></geometry></visual></link>
        </model>'''))
    for spec in to_spawn_specs(scene, roots):
        include = ET.SubElement(world, 'include')
        uri = spec.uri
        if not spec.visible:
            if staging_dir is None:
                raise ValueError('spawn_overrides.visible=false requires a staging directory')
            uri = _stage_hidden_model(spec.path, roots, staging_dir, staged).as_uri()
        ET.SubElement(include, 'uri').text = uri
        ET.SubElement(include, 'name').text = spec.name
        ET.SubElement(include, 'pose').text = ' '.join(map(str, (*spec.xyz, *map(radians, spec.rpy))))
        if spec.mobility is not None:
            ET.SubElement(include, 'static').text = str(spec.mobility == 'static').lower()
    return sdf
