from pathlib import Path
import sys
from xml.etree import ElementTree as ET

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'framework'))

from gz_devkit import driver, ros_bridge
from gz_devkit.sensors import discover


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


def test_existing_consumers(monkeypatch, tmp_path):
    sensors = discover(ET.fromstring(WORLD), [])
    monkeypatch.setattr(ros_bridge, 'start_bridge', lambda path, env: path.read_text())
    config = dict(directory=tmp_path, sensors=sensors[:4], env={})
    original = ros_bridge.setup('lab', 'arm', config)
    config['sensors'] = sensors
    assert ros_bridge.setup('lab', 'arm', config) == original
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
