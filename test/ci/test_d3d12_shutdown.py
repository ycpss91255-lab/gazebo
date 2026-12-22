from pathlib import Path
import subprocess

import pytest


@pytest.mark.parametrize("driver,existing,expected", [
    ("d3d12", "", "libd3d12core.so"),
    ("d3d12", "libc.so.6", "libd3d12core.so:libc.so.6"),
    ("llvmpipe", "libc.so.6", "libc.so.6"),
    ("", "", ""),
])
def test_entrypoint_exports_d3d12_preload(driver, existing, expected):
    result = subprocess.run(
        ["bash", "-eu", "-c",
         'source script/entrypoint.sh; exec bash -c \'printf %s "${LD_PRELOAD:-}"\''],
        cwd=Path(__file__).resolve().parents[2],
        env={"GALLIUM_DRIVER": driver, "LD_PRELOAD": existing},
        check=True, capture_output=True, text=True,
    )
    assert result.stdout == expected
