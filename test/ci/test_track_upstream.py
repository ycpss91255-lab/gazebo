import gzip
import json
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "script/ci/track_upstream.py"
FIXTURES = ROOT / "test/fixtures"


def test_tracker_cli_is_available():
    result = subprocess.run([sys.executable, str(SCRIPT), "run", "--help"],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "--dry-run" in result.stdout


def load_tracker():
    sys.path.insert(0, str(SCRIPT.parent))
    try:
        import track_upstream
        return track_upstream
    finally:
        sys.path.pop(0)


def test_recorded_upstream_matches_baseline(monkeypatch, tmp_path):
    tracker = load_tracker()
    payload = (FIXTURES / "upstream-apt-packages.txt").read_bytes()
    tags = (FIXTURES / "upstream-ros-tags.json").read_bytes()
    monkeypatch.setattr(tracker, "download", lambda url: tags if url.startswith(
        tracker.TAGS_URL) else gzip.compress(payload))
    images = json.loads(tracker.BASELINE.read_text())["images"]
    monkeypatch.setattr(tracker, "inspect_image", images.__getitem__)
    observed = tracker.observe()
    snapshot = {
        "images": images,
        "tags": {item["name"]: item["digest"] for item in json.loads(tags)["results"]},
        "packages": {
            "gz-harmonic": "1.0.0-1~noble",
            "libgz-sim8": "8.16.0-1~noble",
            "ros-jazzy-ros-gz": "1.0.25-1noble.20261105.155008",
        },
    }
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps(snapshot))
    monkeypatch.setattr(tracker, "BASELINE", baseline)
    current = tracker.read_current(ROOT / "Dockerfile")
    assert observed == snapshot
    assert current["tags"].keys() == snapshot["tags"].keys()
    assert tracker.render_changes(snapshot, observed) == ""


def test_pins_and_vendor_context(tmp_path):
    tracker = load_tracker()
    dockerfile = tmp_path / "Dockerfile"
    baseline = json.loads(tracker.BASELINE.read_text())
    digest = "sha256:" + "f" * 64
    dockerfile.write_text(f'ARG BASE_IMAGE=osrf/ros:jazzy-desktop-full@{digest}\n'
                          'RUN apt-get install "ros-${ROS_DISTRO}-ros-gz=1.2.3"\n')
    current = tracker.read_current(dockerfile)
    assert current["tags"][tracker.TAG] == digest
    assert current["packages"]["ros-jazzy-ros-gz"] == "1.2.3"
    body = tracker.render_changes(current, baseline)
    assert digest in body and "1.2.3" in body
    assert "ROS vendor" in body


def test_issue_is_created_once_then_edited(monkeypatch):
    tracker = load_tracker()
    issues = []
    writes = []

    def command(*args):
        if args[2] == "--paginate":
            return json.dumps([issues])
        payload = json.loads(Path(args[args.index("--input") + 1]).read_text())
        method = args[args.index("--method") + 1]
        writes.append(method)
        if method == "POST":
            issues.append({"number": 46, "title": payload["title"], "state": "open",
                           "user": {"login": "github-actions[bot]"}})
        issues[0].update(payload)
        return "https://github.example/issues/46"

    monkeypatch.setattr(tracker, "command", command)
    tracker.publish("")
    assert writes == []
    tracker.publish("first")
    tracker.publish("first")
    issues[0]["state"] = "closed"
    tracker.publish("first")
    assert issues[0]["state"] == "closed"
    tracker.publish("second")
    assert writes == ["POST", "PATCH"]
    assert issues[0]["body"] == "second"
    assert issues[0]["state"] == "open"

    snapshot = {"tags": {}, "packages": {}}
    monkeypatch.setattr(tracker, "read_current", lambda _: snapshot)
    monkeypatch.setattr(tracker, "observe", lambda: snapshot)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "run", "--dry-run"])
    tracker.main()
    assert writes == ["POST", "PATCH"]

    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "run"])
    tracker.main()
    tracker.main()
    assert writes == ["POST", "PATCH", "PATCH"]
    assert issues[0]["state"] == "closed"
    assert issues[0]["state_reason"] == "completed"
    assert tracker.MARKER in issues[0]["body"]
    assert "match" in issues[0]["body"]

    tracker.publish("second")
    assert writes == ["POST", "PATCH", "PATCH", "PATCH"]
    assert issues[0]["state"] == "open"


def test_apt_candidate_uses_debian_version_order():
    tracker = load_tracker()
    records = ("Package: example\nVersion: 9.9\n\n"
               "Package: example\nVersion: 1:1.0~rc1\n\n"
               "Package: example\nVersion: 1:1.0\n")
    assert tracker.apt_versions(records, ("example",)) == {"example": "1:1.0"}


