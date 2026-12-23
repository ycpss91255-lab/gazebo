import base64
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
from urllib.parse import unquote, urlparse
from xml.etree import ElementTree as ET

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'framework'))


@pytest.mark.parametrize('nested', [False, True], ids=['repo-root', 'workspace-src'])
def test_scene_recipe_workspace_layout(tmp_path, nested):
    if not shutil.which('just'):
        pytest.skip('just is exercised by the live CI recipe test')
    repo = tmp_path / 'src/gazebo' if nested else tmp_path
    (repo / 'script/local/run').mkdir(parents=True)
    shutil.copy(ROOT / 'script/local/run/justfile.run', repo / 'script/local/run')
    if (ROOT / 'script/exec_scene.sh').exists():
        shutil.copy(ROOT / 'script/exec_scene.sh', repo / 'script')
        shutil.copy(ROOT / 'script/network_identity.sh', repo / 'script')
    wrapper = repo / 'script/exec.sh'
    wrapper.write_text(
        '#!/bin/bash\nshift 2\n'
        'while [[ "$1" == -- || "$1" == -T || "$1" == -i ]]; do shift; done\n'
        'cd "$TEST_WORKSPACE"\nexec "$@"\n')
    wrapper.chmod(0o755)
    (repo / 'script/run_scene.sh').write_text('printf "%s\\n" "$PWD" "$@"\n')
    result = subprocess.run(
        ['just', '-f', 'script/local/run/justfile.run', 'scene', 'some world.sdf'],
        cwd=repo, env=dict(os.environ, TEST_WORKSPACE=str(tmp_path), GZ_SCENE_STAGE='stream'),
        capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [str(repo), '--stage', 'stream', 'some world.sdf']


def test_portable_visibility_golden(tmp_path):
    from gz_devkit.scene import build_world

    model = tmp_path / 'crate.sdf'
    model.write_text('<sdf version="1.9"><model name="crate"><link name="body">'
                     '<visual name="skin"/><collision name="solid"/>'
                     '</link></model></sdf>')
    scene = {'objects': [
        {'model': 'crate.sdf', 'name': 'hidden', 'spawn_overrides': {'visible': False}},
        {'model': 'crate.sdf', 'name': 'shown', 'spawn_overrides': {'visible': True}},
    ]}
    world = build_world(scene, [tmp_path], staging_dir=tmp_path)
    uri = world.findtext("world/include[name='hidden']/uri")
    hidden = ET.parse(unquote(urlparse(uri).path)).getroot().find('model')
    assert hidden.find('link/visual') is None
    assert hidden.find('link/collision').attrib == {'name': 'solid'}
    assert world.findtext("world/include[name='shown']/uri") == 'model://crate.sdf'
    assert '<visual' in model.read_text()


@pytest.mark.parametrize('override', [{'mass': 1}, {'visible': 'false'}, []])
def test_reject_invalid_spawn_overrides(tmp_path, override):
    from gz_devkit.scene import build_world

    (tmp_path / 'crate.sdf').touch()
    with pytest.raises(ValueError, match='spawn_overrides'):
        build_world({'objects': [{'model': 'crate.sdf', 'spawn_overrides': override}]}, [tmp_path])


def frame(kind, message):
    from gz_devkit.output import setup_output
    from gz_devkit.transport import decode

    frames = []
    output = setup_output(cameras=[('sensor', kind, lambda: decode(kind, message))])
    output.register(frames.append)
    output.step(2.0, physics_step=2000)
    assert [(item.name, item.kind, item.stamp) for item in frames] == [('sensor', kind, 2.0)]
    return frames[0].data


def test_depth_frame_contract():
    # Native Image has byte strides. The fourth float of each row is padding.
    data = np.array([[1, np.inf, 3, 99], [4, 5, 6, 99]], dtype='<f4')
    depth = frame('depth', dict(width=3, height=2, step=16, pixelFormatType='R_FLOAT32',
                                data=base64.b64encode(data.tobytes()).decode()))
    assert depth.shape == (2, 3) and depth.dtype == np.float32 and depth.flags.c_contiguous
    np.testing.assert_array_equal(depth, [[1, np.inf, 3], [4, 5, 6]])


def test_imu_frame_contract():
    imu = frame('imu', {'linearAcceleration': {'x': 1, 'z': 3},
                        'angularVelocity': {'y': -2},
                        'orientation': {'x': 0.6, 'w': 0.8}})
    assert imu == {'lin_acc': [1., 0., 3.], 'ang_vel': [0., -2., 0.],
                   'orientation': [0.8, 0.6, 0., 0.]}
    assert all(type(value) is float for vector in imu.values() for value in vector)


@pytest.fixture
def scan_message():
    return {'count': 2, 'angleMin': 0, 'angleStep': np.pi / 2, 'rangeMin': 0.1,
            'rangeMax': 9., 'ranges': [2., 'Infinity', '-Infinity', 3.],
            'verticalAngleMin': 0, 'verticalAngleStep': np.pi / 6}


def test_lidar_2d_frame_contract(scan_message):
    scan = frame('lidar_2d', scan_message)
    for vector in scan.values():
        assert vector.shape == (2,) and vector.dtype == np.float32
    np.testing.assert_allclose(scan['angles'], [0, np.pi / 2])
    np.testing.assert_allclose(scan['ranges'], [0.1, 3.])
    scan_message['ranges'][3] = 'Infinity'
    np.testing.assert_allclose(frame('lidar_2d', scan_message)['ranges'], [0.1, 9.])


def test_lidar_3d_frame_contract(scan_message):
    points = frame('lidar_3d', scan_message)
    assert points.shape == (2, 3) and points.dtype == np.float32 and points.flags.c_contiguous
    np.testing.assert_allclose(points, [[2, 0, 0], [0, 3 * np.sqrt(3) / 2, 1.5]], atol=1e-6)


def test_unit_floor_counts_distinct_functions(tmp_path):
    pytest_stub = tmp_path / 'python3'
    pytest_stub.write_text('#!/bin/bash\nif [[ "$*" == *--collect-only* ]]; then\n'
                           'floor=$(<test/ci/pytest-baseline.txt)\n'
                           'for ((i=1; i<=floor; i++)); do echo "test_many.py::test_one[$i]"; done\nfi\n')
    pytest_stub.chmod(0o755)
    result = subprocess.run(['bash', 'script/ci/unit.sh'], cwd=ROOT,
                            env=dict(os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}'),
                            capture_output=True, text=True)
    assert result.returncode == 1, result.stderr
    assert '1 distinct' in result.stderr


@pytest.mark.parametrize(('status', 'output', 'accepted'), [
    (1, 'Simulation clock did not advance', True),
    (0, 'Simulation clock did not advance', False),
    (1, 'Docker unavailable', False),
    (124, 'Simulation clock did not advance', False),
])
def test_frozen_gate_requires_the_motion_assertion(tmp_path, status, output, accepted):
    gate = tmp_path / 'script/ci/headless_smoke.sh'
    gate.parent.mkdir(parents=True)
    gate.write_text(f'[[ "$GZ_RUN" == 0 && "$GZ_HEADLESS_CLOCK_ONLY" == 1 ]] || exit 99\n'
                    f'echo "{output}"\nexit {status}\n')
    result = subprocess.run(['bash', str(ROOT / 'script/ci/expect_frozen_failure.sh'),
                             'script/ci/headless_smoke.sh'], cwd=tmp_path, capture_output=True)
    assert (result.returncode == 0) == accepted


def test_sidecar_gate_supplies_joint_state_type():
    # A fresh ROS CLI node can start before its DDS graph discovers the bridge.
    script = (ROOT / 'script/ci/ros_drive.sh').read_text()
    assert 'ros2 topic echo /joint_states sensor_msgs/msg/JointState --once' in script
    assert 'GZ_IO_PLUGIN=gz_ros_io:plugin' in script
    assert 'GZ_IO_SESSION=' in script and '--ipc=none' in script
    assert 'camera_topic:=/camera/image' in script
    assert 'ros2 run example_app_cpp cmd_vel_publisher' in script



def test_engine_rejection_reaps_server_that_ignores_term(tmp_path):
    gz = tmp_path / 'gz'
    gz.write_text(
        '#!/bin/bash\ntrap "" TERM\n'
        'echo "[Err] [Physics.cc:862] Failed to find plugin [missing]" >&2\n'
        'while true; do sleep 0.1; done\n'
    )
    gz.chmod(0o755)
    env = dict(os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}',
               GZ_PHYSICS_ENGINE='missing', ROS_DISTRO='', ROS_DOMAIN_ID='42',
               GZ_PARTITION='test-engine', ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST')
    process = subprocess.Popen(['bash', 'script/gz-up.sh', 'headless'], cwd=ROOT,
                               env=env, start_new_session=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        log, _ = process.communicate(timeout=7)
        assert process.returncode == 1, log
        assert "Requested physics engine 'missing' could not be loaded" in log
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
