<a name="ros-example"></a>

# ROS 2 Jazzy 範例

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

Python 與 C++ 套件皆提供 `cmd_vel_publisher` 和 `camera_subscriber`。

<a name="topics"></a>

## 主題

| Topic | Type | Parameter |
|---|---|---|
| `/camera_bot/camera/color/image_raw` | `sensor_msgs/msg/Image` | `camera_topic` |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | `cmd_vel_topic` |

<a name="build-test"></a>

## 建置與測試

從 Gazebo 儲存庫根目錄執行。指令會在 `ros:jazzy` 內建置兩個套件並執行 colcon 測試。

```bash
bash script/ci/ros_example.sh
```

<a name="run"></a>

## 連接 Gazebo

啟動 Gazebo 容器前，在 `.env.local` 中設定 `GZ_IO_PLUGIN=gz_devkit.ros_bridge:setup`。以 `just run scene example/camera_bot.yaml` 啟動場景。在已建置套件的 Jazzy 工作區載入 `install/setup.bash`，並在兩個終端機分別執行節點。終端機和模擬器須使用相同的 `ROS_DOMAIN_ID`。

```bash
ros2 run example_app_py camera_subscriber
ros2 run example_app_py cmd_vel_publisher
```

訂閱節點以 `[FRAME OK]` 顯示寬度和高度。用 ROS 參數 `camera_topic` 與 `cmd_vel_topic` 可調整主題。

[Apache-2.0](LICENSE)
