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

Start `just run scene example/camera_bot.yaml` with the headless container running. In another terminal at the repository root, start the bridge below. In each Jazzy client terminal, source the built workspace’s `install/setup.bash` and use the domain and discovery range from `.env.local`.

For a Jazzy client in another container on this host, use `--network host --ipc host --env-file .env.local` there too. Only share host IPC with trusted containers.

```bash
docker build -t gazebo:bridge script/ci/ros
docker run --rm --network host --ipc host --env-file .env.local \
  -v "$PWD/example/ros_gz_bridge:/bridge:ro" gazebo:bridge \
  ros2 run ros_gz_bridge parameter_bridge --ros-args -p config_file:=/bridge/camera_bot.yaml
```

```bash
read -r -p 'ROS_DOMAIN_ID: ' ROS_DOMAIN_ID
read -r -p 'ROS_AUTOMATIC_DISCOVERY_RANGE: ' ROS_AUTOMATIC_DISCOVERY_RANGE
export ROS_DOMAIN_ID ROS_AUTOMATIC_DISCOVERY_RANGE

ros2 run example_app_py camera_subscriber
ros2 run example_app_py cmd_vel_publisher
```

The subscriber logs `[FRAME OK]` with the width and height. Set `camera_topic` and `cmd_vel_topic` with ROS parameters to use other topics.

[Apache-2.0](LICENSE)
