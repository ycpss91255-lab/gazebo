from pathlib import Path

import pytest


@pytest.mark.parametrize('stage', ['gui', 'headless', 'stream', 'devel-test'])
def test_stage_waits_for_an_explicit_workload(stage):
    dockerfile = Path('Dockerfile').read_text()
    stage_body = dockerfile.split(f'FROM devel AS {stage}\n', 1)[1].split('\nFROM ', 1)[0]
    assert 'CMD ["sleep", "infinity"]' in stage_body
    assert 'HEALTHCHECK NONE' in dockerfile
