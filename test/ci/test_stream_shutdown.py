import os
from pathlib import Path
import signal
import subprocess
import time

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def stream(tmp_path):
    gz = tmp_path / "gz"
    gz.write_text(
        '#!/bin/bash\n'
        'case "$1" in\n'
        '  service) echo /world/test/scene/info ;;\n'
        '  sim) trap "exit 0" INT TERM; while :; do sleep 0.05; done ;;\n'
        '  launch) ulimit -c 0; trap "$LAUNCH_EXIT" INT TERM; touch "$READY"; '
        'while :; do sleep 0.05; done ;;\n'
        '  *) exit 99 ;;\n'
        'esac\n'
    )
    gz.chmod(0o755)
    ready = tmp_path / "launch-ready"
    host = tmp_path / "host.yaml"
    host.touch()
    env = dict(
        os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}', ROS_DISTRO="",
        ROS_DOMAIN_ID="42", GZ_PARTITION="test-stream",
        ROS_AUTOMATIC_DISCOVERY_RANGE="LOCALHOST", GZ_BRIDGE_CONFIG="",
        GZ_PHYSICS_ENGINE="", GZ_HOST_CONFIG=str(host), XDG_RUNTIME_DIR=str(tmp_path),
        GZ_UP_LAUNCH_TMPL=str(ROOT / "config/gazebo/websocket.gzlaunch.tmpl"),
        READY=str(ready),
    )
    return env, ready


def assert_shutdown(env, ready_files, stop_signal, expected):
    process = subprocess.Popen(
        ["bash", "script/gz-up.sh", "stream"], cwd=ROOT, env=env,
        start_new_session=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    try:
        deadline = time.monotonic() + 5
        while not all(path.exists() for path in ready_files) and process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.02)
        assert all(path.exists() for path in ready_files), "fake children did not become ready"
        process.send_signal(stop_signal)
        log, _ = process.communicate(timeout=7)
        assert process.returncode == expected, log
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()


@pytest.mark.parametrize(("child_exit", "expected"), [
    ("exit 0", 0),
    ("exit 7", 7),
    ('kill -SEGV "$$"', 139),
])
def test_stream_shutdown_returns_child_status(stream, child_exit, expected):
    env, ready = stream
    assert_shutdown(dict(env, LAUNCH_EXIT=child_exit), [ready], signal.SIGTERM, expected)


@pytest.mark.parametrize("stop_signal", [signal.SIGINT, signal.SIGTERM])
@pytest.mark.parametrize(("bridge_exit", "expected"), [
    ("exit 0", 0),
    ('kill -SEGV "$$"', 139),
])
def test_stream_shutdown_returns_bridge_status(tmp_path, stream, stop_signal, bridge_exit, expected):
    env, launch_ready = stream
    config = tmp_path / "clock.yaml"
    config.touch()
    bridge_ready = tmp_path / "bridge-ready"
    prefix = tmp_path / "ros overlay"
    bridge = prefix / "lib/ros_gz_bridge/parameter_bridge"
    bridge.parent.mkdir(parents=True)
    bridge.write_text(
        '#!/bin/bash\n'
        '[[ $# == 3 && "$1" == --ros-args && "$2" == -p && '
        '"$3" == "config_file:=$GZ_BRIDGE_CONFIG" ]] || exit 99\n'
        'ulimit -c 0\n'
        'trap "$BRIDGE_EXIT" INT TERM\n'
        'touch "$BRIDGE_READY"\n'
        'while :; do sleep 0.05; done\n'
    )
    bridge.chmod(0o755)
    ros2 = tmp_path / "ros2"
    ros2.write_text(
        '#!/bin/bash\n'
        'case "$*" in\n'
        '  "pkg prefix ros_gz_bridge") printf "%s\\n" "$BRIDGE_PREFIX" ;;\n'
        '  "run ros_gz_bridge parameter_bridge "*)\n'
        '    shift 3\n'
        '    exec env BRIDGE_EXIT="exit 143" "$BRIDGE_PREFIX/lib/ros_gz_bridge/parameter_bridge" "$@" ;;\n'
        '  *) exit 99 ;;\n'
        'esac\n'
    )
    ros2.chmod(0o755)
    env.update(
        GZ_BRIDGE_CONFIG=str(config), BRIDGE_PREFIX=str(prefix),
        BRIDGE_EXIT=bridge_exit, BRIDGE_READY=str(bridge_ready), LAUNCH_EXIT="exit 0",
    )
    assert_shutdown(env, [launch_ready, bridge_ready], stop_signal, expected)
