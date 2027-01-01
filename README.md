<a name="gazebo"></a>

# gazebo

**[English](README.md)** | **[繁體中文](doc/README.zh-TW.md)** | **[简体中文](doc/README.zh-CN.md)** | **[日本語](doc/README.ja.md)**

Gazebo Harmonic runs on `ubuntu:24.04` without ROS. The unified asset conversion layer supplies
Gazebo’s SDF, URDF, and meshes. This repository consumes that output from
`models/` through `GZ_SIM_RESOURCE_PATH`.

The simulator and viewer form two layers. This repository runs the simulation
and owns the WebSocket protocol in the `stream` stage. The static
`gazebo_web_viewer` renders in the browser and its container requires no GPU.

<a name="official-image"></a>

## Differences from the official image

The [Dockerfile](Dockerfile) installs pinned Harmonic packages from `packages.osrfoundation.org`. Neither the host nor the simulator needs ROS.

Default external images use tag and digest pairs from `config/upstream-versions.json`. The weekly bot proposes digest updates by pull request. The bot pairs each `ros:jazzy` digest with a signed apt snapshot matching all installed Jazzy packages. The ROS example build checks versions before and after installation. OSRF may remove older packages from its index. If apt reports a missing version, check the Noble index and review the Dockerfile pins and `config/gazebo/harmonic.lock` together before rebuilding. The build stops without substituting newer packages.

| Area | Repository changes |
|---|---|
| Startup | Adds `gz-up`. The `gui`, `headless` and `stream` stages start idle. Compose enables X11 only for `gui`. |
| Simulation and streaming | Installs the `gz-harmonic` + `gz-launch7-cli` packages and supplies the WebSocket launch template used by the stream stage. |
| Development | Builds a non-root account aligned with the host UID/GID. The `test` service adds pytest, Bats, ShellCheck and Hadolint. |

<a name="prerequisites"></a>

## Prerequisites

- Linux with Docker Engine, the Compose plugin, and `just`.
- Git, Bash and Python 3 for checkout and launch scripts. The WebSocket smoke test also
  uses Node.js with npm on the host.
- An X11 display for the `gui` stage. Headless physics and the stream server run on CPU.

<a name="quick-start"></a>

## Quick start

Run `./script/checkout_identity.sh isolate` once per checkout before building
or starting containers. Build and start the stage, then launch the workload
with `exec`. Isolation fills in missing network settings in `.env.local`.
Each checkout gets its own `GZ_PARTITION` and a reserved `ROS_DOMAIN_ID`
from 1–101. Automatic allocation skips domain 73, the `mujoco_ros_io` default.
ROS 2 discovery defaults to `LOCALHOST`, and Gazebo Transport
uses the loopback interface (`GZ_IP=127.0.0.1`). Starting a container
through `just docker run` also fills in missing settings for existing
checkouts. Rebuild the stage image and recreate containers created before this change.


| Goal | Build | Start container | Launch workload |
|---|---|---|---|
| Run the simulation server | `just docker build -t headless` | `just docker run -t headless -d` | `just docker exec -t headless gz-up headless` |
| Open a development shell | `just docker build` | `just docker run` | Shell starts automatically |
| Open the Gazebo desktop interface | `just docker build -t gui` | `just docker run -t gui -d` | `just docker exec -t gui gz-up gui` |
| Serve the simulation over WebSocket | `just docker build -t stream` | `just docker run -t stream -d` | `just docker exec -t stream gz-up stream` |

`gz-up stream` forwards SIGINT and SIGTERM to its children and returns a non-zero exit status if a child fails during shutdown.

On WSL, set `GALLIUM_DRIVER=d3d12` and include the WSL library directory in `LD_LIBRARY_PATH`. The image’s `gz sim` command automatically preloads `libd3d12core.so` to keep it available through camera shutdown. This also works with `gz-up`, `docker exec` and `--entrypoint bash`.

