from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("command,driver,existing,expected", [
    ("sim", "d3d12", "", "libd3d12core.so"),
    ("sim", "d3d12", "libc.so.6", "libd3d12core.so:libc.so.6"),
    ("sim", "llvmpipe", "libc.so.6", "libc.so.6"),
    ("sim", "", "", ""),
    ("launch", "d3d12", "libc.so.6", "libc.so.6"),
])
def test_gz_without_entrypoint(tmp_path, command, driver, existing, expected):
    gz = tmp_path / "gz"
    vendor = tmp_path / "gz.vendor"
    vendor.write_text('#!/bin/sh\nprintf "%s\\n" "$@" "${LD_PRELOAD:-}"\n')
    vendor.chmod(0o755)
    dockerfile = (ROOT / "Dockerfile").read_text()
    if "COPY --chmod=0755 script/gz.sh /usr/bin/gz" in dockerfile.splitlines():
        shutil.copy(ROOT / "script/gz.sh", gz)
    else:
        vendor.rename(gz)
    result = subprocess.run(
        [gz, command, "world with spaces"],
        env={"GALLIUM_DRIVER": driver, "LD_PRELOAD": existing},
        check=True, capture_output=True, text=True,
    )
    assert result.stdout.splitlines() == [command, "world with spaces", expected]
