import json
import os
import subprocess

import pytest


@pytest.mark.parametrize('command', [
    ('script/ci/stream_smoke.sh',),
    ('script/ci/record_pendulum.sh', '/unused-capture'),
])
def test_simulation_runs_are_isolated_on_the_host_network(tmp_path, command):
    docker = tmp_path / 'docker'
    # Stop after the first container launch and capture its arguments.
    docker.write_text(
        '#!/usr/bin/env python3\n'
        'import json, os, sys\n'
        'if sys.argv[1] == "run":\n'
        '    with open(os.environ["LAUNCH_ARGS"], "w") as output:\n'
        '        json.dump(sys.argv[2:], output)\n'
        '    sys.exit(97)\n'
    )
    docker.chmod(0o755)
    npm = tmp_path / 'npm'
    npm.write_text('#!/bin/sh\nexit 0\n')
    npm.chmod(0o755)
    output = tmp_path / 'launch.json'
    env = dict(
        os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}',
        LAUNCH_ARGS=str(output), GZ_SMOKE_IMAGE='stub-sim',
        GZ_DEMO_IMAGE='stub-sim', VIEWER_IMAGE='stub-viewer',
    )
    run = subprocess.run(['bash', *command], env=env, capture_output=True, text=True)
    assert run.returncode == 97, run.stdout + run.stderr
    args = json.loads(output.read_text())
    assert 'owner=gazebo-ci' in args
    assert '--init' in args
    name = args[args.index('--name') + 1]
    assert f'GZ_PARTITION={name}' in args
    assert any(
        arg.startswith('ROS_DOMAIN_ID=') and 0 <= int(arg.split('=')[1]) < 102
        for arg in args
    )


def test_recorder_can_capture_the_stack_started_by_the_operator(tmp_path):
    docker = tmp_path / 'docker'
    docker.write_text(
        '#!/usr/bin/env python3\n'
        'import json, os, sys\n'
        'with open(os.environ["LAUNCH_ARGS"], "a") as output:\n'
        '    output.write(json.dumps(sys.argv[1:]) + "\\n")\n'
    )
    docker.chmod(0o755)
    output = tmp_path / 'launch.json'
    env = dict(
        os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}', LAUNCH_ARGS=str(output),
        GZ_DEMO_WS_PORT='18002', GZ_DEMO_SERVE_PORT='18173',
    )
    run = subprocess.run(
        ['bash', 'script/ci/record_pendulum.sh', str(tmp_path)],
        env=env, capture_output=True, text=True,
    )
    assert run.returncode == 0, run.stdout + run.stderr
    calls = [json.loads(line) for line in output.read_text().splitlines()]
    assert len(calls) == 1
    assert calls[0][0] == 'run'
    assert calls[0][-2:] == ['18173', '18002']


def test_gui_runtime_runs_in_its_own_gz_partition(tmp_path):
    docker = tmp_path / 'docker'
    docker.write_text(
        '#!/usr/bin/env python3\n'
        'import json, os, sys\n'
        'if sys.argv[1] == "run":\n'
        '    with open(os.environ["LAUNCH_ARGS"], "w") as output:\n'
        '        json.dump(sys.argv[2:], output)\n'
        '    sys.exit(97)\n'
    )
    docker.chmod(0o755)
    output = tmp_path / 'launch.json'
    env = dict(
        os.environ, PATH=f'{tmp_path}:{os.environ["PATH"]}', LAUNCH_ARGS=str(output),
        GUI_TEST_ARTIFACTS=str(tmp_path / 'artifacts'),
    )
    run = subprocess.run(['bash', 'script/ci/gui_runtime.sh'], env=env,
                         capture_output=True, text=True)
    assert run.returncode == 97, run.stdout + run.stderr
    args = json.loads(output.read_text())
    name = args[args.index('--name') + 1]
    assert f'GZ_PARTITION={name}' in args