Compose mounts the ROS workspace at `~/work` and the repository’s examples at
`/opt/gazebo/example`. To run the pendulum,
add the following line to the local `.env.local` file before starting a stage.

```dotenv
GZ_WORLD=/opt/gazebo/example/worlds/pendulum.sdf
```

Use `just docker stop` to stop the project and remove its viewer.
Use `multi_run -p` for multiple instances, with one checkout per instance.
The checkout defaults supply distinct ROS domains and Gazebo partitions.
Assign separate WebSocket and viewer ports. If you override the domains or
partitions in `.env.local`, keep them distinct for independent instances.
With `LOCALHOST`, all targets retain outbound access through Docker's bridge.
Fuel URLs still work for `GZ_WORLD`, and the development shell can download packages.
`devel`, `gui`, `headless` and `test` publish no ports. Only `stream` publishes
its WebSocket and viewer ports on host loopback. The viewer shares the simulator's
network namespace. Use `docker exec` or join a sidecar with `--network container:<sim>`.
IPC is private except for `gui`, which shares host IPC for X11.
All targets require `SUBNET` for a LAN `GZ_IP` or a nonempty `GZ_RELAY`.
To opt in to host networking and cross-host ROS 2, set `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET`
and the same explicitly chosen `ROS_DOMAIN_ID` on the participating simulator
and clients. To share Gazebo Transport topics across hosts, set the same
`GZ_PARTITION` and set `GZ_IP` on each participant to its own LAN IPv4 address.
For two-host discovery, set each participant’s `GZ_RELAY` to the other host’s
LAN IPv4 address. On both hosts, set `GZ_DISCOVERY_MSG_PORT=11317` and
`GZ_DISCOVERY_SRV_PORT=11318`. The relay addresses intermittent LAN multicast
discovery, and the dedicated UDP ports separate this session’s discovery
from processes using the default ports.
Recreate the simulator container after modifying `.env.local`.

Automatic ROS domain reservations in `/var/tmp` survive reboots while the
reservation links remain in place. Hosts with a 30-day cleanup policy for
`/var/tmp` can expire idle reservations. If another checkout claims your saved
domain, set an unused `ROS_DOMAIN_ID` explicitly in `.env.local` and recreate
the container. The allocator reclaims links to deleted checkouts. For checkouts
configured before this change, run `./script/checkout_identity.sh isolate` once
to save the existing reservation in `/var/tmp`. Stop the checkout's containers
before deleting it.
Set `GZ_ALLOW_SHARED_IDENTITY=1` for a controlled build or run on a shared name.

<a name="checkout-cleanup"></a>

### Checkout cleanup

Before deleting an isolated checkout, run `./script/checkout_identity.sh show`
after generating its Compose configuration to identify its project and image
repository. Run `just docker stop` in that checkout. If you also want to remove
its image tags, list them with `docker image ls <repository>`, using the full
repository shown by `show` without `:<stage>`. Remove the specific tags with
`docker image rm <repository>:<stage>`.

<a name="models"></a>

## Local models and meshes

For a URDF reference such as `package://my_robot/meshes/body.dae`, put the
file at `models/my_robot/meshes/body.dae`. Gazebo rewrites the URI to
`model://my_robot/meshes/body.dae`. The parent of `my_robot` must be in the
colon-separated `GZ_SIM_RESOURCE_PATH` for both Gazebo and the WebSocket
server. Compose includes `/opt/gazebo/models` and `/opt/gazebo/example/worlds` by default.

Copy `setup.gazebo_sample.toml` to `setup.local.toml` before isolating a
fresh checkout to mount the workspace's `sim_asset/` read-only. If you
already use a local setup file, merge the sample settings and retain your
image and project sections. Create the asset directory before starting a
container. `MODEL_PATH` resolves relative `GZ_WORLD` paths in the asset mount.
The pre-run hook creates the Gazebo Fuel, GUI and log directories and the ROS
log directory as your host user. You can also run `./script/init_gazebo_dirs.sh`
to create them explicitly.

