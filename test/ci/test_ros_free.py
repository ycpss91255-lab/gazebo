import ast
import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_native_harmonic_image():
    dockerfile = (ROOT / 'Dockerfile').read_text()
    assert 'ARG BASE_IMAGE="ubuntu:24.04@sha256:' in dockerfile
    assert 'gz-harmonic=' in dockerfile
    assert 'libgz-sim8=' in dockerfile
    for script in ('run_scene', 'gz-up', 'ci/gui_runtime', 'ci/stream_smoke'):
        assert '/opt/ros' not in (ROOT / f'script/{script}.sh').read_text()


def test_no_bundled_bridge():
    assert not (ROOT / 'framework/gz_devkit/ros_bridge.py').exists()
    for path in (ROOT / 'framework').rglob('*.py'):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [getattr(node, 'module', '') or '', *(item.name for item in node.names)]
                assert all('ros_bridge' not in name.split('.') for name in names), path


def test_sim_has_no_ros_dependencies():
    dockerfile = (ROOT / 'Dockerfile').read_text()
    for token in ('/opt/ros', 'ros-jazzy-', 'ros:jazzy', 'ros_gz_bridge'):
        assert all(token not in line for line in dockerfile.splitlines() if not line.startswith('#'))
    assert 'ros-jazzy-ros-gz-bridge' not in (ROOT / 'script/ci/ros/Dockerfile').read_text()


@pytest.mark.parametrize('command', [
    ['gz-up.sh', 'headless'], ['gz-up.sh', 'stream'], ['gz-up.sh', 'gui'],
    ['run_scene.sh', 'example/camera_bot.yaml'], ['exec_scene.sh', 'example/camera_bot.yaml'],
    ['ci/ros_drive.sh'], ['ci/ros_example.sh'],
])
def test_retired_selection(command):
    env = dict(os.environ, GZ_IO_PLUGIN='gz_devkit.ros_bridge:setup',
               DOCKER_HOST='unix:///nonexistent', ROS_DOMAIN_ID='invalid')
    result = subprocess.run(['bash', ROOT / 'script' / command[0], *command[1:]],
                            capture_output=True, text=True, env=env, timeout=5)
    assert result.returncode != 0
    lines = result.stderr.splitlines()
    assert len(lines) == 1 and 'gazebo_ros_io' in lines[0]


@pytest.mark.parametrize('key', ['GZ_BRIDGE_IMAGE', 'GZ_ROS_EXAMPLE_IMAGE', 'GZ_BRIDGE_CONFIG'])
def test_retired_override(key):
    result = subprocess.run(['bash', ROOT / 'script/ci/ros_example.sh'],
                            capture_output=True, text=True, timeout=5,
                            env={key: 'old', 'DOCKER_HOST': 'unix:///nonexistent'})
    assert result.returncode != 0
    lines = result.stderr.splitlines()
    assert len(lines) == 1 and 'gazebo_ros_io' in lines[0]


def test_ros_io_pins():
    images = json.loads((ROOT / 'config/upstream-versions.json').read_text())['images']
    version = 'v0.1.0-rc2'
    repo = 'ycpss91255-lab/gazebo_ros_io'
    assignments = (ROOT / 'script/ci/ros_io.sh').read_text().splitlines()
    for role, suffix in (('LAYER', ''), ('SIDECAR', '-sidecar')):
        name = f'ghcr.io/{repo}{suffix}:{version}'
        assert name in images
        assert f'ROS_{role}_IMAGE={name}@{images[name]}' in assignments

    link = f'[gazebo_ros_io {version}](https://github.com/{repo}/releases/tag/{version})'
    guides = [ROOT / 'README.md', *(ROOT / 'doc').glob('README.*.md'),
              *(ROOT / 'example/ros2').glob('README*.md')]
    guides.extend(ROOT / 'doc' / path for path in (
        'ARCHITECTURE.md', 'PARITY.md', 'adr/0003-python-output.md', 'io-plugin.md', 'test/TEST.md'))
    for guide in guides:
        text = guide.read_text()
        for token in (link, '/camera/image', 'source script/ci/ros_io.sh', 'docker pull "$ROS_LAYER_IMAGE"',
                      'docker pull "$ROS_SIDECAR_IMAGE"', 'bash script/ci/ros_example.sh'):
            assert token in text, guide


def test_ros_isolation_uses_release():
    for name in ('ros_isolation', 'cross_host_isolation'):
        script = (ROOT / f'script/ci/{name}.sh').read_text()
        assert '--ipc=none' in script and 'ROS_SIDECAR_IMAGE' in script


def test_cross_host_keeps_relay_on_native_probe():
    script = (ROOT / 'script/ci/cross_host_isolation.sh').read_text()
    assert '-e GZ_IP=127.0.0.1 -e GZ_RELAY=' in script
    assert 'GZ_IP=os.environ["PROBE_IP"]' in script
    assert 'GZ_RELAY=os.environ["PROBE_RELAY"]' in script
