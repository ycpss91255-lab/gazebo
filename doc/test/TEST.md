# TEST.md

Smoke tests: **12 tests** total.

## Build-time checks

Run `just docker build -t test`. The `devel-test` stage runs Hadolint,
ShellCheck and Bats. The 12 repository Bats specs in
`test/bats/smoke/shared/gazebo_env.bats` cover the entrypoint and shell,
Gazebo Harmonic, the gz-launch WebsocketServer plugin, the ROS bridge, and
the launcher’s configuration and validation. The image also runs base’s
shared and stage-specific specs.

## WebSocket integration test

Run `bash script/ci/stream_smoke.sh` on a Linux host with Docker, Node.js
and npm. The script installs the locked probe dependencies, builds the stream
image, and starts the pendulum world on the host network with an ephemeral
non-default WebSocket port and an isolated Gazebo Transport partition.
To test a stream image you built locally, set `GZ_SMOKE_IMAGE` to the image
tag printed by `just docker build -t stream`.

The probe checks that Gazebo advertises the `pendulum` world and model, that
the model’s `arm` link moves by more than 1 mm across streamed pose samples,
and that the bytes fetched for the spawned URDF visual match the fixture
mesh. The script removes its container on exit and prints container logs
on failure.

The `stream-smoke` CI job runs the same CPU-only integration test.
`ci-rollup` requires it, the build worker, and commit attribution to succeed.

## PR demo recording

Run the recorder from this repository with Docker and Node.js available on the
host. It can use the pinned FFmpeg container when FFmpeg or FFprobe is absent.

```bash
VIEWER_SRC=../gazebo_web_viewer bash script/ci/record_demo.sh
```

Set `VIEWER_IMAGE` to reuse a built viewer runtime and `GZ_DEMO_IMAGE` to reuse
a built Gazebo stream image. The recorder runs the pendulum world through the
WebSocket stream stage and captures the viewer in Playwright Chromium with
software WebGL. The viewer must reach scene-ready and render a nonblank canvas.
The camera stays fixed while the probe checks the arm poses received by the
viewer during capture.

The gitignored `.demo-artifacts/` directory receives `demo.mp4` and `demo.gif`.
Both outputs must contain distinct frames and run for 9–11 seconds. The MP4
is 640 pixels wide and limited to 9.5 MB. The GIF is encoded at 10 fps and
limited to 5 MB.

CI uploads both files and attaches the MP4 to one marked comment on each
same-repository PR. The blocking `ci-rollup` requires a successful recording
and attachment on PRs. Fork PRs skip the write-capable job and therefore
cannot pass the PR rollup without a same-repository branch. See
[organization setup](../ORG_SETUP.md#pr-demo-video) for viewer and token setup.
