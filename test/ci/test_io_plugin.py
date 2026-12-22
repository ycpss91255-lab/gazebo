from pathlib import Path
import sys
from xml.etree import ElementTree as ET

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'framework'))

from gz_devkit import driver, ros_bridge
from gz_devkit.sensors import Sensor, discover


WORLD = """<world name="lab"><light/><model name="arm">
<link name="tip">
  <sensor type="camera" name="eye"><topic>eye/image</topic>
    <gz_frame_id>optical</gz_frame_id><update_rate>12.5</update_rate></sensor>
  <sensor type="depth_camera" name="range"><camera>
    <camera_info_topic>depth/info</camera_info_topic></camera></sensor>
</link>
<plugin name="gz::sim::systems::JointPositionController">
  <joint_name>pan</joint_name><joint_index>1</joint_index></plugin>
<plugin filename="gz-sim-joint-controller-system">
  <joint_name>wheel</joint_name><joint_name>pair</joint_name></plugin>
<plugin name="gz::sim::systems::ApplyJointForce"><joint_name>lift</joint_name></plugin>
<plugin filename="gz-sim-joint-state-publisher-system"/>
</model><model name="base"><plugin filename="gz-sim-diff-drive-system"/></model></world>"""


def test_discovery_preserves_prefix_and_reports_io():
    sensors = discover(ET.fromstring(WORLD), [])
    assert [s.kind for s in sensors[:4]] == ['rgb', 'depth', 'joint_state', 'cmd_vel']
    assert [(s.name, s.topic, s.message) for s in sensors if s.kind == 'camera_info'] == [
        ('eye', '/eye/camera_info', 'CameraInfo'), ('range', '/depth/info', 'CameraInfo')]
    assert [(s.topic, s.message) for s in sensors if s.kind == 'clock'] == [('/clock', 'Clock')]
    assert [(s.name, s.mode, s.topic, s.message) for s in sensors if s.kind == 'joint_command'] == [
        ('pan', 'position', '/model/arm/joint/pan/1/cmd_pos', 'Double'),
        ('wheel', 'velocity', '/model/arm/joint/wheel/cmd_vel', 'Double'),
        ('pair', 'velocity', '/model/arm/joint/wheel/cmd_vel', 'Double'),
        ('lift', 'effort', '/model/arm/joint/lift/cmd_force', 'Double')]


def test_controller_topics():
    world = ET.fromstring("""<world name="w"><model name="bot">
      <plugin filename="gz-sim-joint-position-controller-system">
        <joint_name>a</joint_name><topic>target</topic></plugin>
      <plugin name="gz::sim::systems::JointController">
        <joint_name>b</joint_name><use_actuator_msg>true</use_actuator_msg>
        <sub_topic>speed</sub_topic></plugin>
      <plugin filename="gz-sim-apply-joint-force-system"><joint_name>c</joint_name></plugin>
    </model></world>""")
    commands = [s for s in discover(world, []) if s.kind == 'joint_command']
    assert [s.message for s in commands] == ['Double'] * 3
    assert [s.topic for s in commands] == [
        '/target', '/model/bot/speed', '/model/bot/joint/c/cmd_force']


@pytest.fixture
def scene(tmp_path, monkeypatch):
    path = tmp_path / 'lab.sdf'
    path.write_text(f'<sdf>{WORLD}</sdf>')
    monkeypatch.setenv('XDG_RUNTIME_DIR', str(tmp_path))
    monkeypatch.setenv('GZ_RUN', '0')
    monkeypatch.setenv('GZ_IO_PLUGIN', 'mounted_layer:attach')
    monkeypatch.setenv('GZ_IO_PLUGIN_PATH', f'{tmp_path}:{tmp_path.parent}')
    monkeypatch.delenv('GZ_IO_DIR', raising=False)
    monkeypatch.setattr(sys, 'path', sys.path.copy())
    monkeypatch.setattr(driver, 'TopicSubscription', lambda *args: None)
    instance = driver.GzDriver(path)
    instance._start = lambda stack: 'lab'
    instance.main = lambda: None
    yield instance
    sys.modules.pop('mounted_layer', None)


