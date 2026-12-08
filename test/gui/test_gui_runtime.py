import os
from pathlib import Path
import subprocess
import time

from PIL import Image


FIXTURES = Path(__file__).resolve().parent
WORLD = FIXTURES.parents[1] / "example/worlds/pendulum.sdf"
SURVIVAL_SECONDS = 5


def scene_pixels(screenshot):
    with Image.open(screenshot) as image:
        width, height = image.size
        pixels = image.convert("RGB").crop((width // 5, height // 5, 4 * width // 5, 4 * height // 5))
        colors = pixels.getcolors(maxcolors=pixels.width * pixels.height)
    blue = sum(count for count, (r, g, b) in colors if b > r + 30 and b > g + 20)
    orange = sum(count for count, (r, g, b) in colors if r > g + 35 and g > b + 15)
    return blue, orange


def capture_scene(output, server, gui):
    deadline = time.monotonic() + 60
    blue = orange = 0
    while time.monotonic() < deadline:
        assert server.poll() is None, f"Gazebo server exited with {server.returncode}"
        assert gui.poll() is None, f"Gazebo GUI exited with {gui.returncode}"
        windows = subprocess.run(
            ["xdotool", "search", "--onlyvisible", "--name", "^Gazebo"],
            capture_output=True, text=True, timeout=5,
        )
        for window in reversed(windows.stdout.split()):
            capture = subprocess.run(
                ["import", "-window", window, str(output)], check=False, timeout=10,
            )
            if capture.returncode == 0:
                blue, orange = scene_pixels(output)
                if blue >= 30 and orange >= 30:
                    return blue, orange
        time.sleep(1)
    raise AssertionError(f"Gazebo GUI did not render the pendulum (blue={blue}, orange={orange})")


def test_gui_renders_pendulum():
    extensions = subprocess.check_output(["xdpyinfo", "-queryExtensions"], text=True, timeout=10)
    assert "GLX" in extensions.split(), "Xvfb must advertise GLX"
    output = Path(os.environ["GUI_TEST_ARTIFACTS"])
    with (
        (output / "gazebo-server.log").open("w") as server_log,
        (output / "gazebo-gui.log").open("w") as gui_log,
    ):
        server = subprocess.Popen(["gz", "sim", "-s", "-v", "4", str(WORLD)], stdout=server_log, stderr=subprocess.STDOUT)
        try:
            gui = subprocess.Popen(
                ["gz", "sim", "-g", "-v", "4", "--gui-config", str(FIXTURES / "pendulum.config")],
                stdout=gui_log, stderr=subprocess.STDOUT,
            )
            try:
                screenshot = output / "gazebo-gui.png"
                capture_scene(screenshot, server, gui)
                time.sleep(SURVIVAL_SECONDS)
                blue, orange = capture_scene(screenshot, server, gui)
                assert gui.poll() is None, f"Gazebo GUI exited with {gui.returncode}"
                print(f"Gazebo GUI survived {SURVIVAL_SECONDS}s after its first rendered frame; blue={blue}, orange={orange}")
            finally:
                gui.terminate()
        finally:
            server.terminate()
