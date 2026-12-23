# TEST.md

The repository has 25 Bats smoke tests and a Python unit suite.

## Build-time checks

Run `just docker build -t test`. The `devel-test` stage runs Hadolint,
ShellCheck and Bats. The 13 repository Bats specs in
`test/bats/smoke/shared/gazebo_env.bats` cover the entrypoint and shell,
Gazebo Harmonic, the gz-launch WebsocketServer plugin, the absence of ROS, and
the launcher’s configuration and validation. The image also runs base’s
shared and stage-specific specs. The twelve parity specs cover the detached
viewer hook, host configuration, environment precedence, checkout identity,
cache and bind sources, and operator volume coverage.

Use the same Python test command as the hosted unit job.

```bash
just docker run -t test -- bash script/ci/unit.sh
```

The runner checks collected cases against `test/ci/pytest-baseline.txt` and
distinct test functions against `test/ci/pytest-distinct-baseline.txt`.
Parameterized cases count once toward the distinct-function floor.

## WebSocket integration test

Run `bash script/ci/stream_smoke.sh` on a Linux host with Docker, Node.js
and npm. The script installs the locked probe dependencies, builds the stream
image, verifies the idle process list, then execs `gz-up stream` to start
the pendulum world on the host network with an ephemeral
non-default WebSocket port and an isolated Gazebo Transport partition.
To test a stream image you built locally, set `GZ_SMOKE_IMAGE` to the image
tag printed by `just docker build -t stream`.

The probe checks that Gazebo advertises the `pendulum` world and model, that
the model’s `arm` link moves by more than 1 mm across streamed pose samples,
and that the bytes fetched for the spawned URDF visual match the fixture
mesh. With the connection limit set to one, the first client can exchange
messages and the next receives close code 1008 with reason `max_connections`
if it sends first. The probe also verifies that an idle newcomer counts
toward the limit. The existing client receives the same close code on its
next message, then the newcomer can exchange messages.
The script removes its container on exit and prints container logs
on failure.

The `stream-smoke` CI job runs the same CPU-only integration test.
`ci-rollup` also requires the unit, build, attribution, and Round 2 integration jobs.

## PR demo recording

Record and attach the demo locally as part of the PR checklist. Run the
recorder from this repository with Docker and Python available on the
host. It can use the pinned FFmpeg container when FFmpeg or FFprobe is absent.

```bash
bash script/ci/record_demo.sh
```

The recorder builds the viewer from `../gazebo_web_viewer` by default. Set
`VIEWER_SRC` to use a different viewer checkout, or `VIEWER_IMAGE` to use a
built viewer runtime. Set `GZ_DEMO_IMAGE` to reuse a built Gazebo stream image. The recorder runs the pendulum world through the
WebSocket stream stage and captures the viewer in Playwright Chromium with
software WebGL. The viewer must reach scene-ready and render a nonblank canvas.
The camera stays fixed while the probe checks the arm poses received by the
viewer during capture.

To record the actual operator-launched stack, start the pendulum world
using the stream commands in the README and pass its ports to the recorder.

```bash
GZ_DEMO_SERVE_PORT="$serve_port" GZ_DEMO_WS_PORT="$ws_port" bash script/ci/record_demo.sh
```

The gitignored `.demo-artifacts/` directory receives `demo.mp4` and `demo.gif`.
Both outputs must contain distinct frames and run for 9–11 seconds. The MP4
is 640 pixels wide and limited to 9.5 MB. The GIF is encoded at 10 fps and
limited to 5 MB.

Attach the MP4 with GitHub CLI 2.99.0 or later. Use the command for the PR
you are opening or updating.

```bash
gh pr create --attach .demo-artifacts/demo.mp4
gh pr edit <pr-number> --attach .demo-artifacts/demo.mp4
```

To place the player in a particular section, save the PR body as
`.demo-artifacts/pr-body.md`, put `![Gazebo demo](./demo.mp4)` alone in a
paragraph, and pass `--body-file .demo-artifacts/pr-body.md` with the attachment.

## Integration gates

- `bash script/ci/headless_smoke.sh` starts an idle Gazebo container, runs
  a driver, verifies advancing time and clean SIGINT, and exercises
  camera_bot Python RGB. The separate `ros_drive.sh` checks joint states, displacement and camera logs.
  It also checks requested physics libraries and the native scene’s visibility and checks wall intersections from planar and tilted single-row GPU lidars.
- `bash script/ci/scene_recipe_smoke.sh` runs the public recipe in a repository
  root and a workspace with a checkout at `src/gazebo`.
- `bash script/ci/stream_visual_e2e.sh` opens the viewer in Chromium and
  requires changes in multiple canvas samples and Gazebo entity poses.
- `bash script/ci/ros_example.sh` builds and tests the Python and C++ Jazzy examples.
- `bash script/ci/uid_matrix.sh --no-gpu` checks account setup, workspace
  writes, and bind-mounted file ownership for three UID/GID pairs in the
  required `uid-matrix` job.
- The headless and visual jobs rerun their gates with `GZ_RUN=0`.
  `script/ci/expect_frozen_failure.sh` requires the clock or canvas assertion
  to fail. Each job is required by `ci-rollup`.

To record camera_bot, run `just docker run -t stream -d` and
`GZ_SCENE_STAGE=stream just run scene example/camera_bot.yaml`. With the active stack's viewer and WebSocket ports, set
`GZ_DEMO_TARGET=camera_bot`, `GZ_DEMO_SERVE_PORT`, and `GZ_DEMO_WS_PORT`
when invoking `bash script/ci/record_demo.sh`.

## Pendulum viewer frame rates

Start the stream and run the pendulum world using the README viewer flow.
Leave `GZ_VIEWER_IMAGE` unset to use the pinned viewer
`ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc3`.

The probe requires Node.js, Playwright Chromium, Xvfb and FFmpeg with
`x11grab` and `libx264`. Supply the viewer URL and its WebSocket URL using
the ports configured on the host.

```bash
node --test script/ci/measure_viewer_fps.test.mjs
mkdir -p .demo-artifacts
cp script/ci/stream_probe/package{,-lock}.json script/ci/measure_viewer_fps.mjs .demo-artifacts/
(
  cd .demo-artifacts
  npm ci --ignore-scripts
  npx playwright install chromium
  xvfb-run -a -s '-screen 0 800x600x24' node measure_viewer_fps.mjs \
    "http://127.0.0.1:$serve_port/" "ws://127.0.0.1:$ws_port/" pendulum-60fps.mp4
)
```

Set `VIEWER_GPU=1` to request hardware WebGL through ANGLE EGL. The probe
prints the detected renderer, animation callbacks per second and incoming
WebSocket messages per second over the same ten-second window. Pass `-` as
the final argument for a run without video capture.

## ROS example with [gazebo_ros_io v0.1.0-rc2](https://github.com/ycpss91255-lab/gazebo_ros_io/releases/tag/v0.1.0-rc2)

From the repository root on Linux, load the pins, pull the layer and sidecar with Docker, then run the example.

```bash
source script/ci/ros_io.sh
docker pull "$ROS_LAYER_IMAGE"
docker pull "$ROS_SIDECAR_IMAGE"
bash script/ci/ros_example.sh
```

The layer loads `gz_ros_io:plugin` before unpause. The sidecar reads the session manifest and generated mappings, including `/clock` and `/camera/image`. The runner tests both Jazzy packages with colcon, checks `/joint_states` and a 640×480 frame, and requires `/cmd_vel` to move the robot more than 0.05 m.
