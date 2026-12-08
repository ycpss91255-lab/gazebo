# Architecture

Gazebo Harmonic and ROS 2 Jazzy run in the simulator container. The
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
