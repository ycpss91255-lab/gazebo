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
    (("headless-smoke",), (
        "script/ci/headless_smoke.sh", "script/ci/scene_recipe_smoke.sh", "test/integration/*",
    )),
    (("stream-smoke",), ("script/ci/stream_smoke.sh",)),
    (("stream-visual-e2e",), ("script/ci/stream_visual_e2e.sh", "script/ci/record_pendulum.sh", "test/e2e/*")),
    (("stream-smoke", "stream-visual-e2e"), ("script/ci/stream_probe/*",)),
    (("headless-smoke", "ros-example"), ("example/ros2/src/*",)),
    (("gui-runtime",), ("script/ci/gui_runtime.sh", "test/gui/*")),
    (("ros-example",), ("script/ci/ros_example.sh", "example/ros2/*")),
)


def classify(path):
    if any(fnmatchcase(path, pattern) for pattern in _DOCS):
        return {"docs"}
    for groups, patterns in _PATH_RULES:
        if any(fnmatchcase(path, pattern) for pattern in patterns):
            return set(groups)
    return set(GROUPS)
