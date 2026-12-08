import gzip
import json
import subprocess
import sys
from pathlib import Path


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
    observed = tracker.observe()
    snapshot = {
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
