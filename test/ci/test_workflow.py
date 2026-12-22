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
        'changes', 'docs', 'call-docker-build', 'commit-attribution', 'privacy-check', 'docs-unit', 'stream-smoke', 'unit', 'headless-smoke', 'stream-visual-e2e', 'ros-example', 'gui-runtime', 'release-tag', 'uid-matrix',
    }


def test_pr_recording_is_local(workflow):
    jobs = workflow['jobs']
    assert 'demo-video' not in jobs


@pytest.mark.parametrize('event', ['pull_request', 'merge_group', 'push', 'workflow_dispatch'])
@pytest.mark.parametrize('job', ['ATTRIBUTION', 'PRIVACY', 'DOCKER_BUILD', 'STREAM', 'UNIT', 'HEADLESS', 'VISUAL', 'ROS_EXAMPLE', 'GUI_RUNTIME', 'RELEASE_TAG', 'UID_MATRIX', 'DOCS_UNIT'])
@pytest.mark.parametrize('result', ['success', 'failure', 'skipped', 'cancelled'])
def test_rollup_requires_selected_jobs_to_succeed(workflow, event, job, result):
    command = workflow['jobs']['ci-rollup']['steps'][0]['run']
    env = dict(os.environ, CHANGES='success', ATTRIBUTION='success', DOCS='success', PRIVACY='success', RELEASE_TAG='success', UID_MATRIX='success', DOCS_UNIT='success', EVENT_NAME=event)
    for name in ('DOCKER_BUILD', 'STREAM', 'UNIT', 'HEADLESS', 'VISUAL', 'ROS_EXAMPLE', 'GUI_RUNTIME'):
        env[name] = 'success'
        env[f'{name}_SELECTED'] = 'true'
    env[job] = result
    run = subprocess.run(['bash', '-e', '-c', command], env=env, capture_output=True, text=True)
    assert (run.returncode == 0) == (result == 'success'), run.stdout + run.stderr


@pytest.mark.parametrize('result', ['success', 'failure', 'skipped', 'cancelled'])
def test_rollup_requires_unselected_jobs_to_skip(workflow, result):
    command = workflow['jobs']['ci-rollup']['steps'][0]['run']
    env = dict(os.environ, CHANGES='success', ATTRIBUTION='success', DOCS='success', PRIVACY='success', RELEASE_TAG='success', UID_MATRIX='success', DOCS_UNIT='success')
    for job in ('DOCKER_BUILD', 'STREAM', 'UNIT', 'HEADLESS', 'VISUAL', 'ROS_EXAMPLE', 'GUI_RUNTIME'):
        env[job] = 'skipped'
        env[f'{job}_SELECTED'] = 'false'
    env['UNIT'] = result
    run = subprocess.run(['bash', '-e', '-c', command], env=env, capture_output=True, text=True)
    assert (run.returncode == 0) == (result == 'skipped'), run.stdout + run.stderr


@pytest.mark.parametrize('job', ['CHANGES', 'DOCS', 'ATTRIBUTION', 'PRIVACY', 'UNIT_SELECTED'])
def test_rollup_rejects_missing_required_results_or_scope(workflow, job):
    command = workflow['jobs']['ci-rollup']['steps'][0]['run']
    env = dict(os.environ, CHANGES='success', ATTRIBUTION='success', DOCS='success', PRIVACY='success', RELEASE_TAG='success', UID_MATRIX='success', DOCS_UNIT='success')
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


@pytest.mark.parametrize(('ref', 'valid'), [
    ('refs/tags/v0.0.0', True),
    ('refs/tags/v12.34.56', True),
    ('refs/tags/v1.2.3-rc1', True),
    ('refs/tags/v1.2.3-rc012', True),
    ('refs/tags/v1.2', False),
    ('refs/tags/v01.2.3', False),
    ('refs/tags/v1.02.3', False),
    ('refs/tags/v1.2.03', False),
    ('refs/tags/v1.2.3-rc', False),
    ('refs/tags/v1.2.3-rcoops', False),
    ('refs/tags/v1.2.3-RC1', False),
    ('refs/tags/v1.2.3-rc1-extra', False),
    ('refs/tags/v1.2.3+build', False),
    ('refs/tags/v1x2x3', False),
    ('refs/tags/v1.2.３', False),
    ('refs/tags/latest', False),
    ('refs/heads/v1.2.3', None),
])
def test_release_tag_format(workflow, tmp_path, ref, valid):
    job = workflow['jobs'].get('release-tag')
    assert job, 'release-tag validation job is missing'
    output = tmp_path / 'output'
    output.touch()
    env = dict(os.environ, GITHUB_REF=ref, GITHUB_OUTPUT=str(output))
    run = subprocess.run(
        ['bash', '-e', '-c', job['steps'][0]['run']],
        env=env, capture_output=True, text=True,
    )
    assert (run.returncode == 0) == (valid is not False), run.stderr
    if valid is False:
        assert ref.removeprefix('refs/tags/') in run.stderr
        assert 'vX.Y.Z or vX.Y.Z-rcN' in run.stderr
    assert output.read_text() == ('valid=true\n' if valid else '')


