import subprocess
import sys
from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = "script/ci/check_action_pins.py"
SHA = "a1" * 20


def check(root):
    return subprocess.run(
        [sys.executable, ROOT / SCRIPT], cwd=root, capture_output=True, text=True
    )


def test_repository_action_pins():
    result = check(ROOT)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("ref", [
    "org/action@v1.2.3",
    f"org/action@{SHA}",
    "org/action@abcdef0 # v1.2.3",
    f"org/action@{SHA} # v1",
    "docker://image:latest",
    "docker://image@sha256:abcd",
])
def test_reports_each_bad_pin(tmp_path, ref):
    workflow = tmp_path / ".github/workflows/ci.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text("jobs:\n  call:\n    uses: org/repo/.github/workflows/a.yml@main\n")
    action = tmp_path / ".github/actions/sub/build/action.yaml"
    action.parent.mkdir(parents=True)
    action.write_text(f"runs:\n  steps:\n    - uses: {ref}\n")
    result = check(tmp_path)
    assert result.returncode == 1
    assert ".github/workflows/ci.yml:3" in result.stderr
    assert ".github/actions/sub/build/action.yaml:3" in result.stderr


def test_accepts_pins_and_ignores_template(tmp_path):
    workflow = tmp_path / ".github/workflows/ci.yaml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(f"""jobs:
  call:
    uses: org/repo/.github/workflows/a.yml@{SHA} # v0.43.0-rc9
  build:
    steps:
      - uses: "org/action/path@{SHA}" # v1.2.3
      - uses: ./local
      - uses: docker://image@sha256:{'b' * 64}
      - run: |
          echo 'uses: org/action@main'
""")
    template = tmp_path / ".base/.github/workflows/ignored.yml"
    template.parent.mkdir(parents=True)
    template.write_text("jobs:\n  call:\n    uses: org/action@main\n")
    result = check(tmp_path)
    assert result.returncode == 0, result.stderr


def test_action_pins_gate_rollup():
    jobs = yaml.safe_load((ROOT / ".github/workflows/main.yaml").read_text())["jobs"]
    job = jobs["docs-unit"]
    assert "docs-unit" in jobs["ci-rollup"]["needs"]
    assert "if" not in job
    assert any(step.get("run") == f"/usr/bin/python3 {SCRIPT}" and "if" not in step
               for step in job["steps"])
