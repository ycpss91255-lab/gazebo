# gazebo

**[English](README.md)** | **[繁體中文](doc/README.zh-TW.md)** | **[简体中文](doc/README.zh-CN.md)** | **[日本語](doc/README.ja.md)**

ROS 2 Jazzy and Gazebo Harmonic in a development container based on
`osrf/ros:jazzy-desktop-full`. The unified asset conversion layer supplies
Gazebo’s SDF, URDF, and meshes. This repository consumes that output from
`models/` through `GZ_SIM_RESOURCE_PATH`.

The simulator and viewer form two layers. This repository runs the simulation
and owns the WebSocket protocol in the `stream` stage. The static
`gazebo_web_viewer` renders in the browser and its container requires no GPU.

## Prerequisites

- Linux with Docker Engine, the Compose plugin, and `just`.
- An X11 display for the `gui` stage. Headless physics and the stream server run on CPU.

## Quick start

Run `./script/checkout_identity.sh isolate` once per checkout before building
or starting containers. Build and start the stage, then launch the workload
with `exec`.


| Goal | Build | Start container | Launch workload |
|---|---|---|---|
| Run the simulation server | `just docker build -t headless` | `just docker run -t headless -d` | `just docker exec -t headless gz-up headless` |
| Open a development shell | `just docker build` | `just docker run` | Shell starts automatically |
| Open the Gazebo desktop interface | `just docker build -t gui` | `just docker run -t gui -d` | `just docker exec -t gui gz-up gui` |
| Serve the simulation over WebSocket | `just docker build -t stream` | `just docker run -t stream -d` | `just docker exec -t stream gz-up stream` |

Compose mounts the ROS workspace at `~/work` and the repository’s examples at
`/opt/gazebo/example`. To run the pendulum,
add the following line to the local `.env.local` file before starting a stage.

```dotenv
GZ_WORLD=/opt/gazebo/example/worlds/pendulum.sdf
```

Use `just docker stop` to stop the project and remove its viewer.
Use `multi_run -p` for multiple instances, with one checkout per instance.
Give each instance a distinct `GZ_PARTITION` and `ROS_DOMAIN_ID` in `.env.local`,
and assign separate WebSocket and viewer ports. Set
`GZ_ALLOW_SHARED_IDENTITY=1` for a controlled build or run on a shared name.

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

## Browser viewer

`just docker run -t stream -d` starts the sidecar at
`http://127.0.0.1:5173/`. The viewer connects after you run
`just docker exec -t stream gz-up stream`. The hook pins
`ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0`. Set `GZ_VIEWER_IMAGE` in
the shell to use a locally built viewer image, or set
`GZ_SKIP_STREAM_POST_RUN=1` to manage the viewer separately.

Copy `config/host.yaml.example` to `config/host.yaml` to set the browser-facing
`network.public_ip` and `stream.ports.ws` or `stream.ports.serve`.
Keep the simulation container on the host network for Gazebo Transport discovery.
The viewer renders the scene, poses and meshes locally with gzweb and WebGL.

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
| `GZ_BRIDGE_CONFIG` | Unset | Bridge YAML path inside the container |
| `GZ_WS_PORT` | `9002` | WebSocket port, 1–65535 without leading zeros |
| `GZ_WS_PUBLICATION_HZ` | `60` | Maximum WebSocket publication rate |
| `GZ_WS_MAX_CONNECTIONS` | `-1` | Connection limit, with `-1` for unlimited |
| `GZ_WS_AUTH_KEY` | Unset | Client authorization key |
| `GZ_WS_ADMIN_AUTH_KEY` | Unset | Administrator authorization key |
| `GZ_WS_WAIT_TIMEOUT` | `120` | Seconds to wait for the world before starting the WebSocket server |

### ROS bridge

Add `GZ_BRIDGE_CONFIG=/opt/gazebo/example/ros_gz_bridge/clock.yaml` to `.env.local`
to run `ros_gz_bridge parameter_bridge` alongside Gazebo. The example
bridges simulation time from Gazebo to ROS. With the world running, check
it from a shell with the ROS environment sourced.

```bash
ros2 topic echo /clock --once
```

## Smoke tests

Run `just docker build -t test` for build-time checks,
`just docker run -t test -- bash script/ci/unit.sh` for Python tests, and
`bash script/ci/stream_smoke.sh` for the WebSocket integration test.
See [TEST.md](doc/test/TEST.md) and [organization setup](doc/ORG_SETUP.md).

## PR checklist

- Record the pendulum demo locally with `bash script/ci/record_demo.sh`.
- Attach `.demo-artifacts/demo.mp4` with `gh pr create --attach` or
  `gh pr edit --attach`. See the [recording and attachment commands](doc/test/TEST.md#pr-demo-recording).
