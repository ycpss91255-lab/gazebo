<a name="ros-example"></a>

# ROS 2 Jazzy 示例

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

Python 和 C++ 软件包均提供 `cmd_vel_publisher` 和 `camera_subscriber`。

<a name="topics"></a>

## 话题

| Topic | Type | Parameter |
|---|---|---|
| `/camera/image` | `sensor_msgs/msg/Image` | `camera_topic`（默认值为 `/camera_bot/camera/color/image_raw`，需传入 `--ros-args -p camera_topic:=/camera/image`） |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | `cmd_vel_topic` |

<a name="build-test"></a>

## 构建与测试

[gazebo_ros_io v0.1.0-rc3](https://github.com/ycpss91255-lab/gazebo_ros_io/releases/tag/v0.1.0-rc3) · 请在装有 Docker 的 Linux 主机上，从仓库根目录加载已审核的镜像设置，按摘要拉取两个镜像，再运行示例。

```bash
source script/ci/ros_io.sh
docker pull "$ROS_LAYER_IMAGE"
docker pull "$ROS_SIDECAR_IMAGE"
bash script/ci/ros_example.sh
```

脚本会检查域隔离，启动仿真层与 Jazzy 边车容器，再用 colcon 构建并测试两个包。它会读取 `/joint_states`、订阅 `/camera/image` 并发布 `/cmd_vel`。请确认 `[FRAME OK]` 显示 640×480 且位移超过 0.05 米。退出时脚本会移除容器。

<a name="run"></a>

## 连接 Gazebo

模型通过 Gazebo Transport 发布 `/camera_bot/camera/color/image_raw`，插件将它映射到 ROS 的 `/camera/image`。两个客户端保留原默认值。脚本会将 `--ros-args -p camera_topic:=/camera/image` 传给 Python 订阅程序，并运行 C++ 速度发布程序。

默认的 `LOCALHOST` 模式下，模拟器使用 `--network bridge`，不对外开放端口，仍可从 Fuel 下载模型。边车和 ROS 客户端通过 `--network container:<sim>` 或 `docker exec` 共享模拟器的网络命名空间。边车将 Fast DDS 限制在回环接口。设置 `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` 后，三者均使用主机网络。

脚本将仓库以只读方式挂载到 `/repo`，边车容器的 `GZ_IO_DIR=/io` 也为只读。rc3 需要 `--ipc=none`。即使 UDP 传输正常，Fast DDS 仍可能显示共享内存错误。独立的 Jazzy 构建容器需要联网验证 XML 架构。

[Apache-2.0](LICENSE)
