<a name="ros-example"></a>

# ROS 2 Jazzy examples

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

Both the Python and C++ packages provide `cmd_vel_publisher` and `camera_subscriber`.

<a name="topics"></a>

## Topics

| Topic | Type | Parameter |
|---|---|---|
| `/camera/image` | `sensor_msgs/msg/Image` | `camera_topic` (default `/camera_bot/camera/color/image_raw`; pass `--ros-args -p camera_topic:=/camera/image`) |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | `cmd_vel_topic` |

<a name="build-test"></a>

## Build and test

[gazebo_ros_io v0.1.0-rc3](https://github.com/ycpss91255-lab/gazebo_ros_io/releases/tag/v0.1.0-rc3) · From the repository root on Linux with Docker, load the reviewed image references, pull both images by digest, then run the example.

```bash
source script/ci/ros_io.sh
docker pull "$ROS_LAYER_IMAGE"
docker pull "$ROS_SIDECAR_IMAGE"
bash script/ci/ros_example.sh
```

The script checks domain isolation, starts the layer and Jazzy sidecar, then builds and tests both packages with colcon. It reads `/joint_states`, subscribes to `/camera/image` and publishes `/cmd_vel`. Look for `[FRAME OK]` at 640×480 and motion over 0.05 m. The script removes the containers on exit.

<a name="run"></a>

## Run with Gazebo

The model publishes `/camera_bot/camera/color/image_raw` on Gazebo Transport. The layer maps it to `/camera/image` on ROS. Both clients retain their original defaults. The runner passes `--ros-args -p camera_topic:=/camera/image` to the Python subscriber and runs the C++ velocity publisher.

By default (`LOCALHOST`), the simulator uses `--network bridge` with no published ports, so it can still download Fuel assets. The sidecar and ROS clients share its network with `--network container:<sim>` or `docker exec`. The sidecar restricts Fast DDS to loopback. Set `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` to use host networking for all three.

The runner mounts the checkout read-only at `/repo` and shares `GZ_IO_DIR=/io` read-only on the sidecar. Keep `--ipc=none` for rc3. Fast DDS may log shared memory errors while UDP delivery works. The separate Jazzy build container needs network access for the XML schema test.

[Apache-2.0](LICENSE)
