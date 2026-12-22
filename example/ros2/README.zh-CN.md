<a name="ros-example"></a>

# ROS 2 Jazzy 示例

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

Python 和 C++ 软件包均提供 `cmd_vel_publisher` 和 `camera_subscriber`。

<a name="topics"></a>

## 话题

| Topic | Type | Parameter |
|---|---|---|
| `/camera_bot/camera/color/image_raw` | `sensor_msgs/msg/Image` | `camera_topic` |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | `cmd_vel_topic` |

<a name="build-test"></a>

## 构建与测试

从 Gazebo 仓库根目录运行。脚本会在 `ros:jazzy` 内构建两个软件包并运行 colcon 测试。

```bash
bash script/ci/ros_example.sh
```

<a name="run"></a>

## 连接 Gazebo

启动 headless 容器后运行 `just run scene example/camera_bot.yaml`。在另一个终端从仓库根目录启动以下桥接容器。在每个 Jazzy 客户端加载工作区的 `install/setup.bash`，并使用 `.env.local` 的域和发现范围。

若在同一主机的另一个容器中运行 Jazzy 客户端，也请使用 `--network host --ipc host --env-file .env.local`。仅与可信的容器共享主机 IPC。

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

订阅节点以 `[FRAME OK]` 显示宽度和高度。可通过 ROS 参数 `camera_topic` 和 `cmd_vel_topic` 更改话题。

[Apache-2.0](LICENSE)
