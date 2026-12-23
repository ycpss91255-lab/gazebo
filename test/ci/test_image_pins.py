import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "script/ci/image_pins.py"
BASELINE = Path("config/upstream-versions.json")
DIGEST = "sha256:" + "a" * 64


def check(root):
    return subprocess.run([sys.executable, CHECK], cwd=root, text=True, capture_output=True)


@pytest.mark.parametrize("path,line", [
    ("Dockerfile", "FROM --platform=linux/amd64 alpine AS sys"),
    ("script/ci/ros/Dockerfile", "ARG ROS_IMAGE=ros:jazzy"),
    ("compose.yaml", '  image: "postgres:15"'),
    (".github/workflows/test.yml", "  BASE_IMAGE: ubuntu:24.04"),
    (".github/workflows/test.yml", "  container: ubuntu:24.04"),
    (".github/workflows/test.yml", "    - uses: docker://alpine:3"),
    (".github/workflows/test.yml", "    - run: docker create alpine:3"),
    ("script/run.sh", 'docker run --rm -e FOO=bar \\\n  alpine:latest echo ok'),
    ("script/ci/pull.sh", 'docker pull "alpine:3@sha256:abc"'),
    ("script/ci/tool.sh", 'tool="${BROWSER_IMAGE:-browser:v1}"'),
    ("script/ci/tool.sh", 'tool=browser:v1\ndocker pull "$tool"'),
    ("Dockerfile", "FROM ubuntu:24.04@sha256:" + "b" * 64),
    ("compose.yml", "image: ${SERVER-image:latest}"),
    ("script/image.sh", 'export X_IMAGE="${X_IMAGE-browser:latest}"'),
    ("script/ci/tool.sh", 'docker run --tty --pull always "$REGISTRY/browser:latest"'),
    ("script/ci/tool.sh", 'docker run --network host -it --rm alpine:3'),
    ("script/hooks/post/run.sh", 'pinned_image=viewer:latest\nimage="${GZ_VIEWER_IMAGE:-$pinned_image}"\nviewer_docker pull "$image"'),
])
def test_rejects_unlocked_image(tmp_path, path, line):
    (tmp_path / BASELINE).parent.mkdir()
    (tmp_path / BASELINE).write_text(json.dumps({"images": {"ubuntu:24.04": DIGEST}}))
    target = tmp_path / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(line)
    result = check(tmp_path)
    assert result.returncode == 1 and path in result.stderr, result.stderr


def test_reviewed_images():
    result = check(ROOT)
    assert result.returncode == 0, result.stderr
    images = json.loads((ROOT / BASELINE).read_text())["images"]
    assert len(images) >= 6
    assert {"ubuntu:24.04", "ros:jazzy"} <= images.keys()


def test_worker_uses_default_tools_pin():
    result = check(ROOT)
    default = next(line.removeprefix("ARG ") for line in (ROOT / "Dockerfile").read_text().splitlines()
                   if line.startswith("ARG TEST_TOOLS_IMAGE="))
    assert default in result.stdout.splitlines()
    workflow = (ROOT / ".github/workflows/main.yaml").read_text()
    assert "build_args: TEST_TOOLS_IMAGE=${{ needs.changes.outputs.TEST_TOOLS_IMAGE }}" in workflow


@pytest.mark.parametrize("path,key", [
    ("Dockerfile", "BASE_IMAGE"),
    ("Dockerfile", "TEST_TOOLS_IMAGE"),
    ("script/ci/ros/Dockerfile", "ROS_IMAGE"),
])
def test_build_rejects_floating_override(path, key):
    guards = [line[4:] for line in (ROOT / path).read_text().splitlines()
              if line.startswith("RUN ") and f"{key} requires" in line]
    assert len(guards) == 1
    for ref, expected in [("ubuntu:24.04", 1), ("ubuntu:24.04@" + DIGEST, 0)]:
        result = subprocess.run(["bash", "-euc", guards[0]], env={key: ref}, capture_output=True)
        assert result.returncode == expected


def test_reviewed_reference_and_local_stages(tmp_path):
    (tmp_path / BASELINE).parent.mkdir()
    (tmp_path / BASELINE).write_text(json.dumps({"images": {"ubuntu:24.04": DIGEST}}))
    (tmp_path / "Dockerfile").write_text(
        f'ARG BASE_IMAGE="ubuntu:24.04@{DIGEST}"\n'
        'FROM ${BASE_IMAGE} AS sys\nFROM sys AS devel\nFROM scratch\n')
    (tmp_path / "compose.yaml").write_text('image: gazebo:headless\n')
    result = check(tmp_path)
    assert result.returncode == 0, result.stderr


