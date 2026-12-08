<a name="ros-example"></a>

# ROS 2 Jazzy examples

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

Both the Python and C++ packages provide `cmd_vel_publisher` and `camera_subscriber`.

<a name="topics"></a>

## Topics

| Topic | Type | Parameter |
|---|---|---|
| `/camera_bot/camera/color/image_raw` | `sensor_msgs/msg/Image` | `camera_topic` |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | `cmd_vel_topic` |

<a name="build-test"></a>

## Build and test

Run from the Gazebo repository root. The script builds both packages and runs the colcon tests in `ros:jazzy`.

```bash
bash script/ci/ros_example.sh
```

<a name="run"></a>

## Run with Gazebo

Set `GZ_IO_PLUGIN=gz_devkit.ros_bridge:setup` in `.env.local` before starting the Gazebo container. Start the scene with `just run scene example/camera_bot.yaml`. In a Jazzy workspace with these packages built, source `install/setup.bash` and use a terminal for each node. Set the same `ROS_DOMAIN_ID` in both terminals and the simulator.

```bash
ros2 run example_app_py camera_subscriber
ros2 run example_app_py cmd_vel_publisher
```

The subscriber logs `[FRAME OK]` with the width and height. Set `camera_topic` and `cmd_vel_topic` with ROS parameters to use other topics.

[Apache-2.0](LICENSE)
