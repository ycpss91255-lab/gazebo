import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "framework"))


def test_native_harmonic_image():
    dockerfile = (ROOT / 'Dockerfile').read_text()
    assert 'ARG BASE_IMAGE="ubuntu:24.04@sha256:' in dockerfile
    assert 'gz-harmonic=' in dockerfile
    assert 'libgz-sim8=' in dockerfile
    for script in ('run_scene', 'gz-up', 'ci/gui_runtime', 'ci/stream_smoke'):
        assert '/opt/ros' not in (ROOT / f'script/{script}.sh').read_text()


def test_bridge_exports_without_ros(tmp_path):
    from gz_devkit.ros_bridge import setup
    from types import SimpleNamespace
    import yaml

    sensor = SimpleNamespace(kind='cmd_vel', topic='/cmd_vel', message='Twist')
    io_dir = tmp_path / 'io'
    io_dir.mkdir()
    setup('world', 'robot', dict(
        sensors=[sensor], io_dir=io_dir,
        write_io_file=lambda name, data: (io_dir / name).write_text(data),
        mark_ready=lambda: (io_dir / 'ready').touch()))
    assert (io_dir / 'ready').exists()
    data = yaml.safe_load((io_dir / 'ros-bridge.yaml').read_text())
    assert data[0]['direction'] == 'ROS_TO_GZ'


def test_sidecar_waits_for_published_config():
    script = (ROOT / 'script/ci/ros_drive.sh').read_text()
    assert '/io/gz-scene-*/ros-bridge.yaml' not in script
    assert script.index('/io/ready') < script.index('config_file:=/io/ros-bridge.yaml')


def test_jazzy_sidecar_disables_shared_memory():
    from xml.etree import ElementTree

    context = ROOT / 'script/ci/ros'
    image = (context / 'Dockerfile').read_text()
    assert 'ros-jazzy-ros-gz-bridge' in image
    assert 'FASTRTPS_DEFAULT_PROFILES_FILE=/fastdds.xml' in image
    profile = ElementTree.parse(context / 'fastdds.xml')
    assert profile.findtext('.//{*}useBuiltinTransports') == 'false'
    assert profile.findtext('.//{*}transport_descriptor/{*}type') == 'UDPv4'
    assert profile.findtext('.//{*}userTransports/{*}transport_id') == profile.findtext(
        './/{*}transport_descriptor/{*}transport_id')


def test_ros_isolation_publishers_share_host_ipc():
    script = (ROOT / 'script/ci/ros_isolation.sh').read_text()
    publisher = script.split('docker run ', 1)[1].split('ros2 topic pub', 1)[0]
    assert '--ipc host' in publisher


def test_sidecar_instructions():
    guides = [ROOT / 'README.md', *(ROOT / 'doc').glob('README.*.md'),
              *(ROOT / 'example/ros2').glob('README*.md')]
    for guide in guides:
        text = guide.read_text()
        assert 'GZ_BRIDGE_CONFIG' not in text, guide
        assert 'docker run --rm --network host --ipc host' in text, guide


def test_bridge_publishes_io_file_before_ready(tmp_path):
    from gz_devkit.ros_bridge import setup

    events = []
    setup('world', 'robot', dict(
        directory=tmp_path, sensors=[], io_dir=tmp_path / 'io',
        write_io_file=lambda name, data: events.append((name, data)),
        mark_ready=lambda: events.append('ready')))
    assert events == [('ros-bridge.yaml', '[]\n'), 'ready']
