# R19 Gazebo ROS I/O split evaluation

The decision has two parts. The simulator can use Gazebo Transport as its deployment boundary. ROS clients can use the Jazzy bridge for standard topics, with a small adapter if they need Isaac's named, per-joint command contract. The build and runtime results below apply to Gazebo revision `2c474e8d9e441130d89fc3594db6c89cd23db82d`.

## Image and runtime measurements

The experiment used core.cyc-nuc-003 (x86-64, 8 logical CPUs, Docker Engine 29.1.3). Both images were built with `--no-cache` on the same daemon. The baseline was the checkout's `headless` target with `osrf/ros:jazzy-desktop-full`, Ubuntu's main archive, and the checkout's default build arguments otherwise. The candidate used Ubuntu 24.04 and the OSRF Noble `gz-harmonic` metapackage. It also included build tools for the existing WebSocket schema shim, Mesa for headless rendering, and Python dependencies for the probes. Harmonic publishes Noble binaries and `gz-launch7` supplies the native WebsocketServer. [Harmonic installation](https://gazebosim.org/docs/harmonic/install_ubuntu/) · [gz-launch7 WebsocketServer](https://github.com/gazebosim/gz-launch/tree/gz-launch7/plugins/websocket_server)

| Image | Docker content bytes | Docker disk usage | Observed build wall time |
| --- | ---: | ---: | ---: |
| Ubuntu 24.04 + OSRF Harmonic | 628,657,015 | 2.82 GB | 24m 36.948s (OSRF transfers stalled) |
| Current Jazzy headless target | 1,505,752,771 | 6.72 GB | 10m 11.944s (Jazzy base already cached) |

The native candidate was **58.2% smaller by content bytes**. Build-time direction is unresolved. The original builds ran concurrently on shared network and disk. The native build downloaded 442 MB in its main apt step, which took 1,373.9 s as OSRF transfers stalled for minutes. The Jazzy base (1.42 GB of image content) was already cached, so the baseline time excludes pulling it. An independent `--no-cache` rerun of the same ROS-free Dockerfile on core.cyc-nuc-003 finished in 11m 06.7s, with 577 s in the main apt step. [Image sizes](evidence/ros-io-split-codex/image-sizes.log) · [Native build](evidence/ros-io-split-codex/ros-free-build.log) · [Jazzy build](evidence/ros-io-split-codex/jazzy-build.log) · [Independent verification](evidence/ros-io-split-codex/verification-round-2.md)

Docker inspect reports content bytes on this daemon. The rounded disk usage from `docker image ls` includes both content and unpacked layers. Neither number measures incremental storage or a registry pull on a different host. The baseline is a development image and the candidate is a simulator and test image, so the difference includes package selection beyond ROS itself. The candidate retains compilers and the Harmonic metapackage's GUI dependencies. A minimal ROS bridge sidecar and a compiler-free runtime were outside this size comparison.

| ROS-free check | Observed result |
| --- | --- |
| ROS absence | No installed package with the `ros-` prefix, no `/opt/ros` and no `ros2` executable. |
| Unit suite | 153 passed. The two warnings concern pytest writing its cache to the read-only mount. |
| DART and headless pendulum | The launcher and driver rejected the nonexistent engine. DART was verified, the pendulum clock advanced by 1 ms between two samples, and the default driver shut down cleanly. |
| Scene visibility | SceneBroadcaster reported both asset instances and a visual for only the visible one. |
| RGB, LiDAR, IMU | Software EGL produced a nonconstant 640×480 three-channel byte image and 32 finite XYZ returns for each of the planar and tilted lidars. The warehouse IMU published orientation, angular velocity and linear acceleration. |
| Viewer transport | The WebSocket client received a 50,038-byte protobuf schema, an 874-byte pendulum scene and three distinct messages each on `/clock` and the dynamic pose topic. |