def test_update_image_references(tmp_path):
    tracker = load_tracker()
    baseline = json.loads(tracker.BASELINE.read_text())
    assert "images" in baseline
    old = baseline["images"]["ubuntu:24.04"]
    new = "sha256:" + "e" * 64
    path = tmp_path / "config/upstream-versions.json"
    path.parent.mkdir()
    path.write_text(json.dumps(baseline))
    for name in ("Dockerfile", "script/ci/check.sh"):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f'ARG BASE_IMAGE="ubuntu:24.04@{old}"\n')
    tracker.update_images(tmp_path, {**baseline["images"], "ubuntu:24.04": new})
    assert json.loads(path.read_text())["images"]["ubuntu:24.04"] == new
    for name in ("Dockerfile", "script/ci/check.sh"):
        assert f"ubuntu:24.04@{new}" in (tmp_path / name).read_text()


def test_registry_inspection_uses_index(monkeypatch):
    tracker = load_tracker()
    index = "sha256:" + "a" * 64
    platform = "sha256:" + "b" * 64

    def inspect(*args):
        assert args == ("docker", "buildx", "imagetools", "inspect", "ubuntu:24.04")
        return f"Digest:    {index}\nManifests:\n  Name: ubuntu@{platform}\n"

    monkeypatch.setattr(tracker, "command", inspect)
    assert tracker.inspect_image("ubuntu:24.04") == index


def test_image_update_dry_run(monkeypatch, capsys):
    tracker = load_tracker()
    current = {"images": {"ros:jazzy": "sha256:" + "a" * 64}}
    observed = {"images": {"ros:jazzy": "sha256:" + "b" * 64}}
    updates = []
    monkeypatch.setattr(tracker, "read_current", lambda _: current)
    monkeypatch.setattr(tracker, "observe", lambda: observed)
    monkeypatch.setattr(tracker, "update_images", lambda root, pins: updates.append(pins))
    monkeypatch.setattr(tracker, "publish", lambda body: None)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "run", "--dry-run"])
    tracker.main()
    assert "| `ros:jazzy` |" in capsys.readouterr().out
    assert updates == []
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "run"])
    tracker.main()
    assert updates == [observed["images"]]


def test_jazzy_update_pairs_snapshot_with_digest(tmp_path, monkeypatch):
    tracker = load_tracker()
    old, new = ("sha256:" + c * 64 for c in "ab")
    path = tmp_path / tracker.image_pins.BASELINE
    path.parent.mkdir()
    path.write_text(json.dumps({"images": {"ros:jazzy": old}, "ros_apt_snapshot": {"jazzy": "2026-10-05"}}))
    source = tmp_path / "script/ci/ros/Dockerfile"
    source.parent.mkdir(parents=True)
    source.write_text(f"ARG ROS_IMAGE=ros:jazzy@{old}\nFROM ${{ROS_IMAGE}}\nARG ROS_APT_SNAPSHOT=2026-10-05\n")
    monkeypatch.setattr(tracker, "matching_snapshot", lambda digest: "2026-11-16", raising=False)
    tracker.update_images(tmp_path, {"ros:jazzy": new})
    assert json.loads(path.read_text())["ros_apt_snapshot"]["jazzy"] == "2026-11-16"
    assert "ARG ROS_APT_SNAPSHOT=2026-11-16" in source.read_text()
    assert new in source.read_text()


def test_snapshot_requires_exact_versions_including_rmw(monkeypatch):
    tracker = load_tracker()
    packages = ["rcl", "rclcpp", "rmw", "rmw-fastrtps-cpp"]
    installed = "".join(f"ros-jazzy-{name}\t1\n" for name in packages)
    index = "".join(f"Package: ros-jazzy-{name}\nVersion: 1\n\n" for name in packages)
    different = index.replace("fastrtps-cpp\nVersion: 1", "fastrtps-cpp\nVersion: 2")
    monkeypatch.setattr(tracker, "command", lambda *args: installed + "ros-jazzy-unused\t\n")
    monkeypatch.setattr(tracker, "download", lambda url: b'href="2026-10-05/" href="2026-11-16/"')
    monkeypatch.setattr(tracker, "snapshot_index", lambda date: different if date == "2026-11-16" else index)
    assert tracker.matching_snapshot("digest") == "2026-10-05"
    monkeypatch.setattr(tracker, "snapshot_index", lambda date: different)
    with pytest.raises(ValueError, match="No matching Jazzy"):
        tracker.matching_snapshot("digest")


def test_snapshot_rejects_substituted_index(monkeypatch):
    tracker = load_tracker()
    monkeypatch.setattr(tracker, "download", lambda url: b"substituted")
    monkeypatch.setattr(tracker, "command", lambda *args: "Label: jazzy/2026-11-16/ubuntu noble\n")
    with pytest.raises(ValueError, match="Invalid signed Jazzy index"):
        tracker.snapshot_index("2026-11-16")
