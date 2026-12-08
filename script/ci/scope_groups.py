from fnmatch import fnmatchcase


GROUPS = (
    "unit", "bats", "headless-smoke", "stream-smoke", "stream-visual-e2e",
    "gui-runtime", "ros-example", "docs",
)

_DOCS = (
    "*.md", "*.rst", "doc/*", "*/doc/*", "LICENSE", "*/LICENSE",
    ".github/CODEOWNERS",
)

_PATH_RULES = (
    (("unit",), ("test/ci/*", "script/ci/unit.sh")),
    (("bats",), ("test/bats/*",)),
    (("unit", "headless-smoke"), ("script/ci/headless_smoke.sh", "script/ci/scene_recipe_smoke.sh")),
    (("headless-smoke",), ("test/integration/*",)),
    (("unit", "stream-smoke"), ("script/ci/stream_smoke.sh",)),
    (("unit", "stream-visual-e2e"), ("script/ci/record_pendulum.sh", "test/e2e/*")),
    (("stream-visual-e2e",), ("script/ci/stream_visual_e2e.sh",)),
    (("stream-smoke", "stream-visual-e2e"), ("script/ci/stream_probe/*",)),
    (("headless-smoke", "ros-example"), ("example/ros2/src/*",)),
    (("unit", "gui-runtime"), ("script/ci/gui_runtime.sh",)),
    (("gui-runtime",), ("test/gui/*",)),
    (("ros-example",), ("script/ci/ros_example.sh", "example/ros2/*")),
)


def classify(path):
    if any(fnmatchcase(path, pattern) for pattern in _DOCS):
        return {"docs"}
    for groups, patterns in _PATH_RULES:
        if any(fnmatchcase(path, pattern) for pattern in patterns):
            return set(groups)
    return set(GROUPS)
