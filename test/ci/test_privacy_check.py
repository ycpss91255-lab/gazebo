import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[2] / "script/ci/privacy_check.py"


class PrivacyCheckTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name)
        self.git("init", "-q")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True)

    def track(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        self.git("add", "-f", name)

    def check(self):
        return subprocess.run(
            [sys.executable, str(CHECK)], cwd=self.repo, capture_output=True, text=True
        )

    def test_rejects_each_identifier(self):
        cases = [
            ("scratch", b"/tmp/" b"claude-1000/x"),
            ("home", b"/home/" b"zed/x"),
            ("image", b"zed/" b"gazebo-1234abcd:headless"),
            ("image", b"zed/" b"gazebo-1234abcd"),
            ("image", b"ghcr.io/zed/" b"gazebo:headless"),
            ("identity", b"USER=" b"zed"),
            ("identity", b"user :" b" zed (uid=1000)"),
            ("identity", b"group=" b"zed (gid=1000)"),
            ("identity", b"${USER_NAME} =" b" zed"),
            ("identity", b"--chown=" b"user:zed"),
            ("identity", b'chown ' b'"zed":"zed" /x'),
            ("identity", b"chown " b"zed:zed"),
            ("identity", b"chown -R " b"zed:zed"),
            ("identity", b'RUN chown "' b'zed:zed" /src'),
            ("identity", b"docker compose -p " b"zed-gz-wrap"),
            ("identity", b"docker run --name " b"zed-gz-wrap"),
            ("identity", b"docker run --name=" b"zed-gz-wrap"),
            ("identity", b"zed" b"-gazebo-1c44660b-viewer-gazebo-1c44660b"),
            ("image", b"[build]   image / tag  : " b"zed/gazebo_web_viewer"),
            ("identity", b"uid=1000(" b"zed)"),
            ("identity", b"gid=1000(" b"zed)"),
            ("identity", b'groupmod -n "' b'zed"'),
            ("identity", b"usermod -l " b"zed"),
            ("identity", b"echo '" b"zed" b" ALL=(ALL) NOPASSWD:ALL'"),
            ("identity", b"DOCKER_HUB_USER=" b"zed"),
            ("identity", b"hub=" b"zed"),
            ("identity", b"zed" b" 2560887 2560827 3 10:24 ? 00:00:00 sleep infinity"),
            ("email", b"zed@" b"private.invalid-example.org"),
        ]
        for category, content in cases:
            with self.subTest(content=content):
                self.track("fixture.log", content)
                result = self.check()
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(f"{category}: 1", result.stdout)
                self.assertIn("fixture.log:1", result.stdout)

    def test_accepts_public_images_and_fake_identities(self):
        self.track("fixture.log", b"""/home/user/x /home/alice/x /home/bob /home/runner
osrf/ros:jazzy ghcr.io/ycpss91255-lab/gazebo:latest local/gazebo-1234abcd
gzws/gazebo-109:headless gzws/gazebo-109:config-gen
USER=user user : user (uid=1000) --chown=user:1000
chown "user":"root" /x
chown -R 1000:1000 /x
RUN chown "root:user" /src
docker compose -p local-gz-wrap
docker run --name tester-gazebo-viewer-demo
local-gazebo-1c44660b-viewer-gazebo-1c44660b
[build]   image / tag  : local/gazebo_web_viewer
uid=1000(user) gid=1000(user)
groupmod -n "user" ubuntu
usermod -l user ubuntu
echo 'user ALL=(ALL) NOPASSWD:ALL'
DOCKER_HUB_USER=local hub=user
user 2560887 2560827 3 10:24 ? 00:00:00 sleep infinity
my/viewer:local docker.io/claude-verify/gzv:local
codex-r5sim-679669/gazebo:stream parity-rv-codex/gazebo_web_viewer:devel-test
alice@example.com bob@project.test
54975526+ycpss91255@users.noreply.github.com
https://github.com/org/repo/blob/main/Dockerfile#L3 ci/main.yaml:12
""")
        self.track(".base/fixture", b"/home/" b"zed")
        self.track("fixture.png", b"\x00\xffsafe")
        (self.repo / "untracked").write_bytes(b"/home/" b"zed")
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_rejects_printable_identifiers_in_binary_files(self):
        self.track("metadata.png", b"\x00\xff/home/" b"zed/x")
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("home: 1", result.stdout)
        self.assertIn("metadata.png:string 1", result.stdout)

    def test_fails_when_tracked_file_cannot_be_read(self):
        self.track("fixture.log", b"clean")
        (self.repo / "fixture.log").unlink()
        result = self.check()
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("fixture.log", result.stderr)
