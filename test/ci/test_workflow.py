import os
from pathlib import Path
import subprocess

import pytest
import yaml


@pytest.fixture(scope='module')
def workflow():
    # BaseLoader preserves GitHub Actions' "on" key as a string.
    return yaml.load(Path('.github/workflows/main.yaml').read_text(), Loader=yaml.BaseLoader)


def test_merge_queue_runs_the_same_required_checks(workflow):
    triggers = workflow['on']
    jobs = workflow['jobs']
    assert triggers['merge_group'] == {'types': ['checks_requested']}
    assert 'schedule' not in triggers
    for trigger in ('pull_request', 'push', 'merge_group'):
        config = triggers[trigger] or {}
        assert 'paths' not in config
        assert 'paths-ignore' not in config
    assert jobs['call-docker-build']['with']['merge_group_same_repo'] == 'true'
    assert jobs['unit']['runs-on'] == 'ubuntu-latest'
    assert jobs['ci-rollup']['if'] == 'always()'
    assert 'if' not in jobs['privacy-check']
    assert set(jobs['ci-rollup']['needs']) == {
        'changes', 'docs', 'call-docker-build', 'commit-attribution', 'privacy-check', 'stream-smoke', 'unit', 'headless-smoke', 'stream-visual-e2e', 'ros-example', 'gui-runtime',
    }


def test_pr_recording_is_local_and_release_depends_on_rollup(workflow):
    jobs = workflow['jobs']
    assert 'demo-video' not in jobs
    assert jobs['call-release']['needs'] == 'ci-rollup'


@pytest.mark.parametrize('event', ['pull_request', 'merge_group', 'push', 'workflow_dispatch'])
@pytest.mark.parametrize('job', ['ATTRIBUTION', 'PRIVACY', 'DOCKER_BUILD', 'STREAM', 'UNIT', 'HEADLESS', 'VISUAL', 'ROS_EXAMPLE', 'GUI_RUNTIME'])
@pytest.mark.parametrize('result', ['success', 'failure', 'skipped', 'cancelled'])
def test_rollup_requires_selected_jobs_to_succeed(workflow, event, job, result):
    command = workflow['jobs']['ci-rollup']['steps'][-1]['run']
    env = dict(os.environ, CHANGES='success', ATTRIBUTION='success', DOCS='success', PRIVACY='success', EVENT_NAME=event)
    for name in ('DOCKER_BUILD', 'STREAM', 'UNIT', 'HEADLESS', 'VISUAL', 'ROS_EXAMPLE', 'GUI_RUNTIME'):
        env[name] = 'success'
        env[f'{name}_SELECTED'] = 'true'
    env[job] = result
    run = subprocess.run(['bash', '-e', '-c', command], env=env, capture_output=True, text=True)
    assert (run.returncode == 0) == (result == 'success'), run.stdout + run.stderr


@pytest.mark.parametrize('result', ['success', 'failure', 'skipped', 'cancelled'])
def test_rollup_requires_unselected_jobs_to_skip(workflow, result):
    command = workflow['jobs']['ci-rollup']['steps'][-1]['run']
    env = dict(os.environ, CHANGES='success', ATTRIBUTION='success', DOCS='success', PRIVACY='success')
    for job in ('DOCKER_BUILD', 'STREAM', 'UNIT', 'HEADLESS', 'VISUAL', 'ROS_EXAMPLE', 'GUI_RUNTIME'):
        env[job] = 'skipped'
        env[f'{job}_SELECTED'] = 'false'
    env['UNIT'] = result
    run = subprocess.run(['bash', '-e', '-c', command], env=env, capture_output=True, text=True)
    assert (run.returncode == 0) == (result == 'skipped'), run.stdout + run.stderr


@pytest.mark.parametrize('job', ['CHANGES', 'DOCS', 'ATTRIBUTION', 'PRIVACY', 'UNIT_SELECTED'])
def test_rollup_rejects_missing_required_results_or_scope(workflow, job):
    command = workflow['jobs']['ci-rollup']['steps'][-1]['run']
    env = dict(os.environ, CHANGES='success', ATTRIBUTION='success', DOCS='success', PRIVACY='success')
    for name in ('DOCKER_BUILD', 'STREAM', 'UNIT', 'HEADLESS', 'VISUAL', 'ROS_EXAMPLE', 'GUI_RUNTIME'):
        env[name] = 'success'
        env[f'{name}_SELECTED'] = 'true'
    env[job] = ''
    run = subprocess.run(['bash', '-e', '-c', command], env=env, capture_output=True, text=True)
    assert run.returncode != 0, run.stdout + run.stderr


def test_visual_gate_has_no_recording(workflow):
    run = ' '.join(step.get('run', '') for step in workflow['jobs']['stream-visual-e2e']['steps'])
    assert 'stream_visual_e2e.sh' in run
    capture = Path('test/e2e/record_scene.mjs').read_text()
    assert 'assertCanvasChanges' in capture
    assert 'GZ_VISUAL_ONLY' in Path('script/ci/record_pendulum.sh').read_text()


def test_motion_gates_run_frozen_mutations_and_real_recipe(workflow):
    jobs = workflow['jobs']
    for job, gate in [('headless-smoke', 'headless_smoke.sh'),
                      ('stream-visual-e2e', 'stream_visual_e2e.sh')]:
        steps = jobs[job]['steps']
        assert any(f'expect_frozen_failure.sh script/ci/{gate}' in step.get('run', '')
                   for step in steps)
    assert any('scene_recipe_smoke.sh' in step.get('run', '')
               for step in jobs['headless-smoke']['steps'])
