import os
from pathlib import Path
import signal
import subprocess
import time

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(("child_exit", "expected"), [
    ("exit 0", 0),
    ("exit 7", 7),
    ('kill -SEGV "$$"', 139),
])
def test_stream_shutdown_returns_child_status(tmp_path, child_exit, expected):
    gz = tmp_path / "gz"
    gz.write_text(
        '#!/bin/bash\n'
        'case "$1" in\n'
        '  service) echo /world/test/scene/info ;;\n'
        '  sim) trap "exit 0" TERM; while :; do sleep 0.05; done ;;\n'
        f"  launch) ulimit -c 0; trap '{child_exit}' TERM; touch \"$READY\"; "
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
    process = subprocess.Popen(
        ["bash", "script/gz-up.sh", "stream"], cwd=ROOT, env=env,
        start_new_session=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    try:
        deadline = time.monotonic() + 5
        while not ready.exists() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.02)
        assert ready.exists(), "fake gz launch did not install its signal handler"
        process.terminate()
        log, _ = process.communicate(timeout=7)
        assert process.returncode == expected, log
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
