from pathlib import Path

import pytest


@pytest.mark.parametrize('spec, source, terms', [
    ('2.6', 'script/viewer_lifecycle.sh', ('-viewer', '-owv')),
    ('3.5', 'framework/gz_devkit/scene.py', ('variant', 'model', 'SDF')),
    ('3.10', 'script/exec_scene.sh', ('GZ_SCENE_STAGE',)),
    ('4.9', 'setup.toml', ('shm_size', 'ipc=host', '16 GiB')),
    ('6.9', 'setup.toml', ('devel-test', 'gpu_mode', 'auto', 'CPU')),
    ('6.10', 'Dockerfile', ('gz-sim', 'apt', 'upstream')),
])
def test_parity_row_evidence(spec, source, terms):
    lines = Path('doc/PARITY.md').read_text().splitlines()
    rows = [line for line in lines if line.startswith(f'| {spec} |')]
    assert len(rows) == 1, spec
    evidence = rows[0].split('|')[4]
    assert source in evidence and Path(source).is_file()
    for term in terms:
        assert term in evidence