def test_release_waits_for_valid_tag_and_green_rollup(workflow):
    assert workflow['on']['push']['tags'] == ['v*']
    jobs = workflow['jobs']
    assert 'release-tag' in jobs, 'release-tag validation job is missing'
    tag_job = jobs['release-tag']
    assert 'if' not in tag_job
    assert tag_job['outputs']['valid'] == '${{ steps.validate.outputs.valid }}'
    assert tag_job['steps'][0]['id'] == 'validate'
    rollup = jobs['ci-rollup']
    assert 'release-tag' in rollup['needs']
    assert rollup['steps'][0]['env']['RELEASE_TAG'] == '${{ needs.release-tag.result }}'
    assert set(jobs['call-release']['needs']) == {'ci-rollup', 'release-tag'}
    assert jobs['call-release']['if'] == (
        "github.event_name == 'push' && needs.release-tag.outputs.valid == 'true'"
    )


def test_uid_matrix_is_required_and_runs_without_gpu(workflow):
    jobs = workflow['jobs']
    rollup = jobs['ci-rollup']
    assert 'uid-matrix' in rollup['needs']
    matrix = jobs['uid-matrix']
    assert 'if' not in matrix
    assert any(step.get('run') == 'script/ci/uid_matrix.sh --no-gpu' for step in matrix['steps'])
    step = rollup['steps'][0]
    assert step['env']['UID_MATRIX'] == '${{ needs.uid-matrix.result }}'
    env = dict(os.environ, **dict.fromkeys(step['env'], 'success'))
    env['UID_MATRIX'] = 'failure'
    run = subprocess.run(['bash', '-e', '-c', step['run']], env=env, capture_output=True, text=True)
    assert run.returncode == 1, run.stdout + run.stderr


def test_headless_ci_checks_default_base_image_accounts(workflow):
    dockerfile = Path('Dockerfile').read_text()
    default_image = next(
        line.split('=', 1)[1].strip('"') for line in dockerfile.splitlines()
        if line.startswith('ARG BASE_IMAGE=')
    )
    steps = workflow['jobs']['headless-smoke']['steps']
    probes = [step for step in steps if step.get('name') == 'Check upstream Ubuntu image accounts']
    assert [step['env']['BASE_IMAGE'] for step in probes] == ['${{ needs.changes.outputs.BASE_IMAGE }}']
    output = subprocess.check_output(['python3', 'script/ci/image_pins.py'], text=True)
    assert f'BASE_IMAGE={default_image}' in output.splitlines()


def test_sim_pr_smoke(workflow):
    steps = workflow['jobs']['headless-smoke']['steps']
    commands = [step.get('run', '') for step in steps]
    build = next(i for i, cmd in enumerate(commands) if 'docker build --target headless' in cmd)
    assert 'bash script/ci/io_plugin_smoke.sh' in commands[build + 1:]
    assert not Path('Dockerfile.sim').exists()
    gate = next((step for step in steps if 'test ! -d /opt/ros' in step.get('run', '')), {})
    assert gate.get('if') == "github.ref_type == 'tag'"


def test_sim_release_pin(workflow):
    jobs = workflow['jobs']
    assert 'packages' not in jobs['ci-rollup']['permissions']
    job = jobs['release-sim']
    assert job['needs'] == 'call-release'
    assert job['outputs']['sim_image'] == '${{ steps.sim.outputs.sim_image }}'
    script = next(step['run'] for step in job['steps'] if step.get('id') == 'sim')
    assert script.index('docker build --target headless') < script.index('bash script/ci/io_plugin_smoke.sh')
    assert script.index('bash script/ci/io_plugin_smoke.sh') < script.index('bash script/ci/publish_sim.sh')


@pytest.mark.parametrize('registry', ['sha256:' + 'a'*64, 'sha256:' + 'b'*64, 'invalid'])
def test_sim_registry_digest(tmp_path, registry):
    script = Path('script/ci/publish_sim.sh')
    assert script.exists()
    digest = 'sha256:' + 'a'*64
    env = dict(os.environ, GITHUB_REF_NAME='v1.0.0', RUNNER_TEMP=str(tmp_path),
               GITHUB_OUTPUT=str(tmp_path/'output'), GITHUB_STEP_SUMMARY=str(tmp_path/'summary'),
               PUSHED=digest, REGISTRY=registry)
    run = subprocess.run(['bash', '-ec', """
docker() {
    case "$1 $2" in
        "push "*) echo "v1.0.0: digest: $PUSHED size: 100";;
        "buildx imagetools") echo "$REGISTRY";;
        *) return 1;;
    esac
}
gh() {
    case "$1 $2" in
        "release view") echo "Existing notes";;
        "release edit") cat "${!#}" > "$RUNNER_TEMP/edited";;
        *) return 1;;
    esac
}
source script/ci/publish_sim.sh ghcr.io/example/gazebo-sim
"""], env=env, capture_output=True, text=True)
    if registry != digest:
        assert run.returncode != 0
        assert not (tmp_path/'edited').exists()
        assert not (tmp_path/'output').exists()
        return
    assert run.returncode == 0, run.stderr
    pin = 'ghcr.io/example/gazebo-sim@' + digest
    assert (tmp_path/'output').read_text().strip() == 'sim_image=' + pin
    assert (tmp_path/'edited').read_text().startswith('Existing notes')
    assert pin in (tmp_path/'edited').read_text()
    assert pin in (tmp_path/'summary').read_text()