<a name="cache-layout"></a>

## Cache and log layout

The default [setup.toml](setup.toml) uses bind mounts for these directories.
Check `WS_PATH` in `.env.generated` for the actual host root. Checkouts that
resolve to the same workspace share these directories even if their Compose
projects are distinct. The host directories persist after `just docker stop`.

| Host directory | Container directory | Purpose |
|---|---|---|
| `${WS_PATH}/gz-sim/fuel` | `~/.gz/fuel` | Gazebo Fuel asset cache |
| `${WS_PATH}/gz-sim/gui` | `~/.gz/gui` | Gazebo GUI settings |
| `${WS_PATH}/gz-sim/log` | `~/.gz/sim/log` | Gazebo simulation logs |
| `${WS_PATH}/ros/log` | `~/.ros/log` | ROS logs |

<a name="browser-viewer"></a>

## Browser viewer

`just docker run -t stream -d` starts the sidecar at
`http://127.0.0.1:5173/`. The viewer connects after you run
`just docker exec -t stream gz-up stream`. The hook pins
`ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc3`. Set `GZ_VIEWER_IMAGE` in
the shell to use a locally built viewer image, or set
`GZ_SKIP_STREAM_POST_RUN=1` to manage the viewer separately.

Copy `config/host.yaml.example` to `config/host.yaml` to set
`stream.ports.ws` or `stream.ports.serve`, and in `SUBNET` mode the
browser-facing `network.public_ip`.
Use a local browser or an SSH tunnel in `LOCALHOST` mode. Recreate the container after changing ports.
The viewer renders the scene, poses and meshes locally with gzweb and WebGL.
For a 60 fps target, use a browser with hardware-accelerated WebGL and a GPU.
Software WebGL can render the scene at a lower frame rate.

The browser viewer renders the scene from WebSocket data. It cannot show
Gazebo's desktop menus or panels and has no `livestream.ui: ui` mode. Use the
`gui` stage for the desktop interface.

<a name="launcher"></a>

## Launcher configuration

Set workload variables in `.env.local`. The detached stream startup passes
the host configuration to `gz-up`. Its environment takes precedence over
host YAML for the WebSocket port, auth key, publication rate and physics engine.

| Variable | Default | Purpose |
|---|---|---|
| `GZ_WORLD` | `empty.sdf` | World SDF path, installed name, or Fuel URL |
| `GZ_RUN` | `1` | Start running with `1` or paused with `0` |
| `GZ_VERBOSE` | `3` | Gazebo verbosity from 0 to 4 |
| `GZ_PHYSICS_ENGINE` | Unset | Physics engine, such as `dart` or `bullet-featherstone` |
| `GZ_SIM_EXTRA_ARGS` | Unset | Whitespace-separated arguments for `gz sim` |
| `GZ_WS_PORT` | `9002` | WebSocket port, 1–65535 without leading zeros |
| `GZ_WS_PUBLICATION_HZ` | `120` | Maximum WebSocket publication rate |
| `GZ_WS_MAX_CONNECTIONS` | `-1` | `-1` is unlimited. Harmonic counts established sockets, including idle ones, and checks the limit on message receipt. If over the limit, it closes the sending client with code `1008` and reason `max_connections`. With a limit of `1`, an idle newcomer can connect, cause the existing viewer to be closed on its next message, and then exchange messages itself. |
| `GZ_WS_AUTH_KEY` | Unset | Client authorization key |
| `GZ_WS_ADMIN_AUTH_KEY` | Unset | Administrator authorization key |
| `GZ_WS_WAIT_TIMEOUT` | `120` | Seconds to wait for the world before starting the WebSocket server |

<a name="ros-bridge"></a>

### ROS bridge

