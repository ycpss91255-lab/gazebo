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

啟動 headless 容器後執行 `just run scene example/camera_bot.yaml`。在另一個終端機從儲存庫根目錄啟動下列橋接容器。在每個 Jazzy 用戶端載入工作區的 `install/setup.bash`，並使用 `.env.local` 的網域及探索範圍。

若在同一主機的另一個容器執行 Jazzy 用戶端，也請使用 `--network host --ipc host --env-file .env.local`。僅與可信任的容器共用主機 IPC。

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

訂閱節點以 `[FRAME OK]` 顯示寬度和高度。用 ROS 參數 `camera_topic` 與 `cmd_vel_topic` 可調整主題。

[Apache-2.0](LICENSE)
