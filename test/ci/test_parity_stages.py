from pathlib import Path

import pytest


@pytest.mark.parametrize('stage', ['gui', 'headless', 'stream', 'devel-test'])
def test_stage_waits_for_an_explicit_workload(stage):
    dockerfile = Path('Dockerfile').read_text()
    stage_body = dockerfile.split(f'FROM devel AS {stage}\n', 1)[1].split('\nFROM ', 1)[0]
    assert 'CMD ["sleep", "infinity"]' in stage_body
    assert 'HEALTHCHECK NONE' in dockerfile


def test_test_stage_returns_to_the_mounted_workspace():
    dockerfile = Path('Dockerfile').read_text()
    test_stage = dockerfile.split('FROM devel AS devel-test\n', 1)[1]
    test_stage = test_stage.split('builder + runtime split', 1)[0]
    workdirs = [line for line in test_stage.splitlines() if line.startswith('WORKDIR ')]
    assert workdirs[-1] == 'WORKDIR "${HOME}/work"'


def test_sys_builds_directly_from_the_base_image():
    stages = [
        line for line in Path('Dockerfile').read_text().splitlines()
        if line.startswith('FROM ')
    ]
    assert stages == [
        'FROM ${BASE_IMAGE} AS sys',
        'FROM sys AS devel-base',
        'FROM devel-base AS devel',
        'FROM devel AS gui',
        'FROM devel AS headless',
        'FROM devel AS stream',
        'FROM ${TEST_TOOLS_IMAGE} AS test-tools-stage',
        'FROM devel AS devel-test',
    ]
