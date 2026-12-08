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

启动 Gazebo 容器前，在 `.env.local` 设置 `GZ_IO_PLUGIN=gz_devkit.ros_bridge:setup`，再用 `just run scene example/camera_bot.yaml` 启动场景。在 Gazebo 工作副本执行 `just docker exec -t headless printenv ROS_DOMAIN_ID ROS_AUTOMATIC_DISCOVERY_RANGE`，查看运行中仿真器的设置。在每个 Jazzy 终端加载已构建工作区的 `install/setup.bash`，输入相同的设置，再各自运行一个节点。工作副本默认使用专用的域及 `LOCALHOST`。若客户端在另一台主机，请在客户端和仿真端的 `.env.local` 设置相同的域及 `SUBNET`，修改文件后重新创建容器。

```bash
read -r -p 'ROS_DOMAIN_ID: ' ROS_DOMAIN_ID
read -r -p 'ROS_AUTOMATIC_DISCOVERY_RANGE: ' ROS_AUTOMATIC_DISCOVERY_RANGE
export ROS_DOMAIN_ID ROS_AUTOMATIC_DISCOVERY_RANGE

ros2 run example_app_py camera_subscriber
ros2 run example_app_py cmd_vel_publisher
```

订阅节点以 `[FRAME OK]` 显示宽度和高度。可通过 ROS 参数 `camera_topic` 和 `cmd_vel_topic` 更改话题。

[Apache-2.0](LICENSE)
