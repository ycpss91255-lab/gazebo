import os
from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[2]
ALL = 'unit,bats,headless-smoke,stream-smoke,stream-visual-e2e,gui-runtime,ros-example,docs'


@pytest.mark.parametrize(('event', 'paths', 'expected'), [
    ('pull_request', b'README.md\0doc/README.ja.md\0', 'docs'),
    ('pull_request', b'framework/gz_devkit/driver.py\0', ALL),
    ('pull_request', b'test/ci/test_driver.py\0', 'unit,docs'),
    ('pull_request', b'test/bats/smoke/shared/gazebo_env.bats\0', 'bats,docs'),
    ('pull_request', b'script/ci/headless_smoke.sh\0', 'headless-smoke,docs'),
    ('pull_request', b'script/ci/stream_probe/probe.mjs\0', 'stream-smoke,stream-visual-e2e,docs'),
    ('pull_request', b'script/ci/stream_visual_e2e.sh\0', 'stream-visual-e2e,docs'),
    ('pull_request', b'test/gui/test_gui_runtime.py\0', 'gui-runtime,docs'),
    ('pull_request', b'example/ros2/src/example_app_py/setup.py\0', 'headless-smoke,ros-example,docs'),
    ('pull_request', b'framework/gz_devkit/driver.py \0', ALL),
    ('merge_group', b'README.md\0', ALL),
    ('push', b'README.md\0', ALL),
])
def test_scope_selection(event, paths, expected):
    result = subprocess.run(
        ['python3', 'script/ci/changed_groups.py', '--stdin'], cwd=ROOT,
        input=paths, capture_output=True, env=dict(os.environ, EVENT_NAME=event),
    )
    assert result.returncode == 0, result.stderr.decode()
    outputs = dict(line.split('=', 1) for line in result.stdout.decode().splitlines())
    assert outputs['groups'] == expected
    for group in ALL.split(','):
        assert outputs[group.replace('-', '_')] == str(group in expected.split(',')).lower()


@pytest.mark.parametrize('args', [[], ['--unknown'], ['--changed', '--all']])
def test_invalid_test_arguments(args, tmp_path):
    result = subprocess.run(
        ['bash', str(ROOT / 'script/test'), *args], cwd=tmp_path,
        capture_output=True, text=True,
    )
    assert result.returncode == 2, result.stderr
    assert result.stderr.strip() == 'usage: script/test --changed | --all'


@pytest.mark.parametrize(('flag', 'expected'), [
    ('--all', ALL),
    ('--changed', 'docs'),
])
def test_test_entrypoint_runs_selected_hosted_checks(flag, expected, tmp_path):
    (tmp_path / 'script/ci').mkdir(parents=True)
    for path in ('script/test', 'script/ci/changed_groups.py', 'script/ci/scope_groups.py'):
        source = ROOT / path
        assert source.is_file(), path
        (tmp_path / path).write_bytes(source.read_bytes())
    (tmp_path / 'script/ci/unit.sh').write_text('echo unit-ran\n')
    (tmp_path / 'script/ci/docs.sh').write_text('echo docs-ran\n')
    (tmp_path / 'README.md').write_text('Original\n')
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    subprocess.run(['git', 'add', '.'], cwd=tmp_path, check=True)
    subprocess.run(
        ['git', '-c', 'user.name=Test', '-c', 'user.email=test',
         'commit', '-qm', 'Initial'], cwd=tmp_path, check=True,
    )
    (tmp_path / 'README.md').write_text('Updated\n')
    result = subprocess.run(
        ['bash', 'script/test', flag], cwd=tmp_path, capture_output=True, text=True,
        env=dict(os.environ, GZ_TEST_BASE='HEAD'),
    )
    assert result.returncode == 0, result.stderr
    assert f'Selected CI groups: {expected}' in result.stdout
    assert 'docs-ran' in result.stdout
    assert ('unit-ran' in result.stdout) == (flag == '--all')
