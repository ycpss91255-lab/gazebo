# R19 evaluation: should Gazebo split its ROS I/O into `gazebo_ros_io`? (claude)

Target [2c474e8](https://github.com/ycpss91255-lab/gazebo/tree/2c474e8d9e441130d89fc3594db6c89cd23db82d).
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

All of the following ran on `core.cyc-nuc-001`, the same way on both images.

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

What breaks, and what each break costs:

- **`script/run_scene.sh` sources ROS unconditionally.** On the ROS-free image it fails with
  `/opt/ros/jazzy/setup.bash: No such file or directory`, exit 1
  ([log](evidence/ros-io-split-claude/logs/run_scene-unpatched-rosfree.log)). The ROS-free runs used a
  one-line guard ([`run_scene.sh.diff`](evidence/ros-io-split-claude/run_scene.sh.diff)), the same pattern
  `gz-up.sh` already uses in `_source_ros`.
- **Three bats tests in `test/bats/smoke/shared/gazebo_env.bats` assert ROS paths**
  ([summary](evidence/ros-io-split-claude/logs/devel-test-rosfree.summary.log)):
  - `gz sim is Gazebo Harmonic` and `gz-launch WebsocketServer plugin is installed` source
    `/opt/ros/$ROS_DISTRO` and look under `gz_launch_vendor`. They need the path
    `/usr/lib/x86_64-linux-gnu/gz-launch-7/plugins/`.
  - `ros_gz_bridge is installed` moves to the ROS side.
- **CI scripts hard-code ROS.** `script/ci/headless_smoke.sh` (`source /opt/ros/jazzy/setup.bash` in its
  `gz()` wrapper, plus the ROS drive half) and `script/ci/stream_smoke.sh` (two unguarded
  `source "/opt/ros/${ROS_DISTRO}/setup.bash"`) both do this. The `ros-example` job
  (`script/ci/ros_example.sh`, `example/ros2/`) is ROS-only.

## Isaac parity: what the stock bridge covers

`isaac_ros_io` owns `/clock`, `/joint_states` (sim-time stamps), `/joint_command` (each joint interpreted by
its USD DriveAPI mode: stiffness > 0 means position, otherwise damping > 0 means velocity, otherwise
effort), camera `Image` + `CameraInfo`, lidar `LaserScan` or `PointCloud2`, and IMU
([isaac_ros_io#3](https://github.com/ycpss91255-lab/isaac_ros_io/issues/3)). Its seed contract is
`setup_ros2_io(stage, scene)` and `attach(stage, robot_prim, config)` via `plugin.toml`
([#6](https://github.com/ycpss91255-lab/isaac_ros_io/issues/6)).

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
| `/joint_states` | `JointState` ← `gz.msgs.Model` from `JointStatePublisher` | names `left_wheel_joint`, `right_wheel_joint`; sim-time stamps; 999.84 Hz sim time (every 1 ms step, one gap in 6,283 msgs). Rate is configurable through the system's `<update_rate>` ([source](https://github.com/gazebosim/gz-sim/blob/fe092a7753cc9b75666704a4e81f481295ed8e9c/src/systems/joint_state_publisher/JointStatePublisher.cc#L105)) |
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

The sidecar layout therefore needs `ipc: host`, or the Fast DDS shared-memory transport disabled. The
gz-transport side needs only a matching `GZ_PARTITION` (and `GZ_IP`/`GZ_RELAY` off host networking,
[env vars](https://gazebosim.org/api/transport/13/envvars.html)).

## Cost

| | Today (ROS in sim image) | Split (ROS-free sim + sidecar) |
|---|---|---|
| Images to pull for a ROS user | 1 × 6.72 GB disk / 1.51 GB compressed | 3.10 + 1.59 = 4.69 GB disk / 0.69 + 0.36 = 1.05 GB compressed |
| Images for a viewer-only / physics-only user | 6.72 GB | 3.10 GB |
| Gazebo version | vendor snapshot in the ROS base (8.11.0 in this image; 8.15.0 after apt upgrade) | upstream Harmonic (8.16.0 today), independent of the ROS vendor cadence |
| Code that changes in the sim repo | — | Dockerfile base + apt (diff above), `run_scene.sh` guard, `stream_smoke.sh` guards, 3 bats assertions, ROS half of `headless_smoke.sh`, `ros-example` CI job |
| New code | — | Rust `/joint_command` translator (needed anyway for the isaac contract), sidecar Dockerfile, compose wiring (`ipc: host`, shared `GZ_PARTITION`, YAML volume) |
| Tests | ROS drive check inside the sim CI | sim CI drops ROS (unit + headless + stream + viewer unchanged); ROS-side CI runs the contract checks against a pinned sim image tag |
| Risk added | none | two Gazebo builds on the wire (osrfoundation sim, vendor bridge): compatible for every type exercised here, but it needs a CI job that pins both |

Maintenance:

- The bridge itself is not reimplemented. The ROS side owns a YAML schema, one small node, and a
  sidecar image.
- Sensor publishing stays in Gazebo's own sensors system, so there is no equivalent of isaac's
  OmniGraph sensor code to carry.
- `GZ_IO_PLUGIN` already gives the same attach point as `ISAAC_IO_PLUGIN`: the evaluation's dump
  plugin used it unchanged to hand the sidecar its config.

## Recommendation: split, kept thin

Create `gazebo_ros_io`, make the sim image ROS-free, and keep ROS I/O on the **official `ros_gz_bridge`**
instead of a custom bridge.

Reasoning:

1. **A ROS-free sim is already proven.** Everything the sim repo tests passed on a ROS-free image built
   from packages.osrfoundation.org: headless scenes, physics engine selection, native camera and lidar,
   the gz-launch WebsocketServer, the real viewer in Chromium, and 151 unit tests. Only one script line
   and three ROS-path assertions block it. The image halves in size (6.72 → 3.10 GB), and Gazebo stops
   lagging behind the ROS vendor snapshot.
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
   - Guard ROS sourcing in `run_scene.sh` and `stream_smoke.sh`.
   - Retarget the two gz path assertions in `gazebo_env.bats`, and drop `ros_gz_bridge is installed`.
   - Remove the ROS half of `headless_smoke.sh` and the `ros-example` job.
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
   - Compose fragment: shared `GZ_PARTITION`, host network, `ipc: host`, config volume.
   - `example/ros2` packages.
   - CI that runs isaac_ros_io#3 items 3–8 against a pinned sim image tag, including a velocity-only
     `/joint_command`.
   - A `plugin.toml`-style manifest matching isaac#422.
4. **Release coupling.**
   - The sim repo publishes the ROS-free image.
   - `gazebo_ros_io` pins it, as isaac pins `isaac_ros_io` by tag.
   - One CI job pins the osrfoundation gz-transport/gz-msgs and vendor versions on both sides.
5. **Upstream.** Optionally propose a `JointState` → `Model` converter fix that indexes by `name`, so that
   velocity-only commands survive the bridge. The Rust node does not depend on it.

## Summary

1. The current sim image is 6.72 GB on disk and runs vendor gz-sim 8.11.0; a ROS-free `ubuntu:24.04` + packages.osrfoundation.org Harmonic image is 3.10 GB and runs gz-sim 8.16.0.
2. Built and run on core.cyc-nuc-001, the ROS-free image passed headless scenes, physics engine selection, the camera, lidar and visibility drivers, and the gz-launch WebSocket probe.
3. The real `gazebo_web_viewer` rendered the ROS-free sim in Chromium (pendulum moved 0.906 m over 798 poses), and the unit suite matched the ROS image (151 passed, 2 skipped).
4. Only `run_scene.sh` (one line), 3 bats assertions, and the ROS halves of two CI scripts depend on ROS today.
5. The stock `ros_gz_bridge` in a separate Jazzy container (1.59 GB) delivered clock, joint states, image + camera_info, LaserScan, PointCloud2, IMU, TF and `/cmd_vel` with exact sim-time sensor rates.
6. Cross-build gz-transport (13.7.1 sim with 13.6.0 vendor bridge) worked; ROS containers need `--ipc host`, without it Fast DDS discovers peers but delivers no data.
7. `/joint_command` is the one gap: the bridge drops velocity-only `JointState`, and no Gazebo system consumes a multi-joint command.
8. Position, velocity, force-PID velocity and effort all work per joint through `Float64` to `Double`, so the gap is a small ROS-only translator, and Rust needs no gz bindings.
9. Recommendation: **split, kept thin**: a ROS-free sim repo, plus `gazebo_ros_io` for the stock-bridge sidecar, the Rust `/joint_command` node, the ROS examples and the contract CI.
10. If per-joint `/joint_command` leaves the contract, a config-only setup (a bridge YAML from `gz_devkit` plus a 5-line sidecar) suffices and no new repo is needed.
