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

Before starting the Gazebo container, set `GZ_IO_PLUGIN=gz_devkit.ros_bridge:setup` in `.env.local`. Start the scene with `just run scene example/camera_bot.yaml`. From the Gazebo checkout, run `just docker exec -t headless printenv ROS_DOMAIN_ID ROS_AUTOMATIC_DISCOVERY_RANGE` to read the running simulator’s settings. In each Jazzy terminal, source the built workspace’s `install/setup.bash`, then enter those settings and run one of the nodes below. The checkout defaults to its own domain and `LOCALHOST`. Clients on another host require the same chosen domain and `SUBNET` on both the client and in the simulator’s `.env.local`. Recreate the container after editing the file.

```bash
read -r -p 'ROS_DOMAIN_ID: ' ROS_DOMAIN_ID
read -r -p 'ROS_AUTOMATIC_DISCOVERY_RANGE: ' ROS_AUTOMATIC_DISCOVERY_RANGE
export ROS_DOMAIN_ID ROS_AUTOMATIC_DISCOVERY_RANGE

ros2 run example_app_py camera_subscriber
ros2 run example_app_py cmd_vel_publisher
```

The subscriber logs `[FRAME OK]` with the width and height. Set `camera_topic` and `cmd_vel_topic` with ROS parameters to use other topics.

[Apache-2.0](LICENSE)
