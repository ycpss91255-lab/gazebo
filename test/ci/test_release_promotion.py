import os
import subprocess
from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "script/ci/check_release_tree.sh"
FINAL = "v1.2.3"
RC = f"{FINAL}-rc10"


def git(repo, *args):
    return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()


@pytest.fixture
def candidate(tmp_path, monkeypatch):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.name", "Fixture")
    git(tmp_path, "config", "user.email", "54975526+ycpss91255@users.noreply.github.com")
    git(tmp_path, "config", "commit.gpgSign", "false")
    git(tmp_path, "config", "tag.gpgSign", "false")
    (tmp_path / "payload").write_text("older\n")
    git(tmp_path, "add", "payload")
    git(tmp_path, "commit", "-qm", "older candidate")
    git(tmp_path, "tag", f"{FINAL}-rc9")
    (tmp_path / "payload").write_text("validated\n")
    git(tmp_path, "commit", "-qam", "candidate")
    git(tmp_path, "tag", "-am", "candidate", RC)
    git(tmp_path, "tag", f"{FINAL}-rc999-extra")

    gh = tmp_path / "gh"
    gh.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$@" > gh-args\n'
        'printf "%s\\n" "$RC_RESULT"\nexit "${GH_RC:-0}"\n'
    )
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    monkeypatch.setenv("RC_RESULT", "success")
    return tmp_path


def check(repo):
    assert CHECK.is_file(), "release tree check is missing"
    return subprocess.run([CHECK, FINAL], cwd=repo, capture_output=True, text=True)


def test_distinct_commits_with_the_same_tree_can_publish(candidate):
    git(candidate, "commit", "--allow-empty", "-qm", "promote")
    git(candidate, "tag", "-am", "promote", FINAL)
    rc_commit = git(candidate, "rev-parse", f"{RC}^{{commit}}")
    assert git(candidate, "rev-parse", f"{FINAL}^{{commit}}") != rc_commit

    result = check(candidate)

    assert result.returncode == 0, result.stderr
    args = (candidate / "gh-args").read_text().splitlines()
    for flag, value in [
        ("--workflow", "main.yaml"),
        ("--event", "push"),
        ("--branch", RC),
        ("--commit", rc_commit),
        ("--limit", "1"),
    ]:
        assert args[args.index(flag) + 1] == value


@pytest.mark.parametrize("latest", [RC, f"{FINAL}-rc011"])
def test_older_matching_tree_cannot_publish(candidate, latest):
    if latest != RC:
        git(candidate, "tag", latest)
    git(candidate, "tag", FINAL, f"{FINAL}-rc9")

    result = check(candidate)

    assert result.returncode != 0
    assert latest in result.stderr and "differs" in result.stderr
    assert not (candidate / "gh-args").exists()


@pytest.mark.parametrize(
    ("conclusion", "gh_rc"), [("failure", "0"), ("", "0"), ("success", "1")],
    ids=["failed-ci", "missing-ci", "api-error"],
)
def test_matching_tree_requires_successful_ci(candidate, monkeypatch, conclusion, gh_rc):
    git(candidate, "tag", FINAL)
    monkeypatch.setenv("RC_RESULT", conclusion)
    monkeypatch.setenv("GH_RC", gh_rc)

    assert check(candidate).returncode != 0


def test_missing_rc_blocks_release(candidate):
    git(candidate, "tag", "-d", RC, f"{FINAL}-rc9")
    git(candidate, "tag", FINAL)

    result = check(candidate)

    assert result.returncode != 0
    assert "No RC tag found" in result.stderr


def test_tag_workflow_checks_promotion_before_release():
    workflow = yaml.load((ROOT / ".github/workflows/main.yaml").read_text(), Loader=yaml.BaseLoader)
    jobs = workflow["jobs"]
    assert workflow["on"]["push"]["tags"] == ["v*"]
    gate = jobs["commit-attribution"]
    checks = [step for step in gate["steps"] if "check_release_tree.sh" in step.get("run", "")]
    assert len(checks) == 1, "tag workflow is missing the release tree check"
    assert checks[0]["if"] == "startsWith(github.ref, 'refs/tags/v') && !contains(github.ref_name, '-')"
    assert checks[0]["env"]["GH_TOKEN"] == "${{ github.token }}"
    assert gate["permissions"]["actions"] == "read"
    assert gate["steps"][0]["with"]["fetch-depth"] == "0"
    assert "commit-attribution" in jobs["ci-rollup"]["needs"]
    needs = jobs["call-release"]["needs"]
    assert needs == "ci-rollup" or "ci-rollup" in needs