def test_osrf_install_failure_is_actionable():
    content = (ROOT / "Dockerfile").read_text()
    install = next(layer for layer in content.split("\nRUN ") if "gz-harmonic=" in layer)
    message = install.split("|| {", 1)[1].split("}", 1)[0]
    assert "OSRF" in message and "Dockerfile" in message
    assert "config/gazebo/harmonic.lock" in message and "exit 1" in message


def test_tools_guard_is_portable():
    guard, = (line[4:] for line in (ROOT / "Dockerfile").read_text().splitlines()
              if line.startswith("RUN ") and "TEST_TOOLS_IMAGE requires" in line)
    for ref, expected in [("test-tools:v1.2.3", 0), ("tools:v1@" + DIGEST, 0),
                          ("tools:v1", 1), ("tools:v1@sha256:" + "z" * 64, 1)]:
        result = subprocess.run(["sh", "-euc", guard], env={"TEST_TOOLS_IMAGE": ref}, capture_output=True)
        assert result.returncode == expected, result.stderr


def test_digest_pr_explains_how_to_start_ci():
    workflow = (ROOT / ".github/workflows/bot-gazebo-upstream-version.yaml").read_text()
    assert "close and reopen" in workflow.lower()


@pytest.mark.parametrize("name", ["gazebo", "verify-85", "ci-85-pin-base-digests"])
def test_generated_compose_build_outputs(tmp_path, name):
    (tmp_path / BASELINE).parent.mkdir()
    (tmp_path / BASELINE).write_text(json.dumps({"images": {}}))
    compose = tmp_path / "compose.yaml"
    stages = ("devel", "gui", "headless", "stream", "test-tools-stage", "test")
    compose.write_text("services:\n" + "".join(
        f"  {stage}:\n    image: ${{DOCKER_HUB_USER:-local}}/{name}:{stage}\n"
        for stage in stages))
    result = check(tmp_path)
    assert result.returncode == 0, result.stderr
    compose.write_text(compose.read_text() + f"  extra:\n    image: ${{DOCKER_HUB_USER:-local}}/{name}:latest\n")
    result = check(tmp_path)
    assert result.returncode == 1 and f"{name}:latest" in result.stderr, result.stderr


@pytest.mark.parametrize("path, line", [
    ("Dockerfile", "FROM gazebo:11\n"),
    ("Dockerfile", "FROM gazebo:latest AS sim\n"),
    ("script/ci/probe.sh", "docker run --rm gazebo:gzserver11 true\n"),
    ("compose.yaml", "image: gazebo:libgazebo11\n"),
    ("Dockerfile", "ARG T=11\nFROM gazebo:${T}\n"),
    ("Dockerfile", "FROM gazebo:${T:-11}\n"),
    ("script/ci/probe.sh", "docker run --rm gazebo:${TAG:-latest} true\n"),
])
def test_rejects_docker_hub_gazebo_image(tmp_path, path, line):
    (tmp_path / BASELINE).parent.mkdir()
    (tmp_path / BASELINE).write_text(json.dumps({"images": {}}))
    target = tmp_path / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(line)
    result = check(tmp_path)
    assert result.returncode == 1 and "gazebo:" in result.stderr, result.stderr


def test_jazzy_snapshot_install():
    baseline = json.loads((ROOT / BASELINE).read_text())
    assert "ros_apt_snapshot" in baseline
    date = baseline["ros_apt_snapshot"]["jazzy"]
    dockerfile = (ROOT / "script/ci/ros/Dockerfile").read_text()
    assert f"ARG ROS_APT_SNAPSHOT={date}" in dockerfile
    assert "bash /install-jazzy.sh" in dockerfile
    for text in (dockerfile, (ROOT / "script/ci/ros_example.sh").read_text()):
        assert "packages.ros.org" not in text
        assert "apt-get update" not in text
    install = (ROOT / "script/ci/ros/install-jazzy.sh").read_text()
    assert "packages.ros.org" not in install
    assert install.index("snapshots.ros.org/jazzy/$ROS_APT_SNAPSHOT/ubuntu") < install.index("apt-get update")
    assert install.index("apt-get install") < install.index("apt-get check")

def test_viewer_pin_matches_consumers_and_docs():
    images = json.loads((ROOT / BASELINE).read_text())["images"]
    viewer, = [tag for tag in images if tag.startswith("ghcr.io/ycpss91255-lab/gazebo_web_viewer:")]
    pin = f"{viewer}@{images[viewer]}"
    for path, variable in [("script/hooks/post/run.sh", "pinned_image"),
                           ("script/ci/stream_visual_e2e.sh", "pinned")]:
        assert f"{variable}={pin}" in (ROOT / path).read_text().splitlines(), path
    for path in ["README.md", "doc/README.zh-TW.md", "doc/README.zh-CN.md", "doc/README.ja.md",
                 "doc/adr/0002-viewer-image.md", "doc/test/TEST.md"]:
        assert viewer in (ROOT / path).read_text(), path
