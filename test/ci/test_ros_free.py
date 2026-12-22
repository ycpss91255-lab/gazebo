import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "framework"))


def test_native_harmonic_image():
    dockerfile = (ROOT / 'Dockerfile').read_text()
    assert 'ARG BASE_IMAGE="ubuntu:24.04"' in dockerfile
    assert 'gz-harmonic=' in dockerfile
    assert 'libgz-sim8=' in dockerfile
    for script in ('run_scene', 'gz-up', 'ci/gui_runtime', 'ci/stream_smoke'):
        assert '/opt/ros' not in (ROOT / f'script/{script}.sh').read_text()


def test_bridge_exports_without_ros(tmp_path):
    from gz_devkit.ros_bridge import setup
    from types import SimpleNamespace
    import yaml

    sensor = SimpleNamespace(kind='cmd_vel', topic='/cmd_vel', message='Twist')
    setup('world', 'robot', dict(directory=tmp_path, sensors=[sensor], env={}))
    data = yaml.safe_load((tmp_path / 'ros-bridge.yaml').read_text())
    assert data[0]['direction'] == 'ROS_TO_GZ'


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