@pytest.mark.parametrize('shared', [True, False])
def test_external_layer(scene, shared, tmp_path, monkeypatch):
    identity = dict(GZ_PARTITION='lab', GZ_IP='127.0.0.1', ROS_DOMAIN_ID='08',
                    ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST')
    for key, value in identity.items():
        monkeypatch.setenv(key, value)
    output = tmp_path / 'shared' / 'io'
    if shared:
        monkeypatch.setenv('GZ_IO_DIR', str(output))
    (tmp_path / 'mounted_layer.py').write_text(f"""
import sys
from pathlib import Path

def attach(world, model, config):
    assert sys.path[:2] == {[str(tmp_path), str(tmp_path.parent)]!r}
    assert (world, model) == ('lab', 'arm')
    assert config['api_version'] == 1
    assert config['world_path'] == Path({str(scene.WORLD)!r})
    assert {identity!r}.items() <= config['env'].items()
    io = config['io_dir']
    assert io.is_dir()
    assert io == (Path({str(output)!r}) if {shared} else config['directory'] / 'io')
    s = config['sensors'][0]
    assert (s.name, s.kind, s.topic, s.message, s.frame, s.rate, s.mode) == (
        'eye', 'rgb', '/eye/image', 'Image', 'optical', 12.5, None)
    (io / 'bridge.yaml').write_text(s.topic)
    (io / 'joints.yaml').write_text(next(x.name for x in config['sensors'] if x.mode))
    return lambda: (io / 'done').touch()
""")
    assert scene.run() == 0
    assert not scene.directory.exists()
    if shared:
        assert (output / 'bridge.yaml').read_text() == '/eye/image'
        assert (output / 'joints.yaml').read_text() == 'pan'
        assert (output / 'done').exists()


@pytest.mark.parametrize('body, error', [
    ('def attach(*args): pass', 'GZ_IO_PLUGIN_PATH'),
    ('import missing_layer_dependency', 'missing_layer_dependency'),
    ('def attach(*args): raise RuntimeError("attach failed")', 'attach failed'),
    ('def attach(*args): return False', 'callable'),
])
def test_layer_failure(scene, tmp_path, monkeypatch, capsys, body, error):
    (tmp_path / 'mounted_layer.py').write_text(body)
    monkeypatch.syspath_prepend(str(tmp_path))
    if error == 'GZ_IO_PLUGIN_PATH':
        monkeypatch.setenv('GZ_IO_PLUGIN_PATH', f'{tmp_path}:{tmp_path}/missing')
    assert scene.run() != 0
    assert error in capsys.readouterr().err


def test_existing_consumers(scene, monkeypatch, tmp_path):
    sensors = discover(ET.fromstring(WORLD), [])
    io_dir = tmp_path / 'io'
    monkeypatch.setenv('GZ_IO_PLUGIN', 'gz_devkit.ros_bridge:setup')
    monkeypatch.setenv('GZ_IO_DIR', str(io_dir))
    mappings = []
    scene.main = lambda: mappings.append((io_dir / 'ros-bridge.yaml').read_text())
    monkeypatch.setattr(driver, 'discover', lambda world, roots: sensors[:4])
    assert scene.run() == 0
    monkeypatch.setattr(driver, 'discover', lambda world, roots: sensors)
    assert scene.run() == 0
    assert mappings[0] == mappings[1]
    monkeypatch.setattr(driver, 'TopicReader', lambda *args: sys.stdin)
    instance = driver.GzDriver()
    instance.sensors = sensors
    instance.env = instance._stack = instance._step_ns = None
    monkeypatch.setattr(driver, 'setup_output', lambda cameras: [kind for _, kind, _ in cameras])
    assert instance.setup_output() == ['rgb', 'depth', 'joint_state']


def test_optional_io_mount():
    import tomllib

    overlay = Path('config/io.setup.toml')
    assert overlay.is_file()
    stage = tomllib.loads(overlay.read_text())['stage:headless']
    assert stage['volumes.mount_1'] == './gz-sim/io:/run/gz-io'
    assert stage['environment.env_1'] == 'GZ_IO_DIR=/run/gz-io'
    assert 'volumes.mount_inherit' not in stage


def test_included_controller_topics(tmp_path):
    (tmp_path / 'robot.sdf').write_text("""<sdf><model name="robot">
      <plugin name="gz::sim::systems::JointPositionController">
        <joint_name>pitch</joint_name></plugin>
      <plugin name="gz::sim::systems::JointController">
        <joint_name>fan</joint_name><use_actuator_msg>true</use_actuator_msg>
        <actuator_number>0</actuator_number></plugin>
    </model></sdf>""")
    world = ET.fromstring("""<world name="w"><include>
      <uri>model://robot.sdf</uri><name>drone</name></include></world>""")
    assert [(s.topic, s.message) for s in discover(world, [tmp_path]) if s.mode] == [
        ('/model/drone/joint/pitch/0/cmd_pos', 'Double'), ('/actuators', 'Actuators')]


def test_transform_topics():
    world = ET.fromstring("""<world name="w"><model name="bot">
      <plugin filename="gz-sim-diff-drive-system"><tf_topic>odom/tf</tf_topic></plugin>
      <plugin name="gz::sim::systems::PosePublisher"/>
      <plugin filename="gz-sim-pose-publisher-system">
        <use_pose_vector_msg>true</use_pose_vector_msg><static_publisher>1</static_publisher>
      </plugin></model></world>""")
    assert [(s.name, s.topic, s.message) for s in discover(world, []) if s.kind == 'tf'] == [
        ('bot', '/odom/tf', 'Pose_V'), ('bot', '/model/bot/pose', 'Pose'),
        ('bot', '/model/bot/pose', 'Pose_V'), ('bot', '/model/bot/pose_static', 'Pose_V')]
    assert [s.topic for s in discover(ET.fromstring(WORLD), []) if s.kind == 'tf'] == [
        '/model/base/tf']


@pytest.mark.parametrize('static', [False, True])
@pytest.mark.parametrize('custom, dynamic, fixed', [
    (None, '/model/bot/pose', '/model/bot/pose_static'),
    ('links', '/links', '/links_static'),
    ('/robot/links', '/robot/links', '/robot/links_static'),
    ('links/', '/links', '/links/_static'),
])
def test_pose_publisher_topics(custom, dynamic, fixed, static):
    topic = '' if custom is None else f'<topic>{custom}</topic>'
    world = ET.fromstring(f"""<world name="w"><model name="bot">
      <plugin name="gz::sim::systems::PosePublisher">
        {topic}<static_publisher>{int(static)}</static_publisher>
      </plugin></model></world>""")
    expected = [dynamic, fixed] if static else [dynamic]
    assert [s.topic for s in discover(world, []) if s.kind == 'tf'] == expected


@pytest.mark.parametrize('topic', [
    '', '/', 'bad//links', 'bad links', '~links', 'bad@links', 'bad:=links',
    pytest.param('é' * 32768, id='over-byte-limit'),
])
def test_pose_publisher_rejects_invalid_topic(topic):
    world = ET.fromstring(f"""<world name="w"><model name="bot">
      <plugin name="gz::sim::systems::PosePublisher">
        <topic>{topic}</topic>
      </plugin></model></world>""")
    with pytest.raises(ValueError, match='PosePublisher.*bot') as error:
        discover(world, [])
    assert f'<topic>{topic}</topic>' in str(error.value)


@pytest.mark.parametrize('fail', [False, True])
def test_baked_layer_publication(scene, tmp_path, monkeypatch, fail):
    import json
    import os

    layer = tmp_path / 'opt' / 'layer'
    layer.mkdir(parents=True)
    monkeypatch.setenv('GZ_IO_PLUGIN_PATH', str(layer))
    output = tmp_path / 'shared'
    output.mkdir()
    monkeypatch.setenv('GZ_IO_DIR', str(output))
    (output / 'ready').write_text('stale')
    (output / 'bridge').write_text('old')
    (output / 'unrelated').touch()
    published = []
    replace = os.replace

    def observe(src, dst, **kwargs):
        assert Path(src).parent == Path(dst).parent == output
        assert not (output / 'ready').exists()
        if Path(dst).name == 'bridge':
            assert Path(dst).read_text() == 'old'
            assert Path(src).read_text() == 'complete'
        else:
            assert not Path(dst).exists()
        published.append(Path(dst).name)
        replace(src, dst, **kwargs)

    monkeypatch.setattr(os, 'replace', observe)
    (layer / 'mounted_layer.py').write_text(f"""
calls = []

def attach(world, model, config):
    calls.append((world, model))
    io = config['io_dir']
    assert not (io / 'ready').exists()
    assert any(s.kind == 'tf' for s in config['sensors'])
    write = config['write_io_file']
    write('bridge', 'complete')
    if {fail}:
        raise RuntimeError('interrupted')
    write('map', 'joints')
    config['mark_ready']()
    def cleanup():
        assert not (io / 'ready').exists()
    return cleanup
""")

    def consume():
        assert json.loads((output / 'ready').read_text()) == {
            'api_version': 1, 'run_id': scene.directory.name}
        assert (output / 'map').read_text() == 'joints'

    scene.main = consume
    assert scene.run() == int(fail)
    assert sys.modules['mounted_layer'].calls == [('lab', 'arm')]
    assert published == (['bridge'] if fail else ['bridge', 'map', 'ready'])
    assert list(output.iterdir()) == [output / 'unrelated']


def test_retired_bridge_config_fails_loudly(scene, monkeypatch, capsys):
    monkeypatch.setenv('GZ_BRIDGE_CONFIG', '/config/bridge.yaml')
    assert scene.run() != 0
    error = capsys.readouterr().err
    assert 'GZ_BRIDGE_CONFIG' in error and 'GZ_IO_PLUGIN' in error


def test_v1_contract(scene, monkeypatch):
    from dataclasses import fields
    import json

    captured = {}
    captured_marker = {}
    extra = Sensor('extra', 'thermal', '/extra', 'Image')
    monkeypatch.setattr(driver, 'discover', lambda world, roots: [*discover(world, roots), extra])

    def attach(world, model, config):
        captured.update(config)
        config['mark_ready']()
        marker = config['io_dir'] / 'ready'
        captured_marker.update(json.loads(marker.read_text()))

    monkeypatch.setattr(driver, 'load_io_plugin', lambda spec: attach)
    assert scene.run() == 0
    assert extra in captured['sensors']
    hint = ('For incompatible changes, bump api_version and update doc/io-plugin.md. '
            'Document optional config additions and refresh the v1 snapshot.')
    assert captured['api_version'] == 1, hint
    assert set(captured) == {
        'api_version', 'world_path', 'directory', 'io_dir', 'env', 'sensors',
        'write_io_file', 'mark_ready'}, hint
    assert tuple(f.name for f in fields(Sensor)) == (
        'name', 'kind', 'topic', 'message', 'frame', 'rate', 'mode'), hint
    assert captured_marker == {'api_version': 1, 'run_id': scene.directory.name}, hint


def test_documented_sensor_kinds():
    import ast
    import inspect
    import re

    from gz_devkit import sensors

    emitted = {kind for kind, _, _ in sensors._TYPES.values()}
    for call in ast.walk(ast.parse(inspect.getsource(sensors))):
        if isinstance(call, ast.Call) and getattr(call.func, 'id', None) == 'Sensor':
            kind = call.args[1]
            if isinstance(kind, ast.Constant):
                emitted.add(kind.value)
            else:
                assert isinstance(kind, ast.Name) and kind.id == 'kind'
    doc = Path('doc/io-plugin.md').read_text()
    assert '## Versioning' in doc
    table = doc.split('| kind | message | Direction |')[1].split('\n\n')[0]
    documented = {kind for row in table.splitlines() if row.startswith('|')
                  for kind in re.findall(r'`([^`]+)`', row.split('|')[1])}
    assert documented == emitted


def test_bridge_skips_unknown_kind(tmp_path, capsys):
    published = []
    sensors = discover(ET.fromstring(WORLD), [])
    config = dict(api_version=1, directory=tmp_path, sensors=sensors, env={},
                  write_io_file=lambda name, text: published.append(text),
                  mark_ready=lambda: None)
    ros_bridge.setup('lab', 'arm', config)
    original = published.pop()
    assert capsys.readouterr().err == ''
    sensors.insert(0, Sensor('extra', 'thermal', '/extra', 'Image'))
    ros_bridge.setup('lab', 'arm', config)
    result = published.pop()
    warnings = capsys.readouterr().err.splitlines()
    assert len(warnings) == 1
    assert 'warning' in warnings[0].lower() and 'thermal' in warnings[0]
    assert result == original
