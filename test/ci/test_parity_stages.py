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
