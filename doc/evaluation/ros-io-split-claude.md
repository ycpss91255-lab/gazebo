# R19 evaluation: should Gazebo split its ROS I/O into `gazebo_ros_io`? (claude)

Measured first at [2c474e8](https://github.com/ycpss91255-lab/gazebo/tree/2c474e8d9e441130d89fc3594db6c89cd23db82d),
then re-checked at current main [958cb50](https://github.com/ycpss91255-lab/gazebo/tree/958cb50074eb68fd56893253734575d8aa52d74a) (after
#45 GUI runtime test, #58 default network isolation, #56 and #57). Line numbers below refer to 958cb50.
Image sizes, the two-container bridge runs and the joint-mode runs are from 2c474e8. The re-check at 958cb50
covered: the ROS-free build of all three CI targets, the headless, stream and unit suites, the real
`gui_runtime.sh`, and the `run_scene.sh` identity gate. See [Re-check on main](#re-check-on-main-958cb50).
The branch was then rebased onto b3e00db. That commit adds only #63 (the `release-tag` job and
`test/ci/test_workflow.py`), with no ROS code, so the re-check was not repeated.
Contract reference: [isaac_ros_io @ b2b5e8f](https://github.com/ycpss91255-lab/isaac_ros_io/tree/b2b5e8f2d0d4242f0fbe5de233c1e61f48242573)
and its target list [isaac_ros_io#3](https://github.com/ycpss91255-lab/isaac_ros_io/issues/3).
Runtime host `core.cyc-nuc-001` (8 cores, 30 GiB, Docker 29.1.3). It was shared with other jobs, and the
load average reached 27 during the first build. Image sizes and library versions are in
[images-and-versions.log](evidence/ros-io-split-claude/logs/images-and-versions.log). All evidence is under
[`evidence/ros-io-split-claude/`](evidence/ros-io-split-claude/). Every number below comes from a log in
that directory.

## Question

Isaac keeps the simulator ROS-free and puts all ROS 2 I/O into `isaac_ros_io`, attached through
`ISAAC_IO_PLUGIN`. This repo instead builds on `osrf/ros:jazzy-desktop-full` and keeps
`framework/gz_devkit/ros_bridge.py` behind `GZ_IO_PLUGIN`. That module writes a `parameter_bridge` YAML
and spawns `ros2 run ros_gz_bridge`. The question is whether Gazebo needs its own `gazebo_ros_io` repo,
or whether native gz-transport plus the official `ros_gz_bridge` is the better Isaac equivalent.

## What was built and run

| Image | Base | How | Build (wall) | Disk | Content (compressed) |
|---|---|---|---|---|---|
| `gazebo:ros` (current) | `osrf/ros:jazzy-desktop-full` (already on host) | repo `Dockerfile`, `--target stream --no-cache` | 137 s | 6.72 GB | 1,506 MB |
| `gazebo:rosfree` | `ubuntu:24.04` | [`Dockerfile.rosfree.diff`](evidence/ros-io-split-claude/Dockerfile.rosfree.diff) applied to the repo `Dockerfile`, same target and flags | 1,539 s (run 1), 678 s (run 2) | 3.10 GB | 688 MB |
| `bridge:jazzy` (sidecar) | `ros:jazzy-ros-base` | [5-line Dockerfile](evidence/ros-io-split-claude/bridge-image/Dockerfile): `ros-jazzy-ros-gz-bridge` + `ros2topic` | 75 s | 1.59 GB | 360 MB |

The ROS-free diff is the whole change. It swaps the base image, drops the colcon, rosdep and vcstool tools,
adds the packages.osrfoundation.org apt source, and installs `gz-harmonic g++ libprotobuf-dev` instead of
`ros-jazzy-ros-gz ros-jazzy-gz-launch-vendor`. Every other stage is byte-identical, including the
`websocket_schema.cc` LD_PRELOAD shim, `gz-up`, and the entrypoint.

Build time is dominated by downloads and needs context
([build summaries](evidence/ros-io-split-claude/logs/), [cold download](evidence/ros-io-split-claude/logs/coldpull.log)):

- **ROS-free, run 1.** The 400 MB Gazebo apt step took 1,065 s. About 920 s of that was download at
  0.4 MB/s, and roughly 70 s was unpack and configure. Run 2 took 550 s for the same step: 447 s of
  download at 0.9 MB/s, then about 67 s of install. Total apt download is about 520 MB, and the
  `ubuntu:24.04` base is a further 30 MB (cold registry download 35 s).
- **Current ROS image.** The 137 s assumes the 1.42 GB compressed `osrf/ros:jazzy-desktop-full` base is
  already local. A cold registry download of that base alone (skopeo, download only, no extraction) took
  761 s on the same host. On top of that it fetches about 50 MB of apt packages.
- **Net comparison.** From cold, both paths take roughly 12–25 min on this network. The ROS-free path
  moves about 2.7x fewer bytes (0.55 GB vs 1.47 GB). With a warm base the ROS path is faster, because the
  big layer is shared and cached.

Package footprint ([package-footprint.log](evidence/ros-io-split-claude/logs/package-footprint.log)):

| Image | dpkg total | `-dev` packages | gz/sdformat packages | ROS debs |
|---|---|---|---|---|
| ROS-free | 2,152 MiB (921 debs) | 200 debs, 691 MiB | 138 MiB | 0 |
| current ROS | 4,558 MiB (1,721 debs) | 338 debs, 1,077 MiB | 178 MiB | 348 |
| bridge sidecar | 1,019 MiB | 43 debs, 202 MiB | 19 MiB | 213 |

`gz-harmonic` is a metapackage that also pulls in the `-dev` packages (691 MiB). A runtime-only package
list would be smaller still. That was **not** measured here, so this document claims no smaller number.

Versions in play ([headless-*.log](evidence/ros-io-split-claude/logs/)):

| Component | ROS-free sim (packages.osrfoundation.org) | current ROS image (vendor) | bridge sidecar (vendor) |
|---|---|---|---|
| gz-sim | 8.16.0 | 8.11.0 | — |
| gz-launch | 7.1.2 | 7.1.2 | — |
| gz-transport | 13.7.1 | 13.5.0 | 13.6.0 |
| gz-msgs | 10.4.0 | 10.3.2 | 10.4.0 |
| ros_gz_bridge | — | 1.0.22 | 1.0.25 |

The current image runs gz-sim 8.11.0, five minor releases behind upstream 8.16.0. Most of that gap is
the stale `osrf/ros:jazzy-desktop-full` snapshot: `apt-cache policy` in that base offers
`ros-jazzy-gz-sim-vendor` 0.0.13, whose package contains gz-sim 8.15.0. An `apt-get upgrade` would
therefore close all but one minor release. What remains is release cadence: the ROS vendor packages
follow upstream Harmonic with a lag, and packages.osrfoundation.org does not.

The split test below is the proof of cross-build wire compatibility: an osrfoundation gz-transport
13.7.1 server talked to a vendor 13.6.0 bridge. ROS documents the vendor packages as the supported
Jazzy pairing and warns against installing them alongside packages.osrfoundation.org Harmonic in one
environment ([ros_installation](https://gazebosim.org/docs/harmonic/ros_installation/)). A sidecar
container keeps the two builds apart, which is exactly that layout.

Upstream references: the Harmonic Ubuntu install steps used by the diff are from
[install_ubuntu](https://gazebosim.org/docs/harmonic/install_ubuntu/), and the WebsocketServer plugin
that `gz-harmonic` ships through gz-launch 7 is documented at
[gz-launch](https://github.com/gazebosim/gz-launch).

## Does everything we have still work without ROS?

All of the following ran on `core.cyc-nuc-001`, the same way on both images, at 2c474e8. Only
`--target stream` was built ROS-free at 2c474e8. The `gui` and `headless` targets are both `FROM devel`
plus a few lines, so the risk there was low, but they were untested until the re-check below built and
ran both.

| Check | Script | ROS-free | Current ROS |
|---|---|---|---|
| No ROS present | [headless_suite.sh](evidence/ros-io-split-claude/scripts/headless_suite.sh) | no `/opt/ros`, 0 `ros-*` debs, `rclpy` absent | 348 `ros-*` debs[^facts] |
| Headless scene: `/clock` advances, driver exits 0 on SIGINT | same | pass | pass |
| `test/integration/physics_engine.sh`: missing engine rejected (launcher + driver); dartsim verified | same | pass | pass |
| Visibility driver | same | pass | pass |
| RGB camera driver (640x480 uint8, nonconstant, `rclpy` not imported) | same | pass | pass |
| Planar + tilted GPU lidar driver (32 XYZ points on the wall) | same | pass | pass[^glibc] |
| gz-launch WebsocketServer + `script/ci/stream_probe/probe.mjs`: URDF spawn, mesh asset fetch, pendulum motion, `max_connections` 1008 | [stream_suite.sh](evidence/ros-io-split-claude/scripts/stream_suite.sh) | pass (arm moved 0.0143 m, 70 mesh bytes) | pass |
| Real viewer in Chromium (`gazebo_web_viewer:0.1.0-rc2` + `record_pendulum.sh`, visual-only) | repo script, labels changed | pass: canvas variance 493, 5 changed samples, pendulum moved 0.906 m across 798 poses | pass: 430, 5, 0.964 m, 799 poses |
| Python unit suite `script/ci/unit.sh` | [unit_suite.sh](evidence/ros-io-split-claude/scripts/unit_suite.sh) | 151 passed, 2 skipped | 151 passed, 2 skipped |
| `devel-test` stage: shellcheck, hadolint, bats | `docker build --target devel-test` | lint passes; bats 63/66 | not rerun here (the CI `unit` job on main builds this stage) |

[^facts]: The facts probe runs before ROS is sourced, so `headless-ros.log` also prints
`ros2: not on PATH` and `rclpy` missing for the ROS image. Both are present there after
`source /opt/ros/jazzy/setup.bash`; only the `ros-*` package count is meaningful in that column.

[^glibc]: On the ROS image the lidar run printed `Fatal glibc error: tpp.c:86 (__pthread_tpp_change_priority)`
at shutdown but still exited 0. The ROS-free image did not show this.

What breaks, and what each break costs. The list comes from
`git grep -nE '\bros2\b|ros_gz|rclpy|/opt/ros|ROS_(DISTRO|DOMAIN_ID|AUTOMATIC)'` over the whole tree at
958cb50, excluding `doc/`, `.base/` and Markdown (104 hits, all in
[ros-grep-main.log](evidence/ros-io-split-claude/logs/ros-grep-main.log)). Every hit is in one of the
items below:

- **Runtime code in the image**
  - **`script/run_scene.sh:7` sources ROS unconditionally.** On the ROS-free image it fails with
    `/opt/ros/jazzy/setup.bash: No such file or directory`, exit 1
    ([2c474e8 log](evidence/ros-io-split-claude/logs/run_scene-unpatched-rosfree.log),
    [958cb50 log](evidence/ros-io-split-claude/logs/recheck-main.log)). A one-line guard
    ([`run_scene.sh.diff`](evidence/ros-io-split-claude/run_scene.sh.diff), regenerated against 958cb50)
    fixes it, using the pattern `gz-up.sh` already uses in `_source_ros` (lines 61–68).
  - **`script/gz-up.sh:251-257` `_start_bridge` runs `ros2 run ros_gz_bridge parameter_bridge`** whenever
    `GZ_BRIDGE_CONFIG` is set. This is ROS code in the sim's process supervisor. On a ROS-free image it
    can only fail. The bridge PID joins `PIDS`, and `_supervise` (line 263) runs `wait -n`, so a
    `ros2: command not found` exit would most likely stop the whole sim. That is from reading the code;
    it was not run. The bridge moves to the sidecar, which runs `parameter_bridge` itself on the same
    YAML. `example/ros_gz_bridge/clock.yaml`, the sample `GZ_BRIDGE_CONFIG`, moves with it. The
    `_source_ros` error text at line 68 (`ros-${ROS_DISTRO}-gz-*-vendor`) also needs rewording.
  - **`framework/gz_devkit/ros_bridge.py`** is the reference `GZ_IO_PLUGIN`. `start_bridge()` (line 23)
    spawns `ros2 run ros_gz_bridge parameter_bridge`. `driver.py:145-148` also calls it whenever
    `GZ_BRIDGE_CONFIG` is set and no plugin is given. It is opt-in, and its YAML-writing `setup()` is pure
    Python and ran unchanged in the ROS-free sim (split test below). The `ros2` spawn and the
    `driver.py` fallback move to `gazebo_ros_io` (migration step 2).
  - **ROS-named identity gate (from #58).** `script/run_scene.sh:4-5` and `gz-up.sh` `main()` (lines
    286–293) call `gazebo_require_network_identity` from `script/network_identity.sh`. It refuses to start
    unless `ROS_DOMAIN_ID` (0–232) and `ROS_AUTOMATIC_DISCOVERY_RANGE` are set. A ROS-free sim therefore
    still demands two ROS variables. Measured: with neither set, the ROS-free image stops with
    `set ROS_DOMAIN_ID (0–232) in .env.local`, exit 1 ([log](evidence/ros-io-split-claude/logs/recheck-main.log)).
    No package is needed, so this is an env-contract decision. Either keep the variables (harmless, and the
    sidecar shares the same `.env.local`), or require only `GZ_PARTITION` in the sim and let
    `gazebo_ros_io` check the ROS pair.
- **Tests**
  - **`test/bats/smoke/shared/gazebo_env.bats`: three assertions use ROS paths**
    ([summary](evidence/ros-io-split-claude/logs/devel-test-rosfree.summary.log)):
    - `gz sim is Gazebo Harmonic` and `gz-launch WebsocketServer plugin is installed` source
      `/opt/ros/$ROS_DISTRO` (line 26) and look under `gz_launch_vendor` (line 38). They need the path
      `/usr/lib/x86_64-linux-gnu/gz-launch-7/plugins/`.
    - `ros_gz_bridge is installed` (line 42) moves to the ROS side.
  - **`test/ci/test_parity_r3.py:152-155`** asserts that `headless_smoke.sh` contains
    `ros2 topic echo /joint_states sensor_msgs/msg/JointState --once`. Removing the ROS half of
    `headless_smoke.sh` breaks this unit test. The two must move to `gazebo_ros_io` together.
  - **Env-contract tests from #58.** `test/ci/test_container_isolation.py` (lines 43, 139–170) and
    `parity_r1.bats` (lines 120–121, in `test/bats/smoke/devel-test/`) assert that `ROS_DOMAIN_ID` is reserved and written to
    `.env.local` by `script/checkout_identity.sh`. `test_parity_r3.py:168-169`, `parity_r1.bats` lines 151–152, `record_pendulum.sh:6,65`
    and `stream_smoke.sh:8,33` only pass these variables into containers. None of this is a package
    dependency. `test_container_isolation.py` passed on the ROS-free image at 958cb50 (the unit suite
    runs it, below). `parity_r1.bats` runs in the `devel-test` stage, which was not rebuilt at 958cb50,
    so it is unverified there. All of these change only if the identity gate above changes.
- **CI scripts**
  - **`script/ci/headless_smoke.sh`.** Line 23 sources ROS in its `gz()` wrapper, and lines 69–77 are the
    ROS drive half (`ros2 topic echo /joint_states`, `ros2 topic pub /cmd_vel`).
  - **`script/ci/stream_smoke.sh:54,71`.** Two unguarded `source "/opt/ros/${ROS_DISTRO}/setup.bash"`.
  - **`script/ci/gui_runtime.sh:33`** (from #45) wraps the GUI pytest in an unguarded
    `source "/opt/ros/${ROS_DISTRO}/setup.bash"`. Measured below with the real script.
  - **`script/ci/network_isolation.sh`** (from #58, a step in the `headless-smoke` job). Lines 39–41 run
    `ros2 topic pub`, and the probe at lines 49–90 is an `rclpy` node. The script checks ROS-domain and
    gz-partition isolation in one probe. The gz-partition half stays in the sim repo as a gz-only probe,
    and the ROS-domain half moves.
  - **`script/ci/ros_example.sh` and `example/ros2/`** are ROS-only. `test/ci/test_readme_headings.py:13,22`
    checks the `example/ros2` READMEs and moves with them.
- **Already guarded, or comments only:** `config/shell/bashrc.d/50-ros-gazebo.sh:4-6` sources ROS only if
  it exists. `script/entrypoint.sh:39-43` is a comment block. In the `Dockerfile`, lines 393–394 are the
  apt lines the diff replaces, and lines 220–221, 386 and 860–948 are comments. `test_driver.py:13` and
  `camera_output_driver.py:32` assert that `rclpy` is *not* imported, so they keep passing.

### Re-check on main (958cb50)

The branch was rebased onto 958cb50, so the ROS-free path was re-run there. `Dockerfile.rosfree.diff`
applies to 958cb50 unchanged. Unless noted, runs set `ROS_DOMAIN_ID=7` and
`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` because the #58 identity gate requires them (suites take them
through `R19_EXTRA_ENV`).

| Check | ROS-free result at 958cb50 | Log |
|---|---|---|
| Build `--target stream`, `headless`, `gui` from `Dockerfile.rosfree` | all rc 0. The cache was warm from the 2c474e8 build, so only the layers after the Gazebo apt step rebuilt (37 s, 2 s, 1 s) | [build-main-targets.summary.log](evidence/ros-io-split-claude/logs/build-main-targets.summary.log) |
| `run_scene.sh` unpatched, no identity env | `set ROS_DOMAIN_ID (0–232) in .env.local`, exit 1 | [recheck-main.log](evidence/ros-io-split-claude/logs/recheck-main.log) |
| `run_scene.sh` unpatched, identity env set | `/opt/ros/jazzy/setup.bash: No such file or directory`, exit 1 | same |
| `run_scene.sh` with the guard, identity env set | visibility driver passes, exit 0 | same |
| [headless_suite.sh](evidence/ros-io-split-claude/scripts/headless_suite.sh) on the `headless` target | clock advances, SIGINT exit 0, physics engine, visibility, camera, lidar all rc 0 | [headless-main.log](evidence/ros-io-split-claude/logs/headless-main.log) |
| [stream_suite.sh](evidence/ros-io-split-claude/scripts/stream_suite.sh) on the `stream` target (via `gz-up stream`) | probe rc 0: arm moved 0.0450 m, 70 mesh bytes, `max_connections` 1008 | [stream-main.log](evidence/ros-io-split-claude/logs/stream-main.log) |
| [unit_suite.sh](evidence/ros-io-split-claude/scripts/unit_suite.sh) (`unit.sh`, includes #58's `test_container_isolation.py`) | 197 passed, 2 skipped; the ROS `headless` image built at 958cb50 gives the same 197/2 | [unit-main.log](evidence/ros-io-split-claude/logs/unit-main.log), [unit-ros-main.log](evidence/ros-io-split-claude/logs/unit-ros-main.log) |
| Real `script/ci/gui_runtime.sh` (`gui` target + `test/gui`, Xvfb), unmodified script | the ROS-free `gui` image built from cold in this run (1,047 s, mostly the Gazebo apt download from archive.ubuntu.com), then `bash: line 1: /opt/ros//setup.bash: No such file or directory`, rc 1. The script sets no identity env, so none was set | [gui-runtime-main.log](evidence/ros-io-split-claude/logs/gui-runtime-main.log) |
| Same, with the ROS source at line 33 guarded ([`gui_runtime.sh.diff`](evidence/ros-io-split-claude/gui_runtime.sh.diff); the `--label` lines only tag the throwaway images) | `Gazebo GUI survived 5s after its first rendered frame; blue=422, orange=466`, `1 passed`, rc 0 | same |

Image sizes at 958cb50 before removal: ROS-free `stream`, `headless` and `gui` 3.1 GB each, ROS `headless`
6.72 GB (same as at 2c474e8).

## Isaac parity: what the stock bridge covers

`isaac_ros_io` owns `/clock`, `/joint_states` (sim-time stamps), `/joint_command` (each joint interpreted by
its USD DriveAPI mode: stiffness > 0 means position, otherwise damping > 0 means velocity, otherwise
effort), camera `Image` + `CameraInfo`, lidar `LaserScan` or `PointCloud2`, and IMU
([isaac_ros_io#3](https://github.com/ycpss91255-lab/isaac_ros_io/issues/3)). The seed at b2b5e8f has a
single entry, `setup_ros2_io(stage, scene)` (`seed/ros_io.py:363`). The plugin form is still a proposal:
[isaac_ros_io#6](https://github.com/ycpss91255-lab/isaac_ros_io/issues/6) proposes a root `plugin.toml`
with `entry = "isaac_ros_io:attach"`, and the hook that calls it is
[isaac#423](https://github.com/ycpss91255-lab/isaac/issues/423): `ISAAC_IO_PLUGIN=module:function`, called
once before play as `function(stage, robot_prim, config)`.

The two-container layout was measured with [split_suite.sh](evidence/ros-io-split-claude/scripts/split_suite.sh)
and [sensors_suite.sh](evidence/ros-io-split-claude/scripts/sensors_suite.sh):

- The **ROS-free sim** container runs `example/camera_bot.yaml` through the repo driver, with
  `GZ_IO_PLUGIN` pointed at [`r19_dump.py`](evidence/ros-io-split-claude/scripts/r19_dump.py). That plugin
  calls the unchanged `gz_devkit.ros_bridge.setup()`, but copies the generated YAML to a shared volume
  instead of spawning `ros2`.
- A **separate `bridge:jazzy` container** runs `parameter_bridge` on that YAML plus
  [extra entries](evidence/ros-io-split-claude/scripts/extra-bridge.yaml).

Both share `GZ_PARTITION` and the host network.

| Contract item | Stock path | Result over the container boundary |
|---|---|---|
| `/clock` | `rosgraph_msgs/Clock` ← `gz.msgs.Clock` | received; 942 Hz wall time ([sensors log](evidence/ros-io-split-claude/logs/sensors-rosfree.log)), i.e. about every physics step |
| `/joint_states` | `JointState` ← `gz.msgs.Model` from `JointStatePublisher` | names `left_wheel_joint`, `right_wheel_joint`; sim-time stamps; 999.84 Hz sim time (every 1 ms step, one gap in 6,283 msgs). The system's `<update_rate>` ([source](https://github.com/gazebosim/gz-sim/blob/fe092a7753cc9b75666704a4e81f481295ed8e9c/src/systems/joint_state_publisher/JointStatePublisher.cc#L105)) sets the rate, but only from gz-sim 8.14.0: `JointStatePublisher.cc` has no `update_rate` at tags `gz-sim8_8.11.0` and `gz-sim8_8.13.0`, and has it at `gz-sim8_8.14.0`. It is therefore available on the ROS-free image (8.16.0) and not on the current image (8.11.0). |
| Camera `Image` | `Image` ← `gz.msgs.Image` | 640x480 `rgb8`, RELIABLE/VOLATILE publisher; 9.49 Hz sim time for a 10 Hz sensor (3 dropped frames in 6 s on a loaded, CPU-rendering host) |
| `CameraInfo` | `CameraInfo` ← `gz.msgs.CameraInfo` (Gazebo publishes `<image topic dir>/camera_info`) | received, K = [399.79 0 320; 0 399.79 240; 0 0 1] |
| Lidar `LaserScan` | `LaserScan` ← `gz.msgs.LaserScan` | 32 beams, straight-ahead range 1.9006 m to a wall face at 1.9 m; exactly 10.00 Hz sim time, 0 gaps |
| Lidar `PointCloud2` | `PointCloud2` ← `gz.msgs.PointCloudPacked` | 1x32, point_step 32 |
| IMU | `Imu` ← `gz.msgs.IMU` | at rest: a = (0, 0, 9.8) m/s²; exactly 100.00 Hz sim time, 0 gaps |
| TF | `TFMessage` ← `gz.msgs.Pose_V` | `camera_bot/odom` → `camera_bot/base_link` from DiffDrive. A full link tree needs `robot_state_publisher` (ROS side) or a pose publisher system |
| `/cmd_vel` | `Twist` → `gz.msgs.Twist` → DiffDrive | robot moved 1.33 m |
| **`/joint_command`** | `JointState` → `gz.msgs.Model` | **not usable**: see below |

Frame ids are Gazebo scoped names, for example `camera_bot/base_link/front_camera`, not
`<prefix>_color_optical_frame` as isaac's camera graphs produce. The bridge YAML accepts a per-entry
`frame_id` key ([bridge_config.cpp @ 018ed08](https://github.com/gazebosim/ros_gz/blob/018ed089f94383b03c5de13913ab133a927e7796/ros_gz_bridge/src/bridge_config.cpp#L175-L177));
this evaluation did not exercise it. A ROS consumer also has to accept Gazebo's camera axis convention, or add an optical-frame
TF, as with any Gazebo camera.

Parity items this evaluation did not cover:

- **RealSense depth and IR streams.** isaac's camera setup also publishes the RealSense depth and
  `ir_left`/`ir_right` streams (`seed/sensors_omnigraph.py`, `_setup_realsense`, lines 458–513 at
  b2b5e8f, with depth clipped to `depth_range_m`). Only RGB `Image` + `CameraInfo` was measured here.
  Gazebo has `depth_camera` and `rgbd_camera` sensors, and `ros_gz_bridge` maps their `gz.msgs.Image` and
  `PointCloudPacked` outputs with the same converters exercised above. Neither the depth encoding
  (`32FC1`) nor range clipping nor an IR equivalent was tested.
- **Commands above `maxJointVelocity`.** isaac_ros_io#3 item 5 requires a defined, documented and tested
  behaviour (clamp, reject or warn, never silent distortion) for commands above the joint's velocity
  limit. Isaac's measured behaviour is a clamp: Jetbot capped at 12.53 rad/s for a 20 rad/s command (isaac#419 item 7, as quoted in #3). This
  evaluation did not measure what Gazebo's `JointController` or `JointPositionController` do with
  `<limit><velocity>` exceeded. The Rust translator has to choose a behaviour (for example clamp to the
  SDF/URDF `<velocity>` limit and log once), and its CI has to test it.

### `/joint_command`: the only real gap

The isaac contract sends one multi-joint `sensor_msgs/JointState` and lets each joint's drive mode decide
whether the joint uses `position`, `velocity` or `effort`. Two things were measured:

1. **The stock bridge drops velocity-only commands.** `ros_gz_bridge` converts `JointState` to
   `gz.msgs.Model` by iterating `position.size()`
   ([sensor_msgs.cpp L342-364 @ jazzy 018ed08](https://github.com/gazebosim/ros_gz/blob/018ed089f94383b03c5de13913ab133a927e7796/ros_gz_bridge/src/convert/sensor_msgs.cpp#L342-L364)).
   - A TB3-style command `{name: [left_wheel_joint, right_wheel_joint], velocity: [5, 5]}` arrived in
     Gazebo as a `Model` with a header and **zero joints**.
   - Adding `position: [0, 0]` made the joints and velocities appear.
2. **Nothing in Gazebo consumes it.** `gz topic -i -t /joint_command` reported `No subscribers`, and the
   robot moved 0.000 m after 5 s of 5 rad/s commands
   ([split-rosfree.log](evidence/ros-io-split-claude/logs/split-rosfree.log)).
   - Harmonic has only per-joint command systems ([gz-sim8 systems](https://github.com/gazebosim/gz-sim/tree/fe092a7753cc9b75666704a4e81f481295ed8e9c/src/systems)).
   - The multi-joint options are `JointTrajectoryController` (`gz.msgs.JointTrajectory`), and
     `JointController`/`JointPositionController` with `<use_actuator_msg>` + `<actuator_number>` on a
     shared `gz.msgs.Actuators` topic (verified in the gz-sim8 source). `ApplyJointForce` has no
     actuator option.

The per-joint primitives do work through the stock bridge alone. [joint_modes_suite.sh](evidence/ros-io-split-claude/scripts/joint_modes_suite.sh)
drove the pendulum hinge (gravity off) with `std_msgs/Float64` → `gz.msgs.Double`
([log](evidence/ros-io-split-claude/logs/joint-modes-rosfree.log)):

| isaac mode | Gazebo system | Command | Measured after 3 s |
|---|---|---|---|
| position | `JointPositionController` | 0.5 rad | pos +0.5000 rad, vel 0 |
| velocity | `JointController` | 1.0 rad/s | vel +1.0000 rad/s |
| velocity (force PID) | `JointController` + `use_force_commands` | 1.0 rad/s | vel +1.0011 rad/s |
| effort | `ApplyJointForce` | 2.0 N·m | vel +36.16 rad/s, still accelerating |

In Gazebo the drive mode is therefore **which controller system the SDF attaches to the joint**, not a
stiffness/damping value on the joint. Closing the gap needs one small translator:

- **What it does.** It subscribes to `/joint_command` and publishes per-joint `std_msgs/Float64`. It
  takes `position[i]`, `velocity[i]` or `effort[i]` according to a joint → (mode, topic) map, and the
  stock bridge carries the result.
- **Where the map comes from.** `gz_devkit.sensors.discover()` already walks model `<plugin>` elements to
  find DiffDrive and JointStatePublisher, so the same scan can emit the map on the sim side without ROS.
- **Why Rust needs no gz-transport bindings.** It is a pure ROS 2 node, so `rclrs` or `r2r` is enough.
- **What does not work.** A C++ Gazebo system that consumes `gz.msgs.Model` alone is not enough: item 1
  means velocity-only commands never reach it unless the bridge converter is fixed upstream.
  `gz_ros2_control` is the other ready-made route, but it links rclcpp into the `gz sim` process
  ([gz_ros2_control](https://github.com/ros-controls/gz_ros2_control/tree/jazzy)), which defeats the
  ROS-free sim.

The current repo does not implement `/joint_command` at all; today it bridges only sensors, joint states
and `/cmd_vel`. The translator is new work under any layout.

### Cross-container transport detail

gz-transport discovery and data worked across containers with `--network host` and no extra setting. ROS 2
did not work across containers at first:

- **Discovery worked; data did not.** Fast DDS (`rmw_fastrtps_cpp`, the Jazzy default) found peers, so
  `ros2 topic list` showed every topic, but no data arrived. In the committed control run
  ([split-noipc.log](evidence/ros-io-split-claude/logs/split-noipc.log), same script with `IPC=' '`, i.e.
  without `--ipc host`), the `/joint_states`, `/clock` and camera echoes printed nothing, both sim-time
  rate probes reported `only 0 stamps`, and the run then hit its 450 s outer timeout before the
  `/cmd_vel` step. (An earlier exploratory run without host IPC, whose log was overwritten, also showed
  `/cmd_vel` moving the robot 0.000 m.)
- **Host IPC fixed it.** With `--ipc host` on the ROS containers the same flow carried data in both
  directions, including `/cmd_vel` moving the robot 1.33 m
  ([split-rosfree.log](evidence/ros-io-split-claude/logs/split-rosfree.log)).
- **Cause.** This matches Fast DDS choosing its shared-memory transport between processes on one host
  whose `/dev/shm` is not shared.
- **isaac_ros_io already ships the other fix.** Its
  [`seed/config/fastdds.xml` @ b2b5e8f](https://github.com/ycpss91255-lab/isaac_ros_io/blob/b2b5e8f2d0d4242f0fbe5de233c1e61f48242573/seed/config/fastdds.xml)
  (copied to [`scripts/fastdds.xml`](evidence/ros-io-split-claude/scripts/fastdds.xml)) is a default
  participant profile that turns the builtin transports off and uses UDPv4 only. It is loaded through
  `FASTRTPS_DEFAULT_PROFILES_FILE`. Its comment cites the Isaac Sim 6.2 ROS 2 install guide and notes that
  SHM "may misbehave across containers even with --ipc=host".
- **Measured: the profile works without host IPC.**
  [dds_transport_suite.sh](evidence/ros-io-split-claude/scripts/dds_transport_suite.sh) ran two stock
  `ros:jazzy` containers on `--network host`, one publishing `std_msgs/String` at 10 Hz and one echoing for
  10 s, two rounds each ([dds-transport.log](evidence/ros-io-split-claude/logs/dds-transport.log)):

  | Setup | Topic discovered | Messages received in 10 s |
  |---|---|---|
  | default transports, no `--ipc host` | yes | 0, 0 |
  | isaac_ros_io `fastdds.xml` (UDPv4 only), no `--ipc host` | yes | 80, 91 |
  | default transports, `--ipc host` | yes | 78, 91 |

  This reproduces the "discovery works, no data" failure with plain ROS containers, and shows that
  either fix carries data. Only the `--ipc host` variant was run through the full sim + bridge flow.

The sidecar layout therefore needs one of two settings on every ROS container. **Recommended:** the same
UDPv4-only `fastdds.xml` that isaac_ros_io uses, set through `FASTRTPS_DEFAULT_PROFILES_FILE`. It keeps the
containers' IPC namespaces separate, works the same for user containers that never get `ipc: host`, and
keeps Gazebo and Isaac on one DDS profile. **Alternative:** `ipc: host`, which keeps the shared-memory path (not benchmarked
here) and is what #58's `network_isolation.sh` already passes. Neither is
needed on the sim container, because it has no DDS participant. The gz-transport side needs only a
matching `GZ_PARTITION` (and `GZ_IP`/`GZ_RELAY` off host networking,
[env vars](https://gazebosim.org/api/transport/13/envvars.html)).

## Cost

| | Today (ROS in sim image) | Split (ROS-free sim + sidecar) |
|---|---|---|
| Images to pull for a ROS user | 1 × 6.72 GB disk / 1.51 GB compressed | 3.10 + 1.59 = 4.69 GB disk / 0.69 + 0.36 = 1.05 GB compressed |
| Images for a viewer-only / physics-only user | 6.72 GB | 3.10 GB |
| Gazebo version | vendor snapshot in the ROS base (8.11.0 in this image; 8.15.0 after apt upgrade) | upstream Harmonic (8.16.0 today), independent of the ROS vendor cadence |
| Code that changes in the sim repo | — | Dockerfile base + apt (diff above); `run_scene.sh` guard; `gz-up.sh` `_start_bridge` removed (the sidecar runs `parameter_bridge`); decide whether the identity gate keeps requiring `ROS_DOMAIN_ID`; ROS-source guards in `stream_smoke.sh` and `gui_runtime.sh`; 3 bats assertions; the ROS half of `headless_smoke.sh` together with `test_parity_r3.py:152-155`; the ROS-domain half of `network_isolation.sh`; the `ros-example` CI job |
| New code | — | Rust `/joint_command` translator (needed anyway for the isaac contract), sidecar Dockerfile, compose wiring (UDPv4 `fastdds.xml` or `ipc: host`, shared `GZ_PARTITION`, YAML volume) |
| Tests | ROS drive and ROS-domain checks inside the sim CI | sim CI drops ROS (see the job table below); ROS-side CI runs the contract checks against a pinned sim image tag |
| Risk added | none | two Gazebo builds on the wire (osrfoundation sim, vendor bridge): compatible for every type exercised here, but it needs a CI job that pins both |

Maintenance:

- The bridge itself is not reimplemented. The ROS side owns a YAML schema, one small node, and a
  sidecar image.
- Sensor publishing stays in Gazebo's own sensors system, so there is no equivalent of isaac's
  OmniGraph sensor code to carry.
- `GZ_IO_PLUGIN` already gives the same attach point as `ISAAC_IO_PLUGIN`: the evaluation's dump
  plugin used it unchanged to hand the sidecar its config.

### CI matrix, job by job

Jobs in `.github/workflows/main.yaml` at b3e00db (958cb50 plus `release-tag`). "Measured" means the job's script, or the suite
mirroring it, ran against the ROS-free image in this evaluation.

| Job / step | Stays in sim repo | Changes | Moves to `gazebo_ros_io` | ROS-free evidence |
|---|---|---|---|---|
| `commit-attribution`, `privacy-check` | yes | none | — | no image involved |
| `call-docker-build` (`build-worker.yaml@v0.43.0-rc9`, `extra_stages: gui,headless,stream`) | yes | builds the ROS-free Dockerfile; pin osrfoundation package versions | — | all three targets built at 958cb50 ([build log](evidence/ros-io-split-claude/logs/build-main-targets.summary.log)); stream also at 2c474e8 |
| `stream-smoke` (`stream_smoke.sh`) | yes | guard the two ROS sources (lines 54, 71) | — | [stream_suite.sh](evidence/ros-io-split-claude/scripts/stream_suite.sh) passed at 2c474e8 and 958cb50 |
| `unit` (`build.sh -t test` + `unit.sh`) | yes | `test_parity_r3.py:152-155` leaves with the ROS half of `headless_smoke.sh` | that assertion | 197 passed, 2 skipped on both images at 958cb50 (151/2 at 2c474e8) |
| `devel-test` bats (inside the `test` build) | yes | retarget 2 `gazebo_env.bats` path tests, drop `ros_gz_bridge is installed` | the `ros_gz_bridge` test | bats 63/66 at 2c474e8 ([summary](evidence/ros-io-split-claude/logs/devel-test-rosfree.summary.log)) |
| `headless-smoke` → `network_isolation.sh` | gz-partition half | split the probe into a gz-only probe | ROS-domain half (`ros2 topic pub`, `rclpy` probe) | not run; ROS-dependent as written |
| `headless-smoke` → `headless_smoke.sh` | clock, SIGINT, engine, camera, lidar, visibility | drop the ROS `gz()` source (line 23) and the drive half (lines 69–77) | `/joint_states` echo + `/cmd_vel` drive, as a contract check | [headless_suite.sh](evidence/ros-io-split-claude/scripts/headless_suite.sh) passed at 2c474e8 and 958cb50 |
| `headless-smoke` → `expect_frozen_failure.sh headless_smoke.sh` | yes | none (it checks for `Simulation clock did not advance`, a gz-only gate) | — | not run separately; it reruns `headless_smoke.sh` with `GZ_RUN=0` |
| `headless-smoke` → `scene_recipe_smoke.sh` (`just run scene`) | yes | none in the script; it runs `run_scene.sh` through compose, so it needs the `run_scene.sh` guard | — | `run_scene.sh` with guard + identity env passed ([recheck-main.log](evidence/ros-io-split-claude/logs/recheck-main.log)); the compose recipe itself not run |
| `stream-visual-e2e` (`stream_visual_e2e.sh` + frozen variant) | yes | none | — | `record_pendulum.sh` viewer run passed at 2c474e8 |
| `gui-runtime` (`gui_runtime.sh`) | yes | guard the ROS source at line 33 | — | real script run, see [Re-check on main](#re-check-on-main-958cb50) |
| `ros-example` (`ros_example.sh`, `example/ros2/`) | — | removed | whole job, plus the isaac_ros_io#3 contract checks over the sidecar | — |
| `release-tag` (added in #63 at b3e00db) | yes | none | — | no image involved |
| `ci-rollup` | yes | `needs` and the job loop drop `ROS_EXAMPLE`, and so do the two job lists in `test/ci/test_workflow.py` that pin it (from #63) | — | — |
| `call-release` | yes | publishes the ROS-free image that `gazebo_ros_io` pins | — | — |

## Recommendation: split, kept thin

Create `gazebo_ros_io`, make the sim image ROS-free, and keep ROS I/O on the **official `ros_gz_bridge`**
instead of a custom bridge.

Reasoning:

1. **A ROS-free sim is already proven.** Everything the sim repo tests passed on a ROS-free image built
   from packages.osrfoundation.org: headless scenes, physics engine selection, native camera and lidar,
   the gz-launch WebsocketServer, the real viewer in Chromium, and the unit suite (197 tests at main).
   What blocks it is a short, fully listed set of ROS sources, assertions and CI halves (see "What
   breaks"). None of them needs ROS for the sim itself. The image halves in size (6.72 → 3.10 GB), and
   Gazebo stops lagging behind the ROS vendor snapshot.
2. **The stock bridge covers almost the whole contract.** Over a container boundary, `ros_gz_bridge`
   delivered `/clock`, `/joint_states`, camera image and info, LaserScan, PointCloud2, IMU, TF and
   `/cmd_vel` with correct content and exact sim-time rates. There is no reason to write a custom
   sensor node.
3. **`/joint_command` needs custom code.** The isaac drive-mode semantics cannot be met by configuration
   alone: the bridge drops velocity-only `JointState`, and no Gazebo system consumes a multi-joint
   command. That code is a ROS 2 node (Rust per preference), with its own toolchain, CI and release
   tags. Putting it in the sim repo would bring ROS back into the sim repo's build and CI, which is
   exactly what the split removes.
4. **This mirrors isaac and MuJoCo.** The sim attaches through `GZ_IO_PLUGIN`, and `gazebo_ros_io` owns
   every ROS-facing artifact. The difference is in content, not shape: Gazebo's repo is mostly
   configuration plus one node, where isaac's is OmniGraph code.

The decision would flip to "do not split, config only in the sim repo" only if `/joint_command` with
per-joint modes were dropped from the Gazebo contract. In that case a ROS-free sim image plus a bridge
YAML (generated by `gz_devkit`) and a 5-line sidecar Dockerfile would be enough, and a new repo would
carry almost nothing.

## Migration outline

1. **Sim repo, ROS-free image.**
   - Apply `Dockerfile.rosfree.diff`, then pin the osrfoundation package versions.
   - Guard ROS sourcing in `run_scene.sh:7`, `stream_smoke.sh:54,71` and `gui_runtime.sh:33`.
   - Remove `gz-up.sh` `_start_bridge`, the `GZ_BRIDGE_CONFIG` fallback in `driver.py:145-148`, and
     `example/ros_gz_bridge/` (the sidecar runs `parameter_bridge`), and reword the vendor hint in
     `_source_ros`.
   - Decide the identity gate: keep requiring `ROS_DOMAIN_ID` and `ROS_AUTOMATIC_DISCOVERY_RANGE` in the
     sim (no package cost, shared `.env.local`), or require only `GZ_PARTITION` there and move the ROS
     pair's check to `gazebo_ros_io`.
   - Retarget the two gz path assertions in `gazebo_env.bats`, and drop `ros_gz_bridge is installed`.
   - Move the ROS half of `headless_smoke.sh` (lines 23, 69–77) and its pin in
     `test_parity_r3.py:152-155` to `gazebo_ros_io` in the same change, so the unit suite stays green.
   - Split `network_isolation.sh` into a gz-partition probe (stays) and a ROS-domain probe (moves).
   - Remove the `ros-example` job and drop `ROS_EXAMPLE` from `ci-rollup`.
   - Measure a runtime-only package list as a follow-up to the 691 MiB of `-dev` packages.
2. **Sim repo, I/O hook.**
   - Keep `GZ_IO_PLUGIN`.
   - Move `ros_bridge.py` into `gazebo_ros_io` as its `GZ_IO_PLUGIN` entry. It stays pure Python, so it
     runs in the ROS-free sim, and writes the bridge YAML and the joint → (mode, topic) map to a shared
     volume instead of spawning `ros2`.
   - Extend `sensors.discover()` to report `JointPositionController`, `JointController` and
     `ApplyJointForce` joints, and to add the `/clock` and `camera_info` entries that `ros_bridge.py`
     does not emit today.
3. **`gazebo_ros_io`.**
   - Sidecar image: `ros:jazzy-ros-base` + `ros-jazzy-ros-gz-bridge`.
   - Rust `joint_command` node: `/joint_command` → per-joint `Float64` per the map.
   - Compose fragment: shared `GZ_PARTITION`, host network, config volume, and on every ROS container
     `FASTRTPS_DEFAULT_PROFILES_FILE` pointing at the same UDPv4-only `fastdds.xml` as isaac_ros_io
     (`ipc: host` as the alternative).
   - `example/ros2` packages.
   - CI that runs isaac_ros_io#3 items 3–8 against a pinned sim image tag, including a velocity-only
     `/joint_command` and a command above the joint velocity limit (isaac_ros_io#3 item 5).
   - A `plugin.toml`-style manifest of the kind proposed in
     [isaac_ros_io#6](https://github.com/ycpss91255-lab/isaac_ros_io/issues/6) (`entry` =
     `module:function`). For Gazebo the entry is a `GZ_IO_PLUGIN` value, the counterpart of the
     `ISAAC_IO_PLUGIN` hook in [isaac#423](https://github.com/ycpss91255-lab/isaac/issues/423).
4. **Release coupling.**
   - The sim repo publishes the ROS-free image.
   - `gazebo_ros_io` pins it, as isaac pins `isaac_ros_io` by tag.
   - One CI job pins the osrfoundation gz-transport/gz-msgs and vendor versions on both sides.
5. **Upstream.** Optionally propose a `JointState` → `Model` converter fix that indexes by `name`, so that
   velocity-only commands survive the bridge. The Rust node does not depend on it.

## Summary

1. The current sim image is 6.72 GB on disk and runs vendor gz-sim 8.11.0; a ROS-free `ubuntu:24.04` + packages.osrfoundation.org Harmonic image is 3.10 GB and runs gz-sim 8.16.0.
2. Built and run on core.cyc-nuc-001, the ROS-free image passed headless scenes, physics engine selection, the camera, lidar and visibility drivers, and the gz-launch WebSocket probe.
3. The real `gazebo_web_viewer` rendered the ROS-free sim in Chromium (pendulum moved 0.906 m over 798 poses); re-checked on main 958cb50, all three CI targets built ROS-free, the real GUI runtime test passed once its ROS source was guarded, and the unit suite matched the ROS image (197 passed, 2 skipped).
4. ROS dependencies left in the sim repo: `run_scene.sh:7`, `gz-up.sh` `_start_bridge`, the `ros2` spawn in `ros_bridge.py`, the `ROS_DOMAIN_ID` identity gate, 3 bats assertions, `test_parity_r3.py:155`, and ROS parts of `headless_smoke.sh`, `stream_smoke.sh`, `gui_runtime.sh`, `network_isolation.sh` and `ros-example`.
5. The stock `ros_gz_bridge` in a separate Jazzy container (1.59 GB) delivered clock, joint states, image + camera_info, LaserScan, PointCloud2, IMU, TF and `/cmd_vel` with exact sim-time sensor rates.
6. Cross-build gz-transport (13.7.1 sim with 13.6.0 vendor bridge) worked; with default Fast DDS, ROS containers discover peers but receive 0 messages, and either isaac_ros_io's UDPv4-only `fastdds.xml` (recommended, 80–91 msgs/10 s) or `--ipc host` fixes it.
7. `/joint_command` is the one gap: the bridge drops velocity-only `JointState`, and no Gazebo system consumes a multi-joint command.
8. Position, velocity, force-PID velocity and effort all work per joint through `Float64` to `Double`, so the gap is a small ROS-only translator, and Rust needs no gz bindings.
9. Recommendation: **split, kept thin**: a ROS-free sim repo, plus `gazebo_ros_io` for the stock-bridge sidecar, the Rust `/joint_command` node, the ROS examples and the contract CI.
10. If per-joint `/joint_command` leaves the contract, a config-only setup (a bridge YAML from `gz_devkit` plus a 5-line sidecar) suffices and no new repo is needed.