[gazebo_ros_io v0.1.0-rc3](https://github.com/ycpss91255-lab/gazebo_ros_io/releases/tag/v0.1.0-rc3) · From the repository root on Linux with Docker, load the reviewed image references, pull both images by digest, then run the example.

```bash
source script/ci/ros_io.sh
docker pull "$ROS_LAYER_IMAGE"
docker pull "$ROS_SIDECAR_IMAGE"
bash script/ci/ros_example.sh
```

By default (`LOCALHOST`), the simulator uses `--network bridge` with no published ports, so it can still download Fuel assets. The sidecar and ROS clients share its network with `--network container:<sim>` or `docker exec`. The sidecar restricts Fast DDS to loopback. Set `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` to use host networking for all three.

The script checks domain isolation, starts the layer and Jazzy sidecar, then builds and tests both packages with colcon. It reads `/joint_states`, subscribes to `/camera/image` and publishes `/cmd_vel`. Look for `[FRAME OK]` at 640×480 and motion over 0.05 m. The script removes the containers on exit.

<a name="driver"></a>

## Driver configuration

Start an idle container with `just docker run -t headless -d`, then run
`just run scene example/camera_bot.yaml` from the checkout. The checkout can
be the workspace root or live at `<workspace>/src/gazebo`.
`GZ_SCENE_STAGE` defaults to `headless`. Set it to `stream` when running the
scene in an existing stream container. Use `--driver file.py`
to load one `GzDriver` subclass. Set its `WORLD` to override the scene argument.
The driver calls `setup(world_name)`, `main()`, and `shutdown()`.

A scene can be a world SDF or YAML with `robot`, `objects`, and `environment`.
Specify pose XYZ in meters and RPY in degrees. Objects support `count`,
`spacing`, and `mobility` (`static` or `dynamic`). Resolve relative model
paths and `package://` URIs through the colon-separated `MODEL_PATH`.
Author sensors in SDF. The scene loader rejects a `sensors` key.

The portable `spawn_overrides` mapping supports one boolean key, `visible`,
on both robots and objects. It defaults to `true`. Set `visible: false` to
omit the instance's visuals while keeping its collisions, joints, and sensors.
Unknown override keys raise an error.

```yaml
environment:
  ground_plane: true
  ground_overrides:
    size: [20, 15]
  light:
    direction: [-0.4, 0.2, -1]
    spawn_overrides:
      intensities: 1.2
      colors: [1, 0.9, 0.8]
```

Both the sun and ground default to enabled. Set `light` or `ground_plane` to
`false` to disable either. In `light`, use `intensity` (nonnegative), `color`
(diffuse RGB from 0 to 1) and `direction` (nonzero XYZ ray vector).
Nested `spawn_overrides` keys `intensities`, `colors` and `direction` take
precedence. Set `visible: false` there to omit the light or under
`ground_overrides` to hide only the ground visuals.

Ground `size` in meters sets the plane dimensions (collision remains infinite).
Add a third value for a solid box with its top at Z = 0. To replace the plane,
swap `size` for `usd_path: models/floor`. This compatibility key selects a local
SDF model using the same roots as the robot. Remote URIs are rejected.
SDF has no equivalent for `angle`/`angles` (angular diameter), `labels`,
`taxonomy` or USD `scales`. These keys raise an error.

Set `physics_engine` in `config/host.yaml` or set `GZ_PHYSICS_ENGINE` to
request a specific engine. Gazebo validates the library it loads at boot.
Both `gz-up` and the scene driver exit with an error when verification fails.
Explicit engine selection enables Gazebo debug logging during startup.

[ROS 2 examples](example/ros2/README.md)

<a name="external-io"></a>

### External I/O layers

Set `GZ_IO_PLUGIN=my_io:attach` in `.env.local` and list Python
directories in `GZ_IO_PLUGIN_PATH`, separated by colons. Before unpausing,
the driver calls `attach(world_name, model_name, config)` once per run.
API v1 provides sensor, joint and TF topics, network identity and a writable
`io_dir`. It defaults
to temporary storage. Use the [optional setup overlay](config/io.setup.toml)
to share `GZ_IO_DIR` with a sidecar. Plugin failures stop the run.

Mount the plugin directory or copy it into a derived image. Pin the
headless image by the digest in the release notes. Write sidecar files with `write_io_file` and call `mark_ready()`
last. See the [I/O contract](doc/io-plugin.md) for mounting and cleanup.

<a name="io-versioning"></a>

#### Versioning

Adding a sensor `kind` or an optional `config` key keeps `api_version` at 1.
Plugins must warn and skip unknown kinds, then continue. Only incompatible
changes bump the version, such as removing or renaming a key or `Sensor`
field, changing a field's type or meaning, redefining a kind, or changing
the once-per-run call, cleanup order or `ready` marker contents.

Current v1 kinds include
`rgb`, `depth`, `lidar_2d`, `lidar_3d`, `imu`, `joint_state`, `cmd_vel`,
`camera_info`, `joint_command`, `clock`, `tf`.

The shipped gz-sim 8.16.0 honors valid PosePublisher `<topic>` values.
Discovery reports `links` as `/links` and adds `/links_static` when
`static_publisher` is enabled. Invalid topics raise `ValueError` during discovery.

<a name="stopping-a-driver"></a>

### Stopping a driver script

Press Ctrl+C in the interactive terminal running `just run scene` to stop
the scene. If the exec client is terminated, the driver can keep running in
the container. For a session you need to stop from another terminal, record
the PID at startup. For example, with an idle headless container running:

```bash
just docker exec -t headless -T -- bash -ec '
  if [[ ! -f script/run_scene.sh ]]; then cd src/gazebo; fi
  echo "$$" > /tmp/gazebo-driver.pid
  exec bash script/run_scene.sh /opt/gazebo/example/worlds/pendulum.sdf
'
```

From another host terminal in the same checkout, signal the driver inside
the same container. Use the PID file only for the current session.

```bash
just docker exec -t headless -T -- bash -ec 'kill -INT "$(cat /tmp/gazebo-driver.pid)"'
```

The driver handles SIGINT and shuts down the Gazebo processes it started,
leaving the container available for another scene. Use `just docker stop`
to stop the whole checkout's project and remove its viewer.

<a name="python-output"></a>

### Python output API

In a driver, call `out = self.setup_output()` and
`out.register(callback, kinds=["rgb"])`, then call `self.step_output(out)`
from your loop. The driver uses world statistics to supply the readout time
and iteration. If you dispatch manually, call `out.step(stamp, physics_step=step)`
with a simulation timestamp in seconds and the corresponding iteration. A callback receives
`Frame(name, kind, stamp, data, physics_step, stamp_estimated)`. Kinds include
RGB uint8 (H,W,3), depth float32 (H,W), joint state, IMU (quaternion w,x,y,z),
and 2D or 3D lidar. Use `GZ_OUTPUT_MODE=python` (default).

Gazebo sensor messages with a header timestamp report that sample time with
`stamp_estimated=False` and derive `physics_step` from the sample timestamp
and the world's fixed `max_step_size`. This conversion assumes Gazebo starts
at simulation time zero and keeps the configured step size. A negative or
misaligned sensor timestamp raises `ValueError`. Readers that
supply only data require both a readout timestamp and iteration, and their
frames have `stamp_estimated=True`.

The equivalent fields are part of [Isaac's Python callback API](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/framework/isaac_devkit/output_hub.py#L41-L49).
Browser metadata is N/A for this comparison. The reference viewer configures
an HTML video element for the incoming WebRTC media in
[`packages/stream-core/src/buildStreamConfig.js:44`](https://github.com/ycpss91255-lab/omniverse_web_viewer/blob/364b39af9ab3d3aef08a42364c202cf1cfeb9547/packages/stream-core/src/buildStreamConfig.js#L44).


<a name="container-permissions"></a>

## Container permissions

Gazebo runs as a non-root user with the host UID. The default leaves Docker
privileged mode disabled. Add a device mapping to `setup.local.toml` if
your workload needs a specific device.

```toml
[[devices.bindings]]
path = "/dev/video0:/dev/video0"
```

<a name="smoke-tests"></a>

## Smoke tests

Run `just docker build -t test` for build-time checks,
`just docker run -t test -- bash script/ci/unit.sh` for Python tests, and
`bash script/ci/stream_smoke.sh` for the WebSocket integration test.
See [TEST.md](doc/test/TEST.md) and [organization setup](doc/ORG_SETUP.md).

Run `bash script/ci/gui_runtime.sh` to verify that Gazebo renders the pendulum world under Xvfb with software OpenGL. The script saves the GUI screenshot and logs to `.demo-artifacts/gui-runtime/`. CI uploads them as the `gazebo-gui-runtime` artifact.

Install Python 3, pytest, NumPy, and PyYAML to run the hosted checks locally.
Run `./script/test --changed` to select checks from the merge base with
`origin/main`, including uncommitted changes, or `./script/test --all` to run
all hosted checks. Set `GZ_TEST_BASE` to compare against another ref.
The command lists the selected groups and runs the Python unit and README
checks locally. The build, Bats, and integration groups run in CI.

Enable the optional pre-push hook with `git config core.hooksPath .githooks`.
It runs `script/test --changed` on the commits being pushed in a temporary
worktree.
For a new branch, the hook uses the remote’s local main tracking ref and
falls back to `origin/main`.

See [Gazebo physics tests](https://github.com/ycpss91255-lab/gazebo_physics_test) for reproducible physics experiments and comparisons with Isaac Sim and MuJoCo.

CI scans tracked text outside `.base` for names configured in the
`FORBIDDEN_NAMES` organization secret. If the list is empty, CI skips the scan
only on `pull_request` runs from forks or with `dependabot[bot]` as the actor.
The Dependabot skip is temporary until Dependabot can read the secret
(ycpss91255-lab/.github#119).

<a name="release-tags"></a>

## Release tags

Pushing a tag that starts with `v` runs CI. Only `vX.Y.Z` and `vX.Y.Z-rcN` can start the release job after CI passes. A malformed tag fails CI.

<a name="release-promotion"></a>

## Promoting a release candidate

Push a `vX.Y.Z-rcN` tag and wait for its Main CI/CD run to succeed. Then push `vX.Y.Z` on a commit with the same Git tree as the highest-numbered RC for that version. If the tree changes, push a new RC with a higher number and wait for CI again.

<a name="upstream-version-tracking"></a>

## Upstream version tracking

The **Bot: Gazebo Upstream Versions** workflow runs every Monday at 05:17 UTC.
It compares Docker Hub digests for `osrf/ros:jazzy-desktop-full` and its tag
variants, OSRF's Noble amd64 `gz-harmonic` and `libgz-sim8` candidates, and
the ROS Noble amd64 `ros-jazzy-ros-gz` candidate. The simulator uses the OSRF packages. The ROS vendor versions are tracked for comparison.

The bot keeps one tracking issue and closes it when upstream matches again.
Review the bot’s image digest PR separately from package changes. Update package pins and the reviewed baseline together. Local previews require Docker Buildx. Run `python3 script/ci/track_upstream.py run --dry-run` to preview locally,
or dispatch the workflow with its dry-run option enabled.

<a name="pr-checklist"></a>

## PR checklist

See the [contribution guide](CONTRIBUTING.md) for GUI acceptance and CI maintenance (Traditional Chinese).

- Record the pendulum demo locally with `bash script/ci/record_demo.sh`.
- Attach `.demo-artifacts/demo.mp4` with `gh pr create --attach` or
  `gh pr edit --attach`. See the [recording and attachment commands](doc/test/TEST.md#pr-demo-recording).
