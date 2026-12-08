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

启动 Gazebo 容器前，在 `.env.local` 中设置 `GZ_IO_PLUGIN=gz_devkit.ros_bridge:setup`。用 `just run scene example/camera_bot.yaml` 启动场景。在已构建软件包的 Jazzy 工作区加载 `install/setup.bash`，并在两个终端中分别运行节点。终端和模拟器须使用相同的 `ROS_DOMAIN_ID`。

```bash
ros2 run example_app_py camera_subscriber
ros2 run example_app_py cmd_vel_publisher
```

订阅节点以 `[FRAME OK]` 显示宽度和高度。可通过 ROS 参数 `camera_topic` 和 `cmd_vel_topic` 更改话题。

[Apache-2.0](LICENSE)
