import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = "script/ci/check_forbidden_names.py"


def scan(root, names, *flags):
    assert (ROOT / SCRIPT).is_file(), f"Missing scanner: {SCRIPT}"
    env = os.environ.copy()
    if names is None:
        env.pop("FORBIDDEN_NAMES", None)
    else:
        env["FORBIDDEN_NAMES"] = names
    command = [sys.executable, SCRIPT, *flags]
    if root is not None:
        command.append(str(root))
    return subprocess.run(
        command,
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )


@pytest.fixture
def checkout(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "tracked notes.txt").write_text("clean text\n")
    (tmp_path / ".base").mkdir()
    (tmp_path / ".base/ignored.txt").write_text("fixture-account\n")
    (tmp_path / "binary").write_bytes(b"fixture-account\x00")
    (tmp_path / "link").symlink_to("untracked.txt")
    subprocess.run(
        ["git", "add", "-f", "--", "tracked notes.txt", ".base/ignored.txt", "binary", "link"],
        cwd=tmp_path, check=True,
    )
    (tmp_path / "untracked.txt").write_text("fixture-account\n")
    return tmp_path


@pytest.mark.parametrize("flags", [(), ("--allow-unset",)], ids=["strict", "allow-unset"])
def test_hits_report_only_locations_and_pattern_indices(checkout, flags):
    (checkout / "tracked notes.txt").write_text(
        "clean text\nprivate context FIXTURE-ACCOUNT-example\nprivate context Fixture-Owner\n"
    )
    result = scan(checkout, " fixture-owner , , Fixture-Account , ", *flags)
    assert result.returncode == 1
    log = (result.stdout + result.stderr).lower()
    for sensitive in ("fixture-owner", "fixture-account", "private context"):
        assert sensitive not in log

    indices = {}
    for hit in result.stdout.splitlines():
        match = re.fullmatch(r"tracked notes\.txt:([23])\b\D+(\d+)\D*", hit)
        assert match, hit
        line, index = map(int, match.groups())
        assert line not in indices
        indices[line] = index
    assert indices == {2: 2, 3: 1}


def test_clean_tracked_files_pass_despite_base_and_untracked_hits(checkout):
    assert scan(checkout, "fixture-account").returncode == 0


def test_hit_redacts_names_in_filename_and_matched_line(checkout):
    path = checkout / "Fixture-Owner-notes.txt"
    matched_line = "Account recorded as FIXTURE-ACCOUNT"
    path.write_text(matched_line + "\n")
    subprocess.run(["git", "add", "--", path.name], cwd=checkout, check=True)

    result = scan(checkout, "fixture-owner,fixture-account")
    assert result.returncode == 1
    output = (result.stdout + result.stderr).casefold()
    assert "fixture-owner" not in output
    assert "fixture-account" not in output
    assert matched_line.casefold() not in output
    assert path.name.casefold() not in output
    assert re.search(r":1 \(pattern 2\)", result.stdout)


@pytest.mark.parametrize("names", [None, "", " , , "], ids=["unset", "empty", "empty-items"])
def test_missing_names_require_explicit_skip(checkout, names):
    strict = scan(checkout, names)
    assert strict.returncode == 2
    assert "FORBIDDEN_NAMES" in strict.stderr

    optional = scan(checkout, names, "--allow-unset")
    assert optional.returncode == 0
    assert optional.stdout.splitlines() == [
        "SKIPPED: FORBIDDEN_NAMES secret not available to this pull request (fork or Dependabot)"
    ]


def test_git_error_is_reported(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    result = scan(tmp_path, "fixture-account")
    assert result.returncode == 2
    assert "git" in result.stderr.lower()


@pytest.fixture
def workflow_jobs():
    return yaml.safe_load((ROOT / ".github/workflows/main.yaml").read_text())["jobs"]


def test_workflow_requires_scan_and_limits_optional_mode(workflow_jobs):
    jobs = workflow_jobs
    assert "docs-unit" in jobs
    steps = jobs["docs-unit"]["steps"]
    checkout_step = next(i for i, step in enumerate(steps)
                         if step.get("uses", "").startswith("actions/checkout@"))
    guard = next(step for step in steps[checkout_step + 1:]
                 if step.get("name") == "Forbidden names scan")
    assert "if" not in jobs["docs-unit"]
    assert "if" not in guard
    assert guard["env"]["FORBIDDEN_NAMES"] == "${{ secrets.FORBIDDEN_NAMES }}"
    assert guard["env"]["ALLOW_UNSET"] == (
        "${{ github.event_name == 'pull_request' && "
        "(github.event.pull_request.head.repo.full_name != github.repository || "
        "github.actor == 'dependabot[bot]') && '--allow-unset' || '' }}"
    )
    assert guard["run"] == f'python3 {SCRIPT} ${{ALLOW_UNSET:+"$ALLOW_UNSET"}}'
    rollup = jobs["ci-rollup"]
    assert "docs-unit" in rollup["needs"]
    assert rollup["steps"][0]["env"]["DOCS_UNIT"] == "${{ needs.docs-unit.result }}"
    assert "DOCS_UNIT" in rollup["steps"][0]["run"]


@pytest.mark.parametrize("event, actor, head, optional", [
    ("pull_request", "dependabot[bot]", "origin", True),
    ("merge_group", "dependabot[bot]", None, False),
    ("push", "dependabot[bot]", None, False),
    ("workflow_dispatch", "dependabot[bot]", None, False),
    ("pull_request", "human", "origin", False),
    ("pull_request", "human", "fork", True),
])
def test_allow_unset_matrix(workflow_jobs, event, actor, head, optional):
    steps = workflow_jobs["docs-unit"]["steps"]
    guard = next(step for step in steps if step.get("name") == "Forbidden names scan")
    expression = guard["env"]["ALLOW_UNSET"]
    event_check, alternatives, result = expression.split(" && ")
    checks = {
        "${{ github.event_name == 'pull_request'": event == "pull_request",
        "github.event.pull_request.head.repo.full_name != github.repository": head != "origin",
        "github.actor == 'dependabot[bot]'": actor == "dependabot[bot]",
    }
    assert result == "'--allow-unset' || '' }}"
    matches = checks[event_check] and any(checks[part] for part in alternatives.strip("()").split(" || "))
    assert matches is optional
