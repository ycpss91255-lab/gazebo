<a name="ros-example"></a>

# ROS 2 Jazzy 範例

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

Python 與 C++ 套件皆提供 `cmd_vel_publisher` 和 `camera_subscriber`。

<a name="topics"></a>

## 主題

| Topic | Type | Parameter |
|---|---|---|
| `/camera/image` | `sensor_msgs/msg/Image` | `camera_topic`（預設值為 `/camera_bot/camera/color/image_raw`，需傳入 `--ros-args -p camera_topic:=/camera/image`） |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | `cmd_vel_topic` |

<a name="build-test"></a>

## 建置與測試

[gazebo_ros_io v0.1.0-rc3](https://github.com/ycpss91255-lab/gazebo_ros_io/releases/tag/v0.1.0-rc3) · 請在裝有 Docker 的 Linux 主機上，從儲存庫根目錄載入已審核的映像設定，依摘要拉取兩個映像，再執行範例。

```bash
source script/ci/ros_io.sh
docker pull "$ROS_LAYER_IMAGE"
docker pull "$ROS_SIDECAR_IMAGE"
bash script/ci/ros_example.sh
```

腳本會檢查網域隔離，啟動模擬層與 Jazzy 側車容器，再用 colcon 建置並測試兩個套件。它會讀取 `/joint_states`、訂閱 `/camera/image` 並發布 `/cmd_vel`。請確認 `[FRAME OK]` 顯示 640×480 且位移超過 0.05 公尺。結束時腳本會移除容器。

<a name="run"></a>

## 連接 Gazebo

模型透過 Gazebo Transport 發布 `/camera_bot/camera/color/image_raw`，外掛將它映射到 ROS 的 `/camera/image`。兩個用戶端保留原預設值。腳本會將 `--ros-args -p camera_topic:=/camera/image` 傳給 Python 訂閱程式，並執行 C++ 速度發布程式。

預設的 `LOCALHOST` 模式下，模擬器使用 `--network bridge`，不對外開放連接埠，仍可從 Fuel 下載模型。側車與 ROS 用戶端透過 `--network container:<sim>` 或 `docker exec` 共用模擬器的網路命名空間。側車將 Fast DDS 限制在回送介面。設定 `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` 後，三者都使用主機網路。

腳本將儲存庫以唯讀方式掛載至 `/repo`，側車容器的 `GZ_IO_DIR=/io` 也為唯讀。rc3 需要 `--ipc=none`。即使 UDP 傳輸正常，Fast DDS 仍可能顯示共享記憶體錯誤。獨立的 Jazzy 建置容器需要連網驗證 XML 結構描述。

[Apache-2.0](LICENSE)
