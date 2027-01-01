# Gazebo parity with Isaac

Gazebo's runtime container owns simulation and WebSocket transport. The
driver starts the engine through exec and can consume native Gazebo
Transport messages. A separate Jazzy container runs the ROS bridge.
The viewer sidecar renders Gazebo's scene geometry and poses in the browser.

| Spec | Isaac capability | Status | Gazebo evidence or reason |
|---|---|---|---|
| 1.1 | Stage tree | Present | Dockerfile |
| 1.2 | Interactive devel stage | Present | Dockerfile devel |
| 1.3 | Idle GUI stage | Present | Dockerfile gui and test/ci/test_parity_stages.py |
| 1.4 | Idle headless stage | Present | Dockerfile headless and headless-smoke |
| 1.5 | Idle stream stage | Present | Dockerfile stream and stream-smoke |
| 1.6 | Test stage and tooling | Present | Dockerfile devel-test |
| 1.7 | Run/exec split | Present | doc/adr/0001-run-exec.md |
| 1.8 | Idle-compatible healthcheck | Present | Dockerfile HEALTHCHECK NONE |
| 1.9 | Lifecycle wrapper hooks | Present | script/hooks and test/bats/smoke/devel-test/parity_r1.bats |
| 1.10 | Scene recipe | Present | script/local/run/justfile.run |
| 2.1 | Host settings | Present | config/host.yaml.example |
| 2.2 | Settings resolver | Present | script/host_yaml.sh |
| 2.3 | Settings for exec workload | Present | script/hooks/post/run.sh and script/gz-up.sh |
| 2.4 | No-driver stream | Present | script/gz-up.sh stream |
| 2.5 | Bundled viewer | Present | doc/adr/0002-viewer-image.md |
| 2.6 | Viewer lifecycle | Present | script/viewer_lifecycle.sh and parity_r1.bats. Only the sidecar name differs. Gazebo uses `-viewer` where Isaac uses `-owv`, before any project suffix. |
| 2.7 | Scene-only or UI selection | N/A | The browser owns viewer UI |
| 2.8 | Physics engine selection | Present | script/host_yaml.sh, native library verification at boot in script/gz-up.sh, test/integration/physics_engine.sh |
| 2.9 | Stream auth and limits | Present | config/gazebo/websocket.gzlaunch.tmpl |
| 3.1 | Importable driver framework | Present | framework/gz_devkit and test_engine_free_import |
| 3.2 | Driver lifecycle | Present | framework/gz_devkit/driver.py and test_lifecycle_exception_and_signal |
| 3.3 | Default driver | Present | DefaultWorldDriver |
| 3.4 | Scene entry point | Present | framework/gz_devkit/run_scene.py and test_load_single_driver_and_prefer_world |
| 3.5 | Declarative scene assembly | Present | framework/gz_devkit/scene.py, test_scene_expands_and_resolves and test/ci/test_scene_environment.py. Robot/object visibility, sun intensity, diffuse color and direction, ground size or local SDF model (`usd_path`), light and ground visibility. N/A for `labels`, `taxonomy`, USD `scales`, `angle`/`angles` (sun angular diameter) because SDF has no equivalent. SDF lacks USD variant sets, so Gazebo rejects truthy `variant` values. Select the desired asset through `model`. |
| 3.6 | Asset-discovered sensors | Present | framework/gz_devkit/sensors.py and test/integration/camera_output_driver.py |
| 3.7 | Python output hub | Present | framework/gz_devkit/output.py and test_output_registration_and_plugin |
| 3.8 | ROS IO plugin | Present | gazebo_ros_io (gz_ros_io:plugin) and script/ci/ros_drive.sh |
| 3.9 | Extra engine arguments | Present | script/gz-up.sh GZ_SIM_EXTRA_ARGS |
| 3.10 | Livestream stage selection | Present | script/exec_scene.sh reads `GZ_SCENE_STAGE` and defaults to `headless`. |
| 3.11 | USD prim inspection and drives | N/A | Imported SDF assets and engine-native systems define drive gains |
| 3.12 | Asset conversion | N/A | External unified conversion layer owns conversion |
| 4.1 | Model mounts | Present | setup.gazebo_sample.toml |
| 4.2 | Bind-source check | Present | script/hooks/pre/run.sh |
| 4.3 | Local cache directories | Present | script/init_gazebo_dirs.sh |
| 4.4 | Container user | Present | Dockerfile devel user |
| 4.5 | Permissions reference | Present | README.md Container permissions |
| 4.6 | Per-checkout identity | Present | script/checkout_identity.sh |
| 4.7 | EULA, privacy and hardware encoding | N/A | Gazebo has no vendor EULA or encoded video in its WebGL architecture |
| 4.8 | Single-client WebRTC | N/A | Gazebo uses multi-client WebSocket delivery |
| 4.9 | Kit media shared memory | N/A | Isaac sets a 16 GiB limit for the Kit media pipeline. Gazebo leaves `shm_size` empty in setup.toml. With an explicit `ipc=host` override, .base/dist/script/docker/lib/compose_emit.sh omits even a configured size. |
| 5.1 | ROS example packages | Present | example/ros2, script/ci/ros_drive.sh and the ros-example job |
| 5.2 | Standalone smoke | Present | script/ci/headless_smoke.sh and script/ci/stream_smoke.sh |
| 6.1 | Layer smoke Bats | Present | test/bats/smoke |
| 6.2 | pytest tooling | Present | Dockerfile devel-test and script/ci/unit.sh |
| 6.3 | Framework unit tests | Present | test/ci and script/ci/unit.sh enforce separate floors for collected cases and distinct test functions |
| 6.4 | Simulator integration | Present | script/ci/headless_smoke.sh |
| 6.5 | Stream visual e2e | Present | script/ci/stream_visual_e2e.sh |
| 6.6 | CI and required check | Present | .github/workflows/main.yaml |
| 6.7 | Headless smoke | Present | script/ci/headless_smoke.sh |
| 6.8 | Base version monitor | Present | .github/workflows/base-version-monitor.yaml |
| 6.9 | Forced GPU for devel-test | N/A | Gazebo runs headless physics on the CPU, so devel-test inherits `gpu_mode = "auto"` from setup.toml. Isaac Sim sets it to `"force"` for GPU tests. |
| 6.10 | Upstream test suite | N/A | Dockerfile installs gz-sim 8.16.0 via apt (`libgz-sim8` and `gz-sim8-cli`). These binaries omit the upstream test suite, so CI has no job for it. |
| 7.1 | Localized READMEs | Present | test/ci/test_readme_headings.py |
| 7.2 | Test guide, changelog, architecture, ADRs | Present | doc/test/TEST.md, doc/changelog, [Architecture](ARCHITECTURE.md), doc/adr |

## ROS example with [gazebo_ros_io v0.1.0-rc2](https://github.com/ycpss91255-lab/gazebo_ros_io/releases/tag/v0.1.0-rc2)

From the repository root on Linux, load the pins, pull the layer and sidecar with Docker, then run the example.

```bash
source script/ci/ros_io.sh
docker pull "$ROS_LAYER_IMAGE"
docker pull "$ROS_SIDECAR_IMAGE"
bash script/ci/ros_example.sh
```

The layer loads `gz_ros_io:plugin` before unpause. The sidecar reads the session manifest and generated mappings, including `/clock` and `/camera/image`. The runner tests both Jazzy packages with colcon, checks `/joint_states` and a 640×480 frame, and requires `/cmd_vel` to move the robot more than 0.05 m.
