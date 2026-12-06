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

| Goal | Build | Run |
|---|---|---|
| Run the simulation server | `just docker build -t headless` | `just docker run -t headless -d` |
| Open a development shell | `just docker build` | `just docker run` |
| Open the Gazebo desktop interface | `just docker build -t gui` | `just docker run -t gui` |
| Serve the simulation over WebSocket | `just docker build -t stream` | `just docker run -t stream -d` |

Compose mounts the ROS workspace at `~/work` and the repository’s examples at
`/opt/gazebo/example`. To run the pendulum,
add the following line to the local `.env.local` file before starting a stage.

```dotenv
GZ_WORLD=/opt/gazebo/example/worlds/pendulum.sdf
```

Use `just docker stop` to stop the project.

## Local models and meshes

For a URDF reference such as `package://my_robot/meshes/body.dae`, put the
file at `models/my_robot/meshes/body.dae`. Gazebo rewrites the URI to
`model://my_robot/meshes/body.dae`. The parent of `my_robot` must be in the
colon-separated `GZ_SIM_RESOURCE_PATH` for both Gazebo and the WebSocket
server. Compose includes `/opt/gazebo/models` and `/opt/gazebo/example/worlds` by default.

## Browser viewer

Start the `stream` stage and point [gazebo_web_viewer](https://github.com/ycpss91255-lab/gazebo_web_viewer)
at `ws://<simulation-host>:9002`. Use an address the browser can reach and keep
the simulation container on the host network for Gazebo Transport discovery.
The viewer renders the scene, poses and meshes locally with gzweb and WebGL.

## Launcher configuration

Set these variables in `.env.local`. WebSocket settings apply to the `stream` stage.

| Variable | Default | Purpose |
|---|---|---|
| `GZ_WORLD` | `empty.sdf` | World SDF path, installed name, or Fuel URL |
| `GZ_RUN` | `1` | Start running with `1` or paused with `0` |
| `GZ_VERBOSE` | `3` | Gazebo verbosity from 0 to 4 |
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

Run `just docker build -t test` for build-time checks and
`bash script/ci/stream_smoke.sh` for the WebSocket integration test.
See [TEST.md](doc/test/TEST.md) and [organization setup](doc/ORG_SETUP.md).

## PR checklist

- Record the pendulum demo locally with `bash script/ci/record_demo.sh`.
- Attach `.demo-artifacts/demo.mp4` with `gh pr create --attach` or
  `gh pr edit --attach`. See the [recording and attachment commands](doc/test/TEST.md#pr-demo-recording).