The native packages were `gz-sim8-cli` 8.16.0, `gz-launch7-cli` 7.1.2 and `libgz-transport13` 13.7.1. The stream used the repository launcher and schema shim. The WebSocket check exercises the wire protocol. In independent verification, `gz launch` with the preloaded schema shim compiled against Ubuntu’s libprotobuf segfaulted during SIGINT teardown in 2 of 5 ROS-free stream runs. The launcher suppressed the child failure, so `stream-shutdown` still reported exit 0. The original trimmed log has no crash line. Jazzy teardown parity remains unverified. [Independent verification](evidence/ros-io-split-codex/verification-round-2.md) Browser drawing, mesh fetch and visual FPS were outside this run. [Native runtime output](evidence/ros-io-split-codex/native.log)

The test invokes the same Python module as `script/run_scene.sh`. The checked-in shell wrapper unconditionally sources Jazzy, so the native physics probe replaces that invocation in a scratch copy of the physics test only. The launcher, simulator module, world assets, camera and lidar drivers, and WebSocket template come from the base revision. The native probe uses `GZ_VERBOSE=2`. In an earlier run, `GZ_VERBOSE=1` enabled Transport diagnostics in the CLI stdout consumed by the Python camera reader and the callback timed out. The driver passed with Transport diagnostics disabled. [Transport verbosity implementation](https://github.com/gazebosim/gz-transport/blob/gz-transport13/src/NodeShared.cc) [Native probe](evidence/ros-io-split-codex/probe-native.sh) · [WebSocket client](evidence/ros-io-split-codex/websocket.py)

## Isaac contract and Jazzy bridge coverage

Isaac loads `ISAAC_IO_PLUGIN` after opening the stage and before playback. The attachment receives the stage, robot prim path, and config. The plugin target owns clock, joint state and commands, and camera, lidar and IMU over ROS 2. Issue #3 defines proposed acceptance criteria including stamped wheel state, camera image and calibration with matching timing, and a velocity-limit policy. The plugin main branch identifies its current OmniGraph code as a pre-release seed. Isaac's contract is a target for Gazebo compatibility, with ROS 2 Jazzy remaining Gazebo's distro. [Isaac driver](https://github.com/ycpss91255-lab/isaac/blob/eff4ebf3cc09157a9a996a0173fb2309412f7519/framework/isaac_devkit/driver.py) · [Plugin README](https://github.com/ycpss91255-lab/isaac_ros_io/blob/b2b5e8f2d0d4242f0fbe5de233c1e61f48242573/README.md) · [Isaac acceptance criteria](https://github.com/ycpss91255-lab/isaac_ros_io/issues/3)

Gazebo's current `ros_bridge.py` discovers SDF sensors and DiffDrive and JointStatePublisher endpoints through the driver, generates YAML, and supervises the official `parameter_bridge`. It preserves discovered paths except for the primary model's joint state, which it publishes as `/joint_states`. It routes `cmd_vel` toward Gazebo and the sensors toward ROS. A static YAML file can be loaded with `GZ_BRIDGE_CONFIG`; the checkout has separate clock and camera-bot examples. The table distinguishes message conversion from the work needed to produce the right data. [Current bridge adapter](../../framework/gz_devkit/ros_bridge.py) · [Sensor discovery](../../framework/gz_devkit/sensors.py) · [Jazzy conversion table and YAML options](https://github.com/gazebosim/ros_gz/blob/1.0.22/ros_gz_bridge/README.md)

| ROS interface | Standard bridge and Gazebo source | Contract work |
| --- | --- | --- |
| `/clock` | `gz.msgs.Clock` → `rosgraph_msgs/msg/Clock`. Gazebo publishes simulation time. | Add a one-way mapping, preferably from the world-scoped clock when isolating multiple worlds. Declare a single ROS clock authority and use `use_sim_time` on consumers. The Python discovery plugin omits clock by default. |
| `/joint_states` | JointStatePublisher supplies `gz.msgs.Model` → `sensor_msgs/msg/JointState`. | Map scoped Gazebo topics to the contract name for the chosen robot, preserve simulation timestamps and check names, units and axes. |
| `/cmd_vel` | `geometry_msgs/msg/Twist` → `gz.msgs.Twist` to DiffDrive. | Works for a configured mobile base and keeps the current example interface. Per-joint targets need their own endpoints. |
| `/joint_command` | `JointState` → `gz.msgs.Model` exists. `Float64` → `gz.msgs.Double` supports explicitly separated command topics. `JointTrajectory` → `gz.msgs.JointTrajectory` is another interface. | The bridge converts types but has no per-joint drive table or joint-command dispatcher. The Isaac rule is stiffness > 0 → position, otherwise damping > 0 → velocity, otherwise effort. Gazebo needs an asset-side mapping to systems and topics plus a contract adapter if callers must keep one command topic. |
| Camera | `Image` and `CameraInfo` have Gazebo equivalents. The current Python bridge auto-maps image topics. | Add explicit calibration mappings, optical frame names, matching stamps, encodings and suitable QoS. Define RGB, depth and IR streams in the asset when needed. |
| LiDAR | `LaserScan` → `LaserScan`; `PointCloudPacked` → `PointCloud2` for a native cloud topic. The Python callback can also derive XYZ from a scan. | Configure scan/cloud choice, frame and namespace. The current bridge uses discovery's LaserScan type and does not automatically expose the native cloud. |
| IMU | `gz.msgs.IMU` → `sensor_msgs/msg/Imu`, already in discovery. | Set topic/frame names to the contract and validate motion, gravity, covariance and rate where required. |
| `/tf`, `/tf_static` | `gz.msgs.Pose_V` → `tf2_msgs/msg/TFMessage`; DiffDrive or PosePublisher can provide poses. | TF is outside the stated Isaac #3 checklist and current default bridge. Validate parent and child frame metadata before routing. Keep one authority for each transform and use a ROS static publisher or a bridge configuration that provides appropriate transient-local durability for static transforms. |

Gazebo position control, velocity control and direct effort can be driven by separate scalar inputs. JointController's force mode uses PID force to track a velocity target. Direct effort uses ApplyJointForce's `cmd_force` input. An adapter can consume one `JointState` command and fan out valid fields by name using declared asset modes and limits. It should reject unsupported names or axes and define missing/invalid fields, units and the limit policy. The sim must expose the selected Gazebo systems in SDF, and retain physics, gains and limits there. The bridge can handle the scalar conversions, so a ROS-only Rust adapter can publish those scalar ROS topics without a Rust Gazebo Transport binding. An adapter also can handle sensor metadata or TF conventions if configuration and standard ROS publishers cannot express them. [Gazebo 8 joint controllers](https://gazebosim.org/api/sim/8/jointcontrollers.html) · [ApplyJointForce source](https://github.com/gazebosim/gz-sim/blob/gz-sim8/src/systems/apply_joint_force/ApplyJointForce.cc) · [JointState conversion source](https://github.com/gazebosim/ros_gz/blob/1.0.22/ros_gz_bridge/src/convert/sensor_msgs.cpp) · [TF conversion source](https://github.com/gazebosim/ros_gz/blob/1.0.22/ros_gz_bridge/src/convert/tf2_msgs.cpp)

The split-image probe connected Jazzy `ros_gz_bridge` 1.0.22 to the warehouse scene running in the ROS-free image. The ROS client received a nonzero simulation clock, two named wheel joints with a simulation stamp, a 640×480 RGB8 image and matching CameraInfo dimensions, 360 scan ranges, a 360-point cloud, IMU Z acceleration of 9.8 m/s², odometry, and the `warehouse_robot/odom` → `warehouse_robot/base_link` transform. Publishing `/cmd_vel` at 0.3 m/s produced 0.059 m of odometry displacement in the short probe. The client requested best-effort sensor QoS. A single matched sample per output establishes connectivity and payload shape. Rate, camera/calibration synchronization, static TF and limit policy still need contract tests. [ROS probe output](evidence/ros-io-split-codex/cross-bridge.log) · [Bridge YAML](evidence/ros-io-split-codex/bridge.yaml)

The same probe sent a named velocity-only `JointState` with 5 rad/s on `/joint_command`. A native subscriber received a `gz.msgs.Model` with the diagnostic header and zero joint entries. The 1.0.22 converter iterates `position`, which was empty. Even with a fully populated command, conversion emits a model message and does not select or call a scalar actuator endpoint. This is the gap the Rust adapter would close. [Wire capture](evidence/ros-io-split-codex/cross-bridge.log) · [1.0.22 converter](https://github.com/gazebosim/ros_gz/blob/1.0.22/ros_gz_bridge/src/convert/sensor_msgs.cpp)

## Ownership and CI impact

| Area | Gazebo | Optional Jazzy sidecar |
| --- | --- | --- |
| Runtime | OSRF Harmonic, launcher, worlds/models, native transport/sensors, scene and Python driver, WebSocket server and schema shim. | `ros_gz_bridge`, bridge YAML and ROS examples. Keep Rust out of the standard bridge path until the unified joint-command interface is required. |
| CI | Existing unit gates, DART and failure-path checks, recipe/driver tests, native RGB, LiDAR and IMU, WebSocket scene, motion and mesh checks, and the existing viewer/frozen-workload checks. Build the native targets for the currently supported architectures. | Retain the ROS example job and add a ROS-free Harmonic × Jazzy round trip. Verify scoped discovery, QoS, TF, timestamps, and command response. If the adapter lands, add mixed position/velocity/effort fixtures and a position/velocity/effort movement or force assertion. |
| Releases | Track OSRF package updates and the WebSocket ABI. Pin release inputs and preserve package manifests for comparison. | Track Jazzy vendor and bridge updates and test against the native image. Two deployments add discovery and version compatibility work. A separate repository would also add a release, CI and compatibility coordination cycle. |

The cross-container test shares a network namespace with the host and isolates Gazebo discovery with a per-run partition. Deployment needs an explicit discovery plan, including network, `GZ_PARTITION` and ROS domain settings. Test the deployed network separately. The byte-count comparison does not establish a cost for running both images together or a maintenance saving.

## Recommendation

**Hybrid.** Make the simulator ROS-free and move ROS I/O into an optional Jazzy sidecar. Keep the initial bridge configuration in Gazebo. Create a separate `gazebo_ros_io` repository if the shared Isaac-style joint contract requires independently released adapter code.

## Reasoning

Native Gazebo Transport gives the simulator a network boundary that Isaac's ROS extension alone does not provide. Standard message conversions can stay upstream. Drive semantics are the part that merits owned code if downstream drivers need the same interface on both simulators. The initial split therefore pays for a second runtime and integration test job while avoiding a second code repository and release cycle for configuration.

## Migration outline

1. Add the ROS-free image and make the scene shell entrypoint independent of Jazzy. Retain the current image as a rollout comparison.
2. Put static topic rules and any discovered-topic configuration behind a sidecar entrypoint. Retain `GZ_IO_PLUGIN` for application extensions and preserve old ROS topic names during migration.
3. Gate the native runtime, WebSocket and visual checks separately from a split-image Jazzy round trip. Make the WebSocket shutdown check assert the child exit status. Test real deployment networking and supported architectures before replacing the default.
4. If consumers require `/joint_command`, version the mode, units and limits contract, wire the relevant SDF systems, and deliver the Rust dispatcher with a negative test for malformed input and motion tests for all three modes.

## 10-line summary

1. Use a hybrid design with a native simulator and optional Jazzy sidecar.
2. OSRF Harmonic used 629 MB. Its network-stalled build took 24m 37s, and an independent rerun took about 11m.
3. Jazzy used 1.51 GB and took 10m 12s with its base cached. Build-time direction is unresolved.
4. The ROS-free image passed 153 unit tests and the DART and sensor checks.
5. The native WebSocket delivered a scene, clock and poses. Its server segfaulted on SIGINT in 2 of 5 verifier runs.
6. The Jazzy sidecar delivered clock, joint states, sensors, odometry and TF.
7. Treat USD-style joint mode selection as a distinct application contract.
8. Add a Rust dispatcher when consumers require that single named command topic.
9. Keep the initial sidecar configuration in Gazebo.
10. Gate both native and split-image paths before changing the default deployment.
