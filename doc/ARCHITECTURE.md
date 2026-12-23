# Architecture

The Ubuntu simulator runs OSRF Gazebo Harmonic without ROS. Jazzy runs in a separate container. The
`gui`, `headless`, and `stream` stages start idle. An operator starts
the workload with `gz-up` or a Python scene driver. The `gui` stage
uses X11, while `headless` and `stream` run the simulation server without
the native GUI.

In the `stream` stage, `gz-up` starts the Harmonic WebSocket server after
the world advertises its scene service. Gazebo serves scene geometry, mesh
assets, and dynamic poses over that socket. The separate
`gazebo_web_viewer` container serves a static browser application, which
connects to Gazebo and renders the scene with WebGL. The detached stream
run hook starts the viewer, and the stop hook removes the corresponding
project's viewer.

Python scene drivers read sensor data over Gazebo Transport. A configured
I/O plugin can bridge that data to ROS. The unified asset conversion layer
supplies SDF, URDF, and meshes, which Gazebo resolves through
`GZ_SIM_RESOURCE_PATH`.

See the [operator guide](../README.md) for startup commands and the
[viewer image decision](adr/0002-viewer-image.md) for deployment details.

## ROS example with [gazebo_ros_io v0.1.0-rc1](https://github.com/ycpss91255-lab/gazebo_ros_io/releases/tag/v0.1.0-rc1)

From the repository root on Linux, load the pins, pull the layer and sidecar with Docker, then run the example.

```bash
source script/ci/ros_io.sh
docker pull "$ROS_LAYER_IMAGE"
docker pull "$ROS_SIDECAR_IMAGE"
bash script/ci/ros_example.sh
```

The layer loads `gz_ros_io:plugin` before unpause. The sidecar reads the session manifest and generated mappings, including `/clock` and `/camera/image`. The runner tests both Jazzy packages with colcon, checks `/joint_states` and a 640×480 frame, and requires `/cmd_vel` to move the robot more than 0.05 m.
