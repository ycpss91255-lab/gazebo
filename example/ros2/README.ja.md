<a name="ros-example"></a>

# ROS 2 Jazzy サンプル

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

Python と C++ の両パッケージに `cmd_vel_publisher` と `camera_subscriber` が含まれます。

<a name="topics"></a>

## トピック

| Topic | Type | Parameter |
|---|---|---|
| `/camera_bot/camera/color/image_raw` | `sensor_msgs/msg/Image` | `camera_topic` |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | `cmd_vel_topic` |

<a name="build-test"></a>

## ビルドとテスト

Gazebo リポジトリのルートで実行します。スクリプトは `ros:jazzy` で両パッケージをビルドし、colcon のテストを実行します。

```bash
bash script/ci/ros_example.sh
```

<a name="run"></a>

## Gazebo への接続

headless コンテナを起動し、`just run scene example/camera_bot.yaml` を実行します。別の端末でリポジトリのルートから次のブリッジを起動します。各 Jazzy クライアントでワークスペースの `install/setup.bash` を読み込み、`.env.local` のドメインと検出範囲を使用してください。

同じホストの別コンテナで Jazzy クライアントを実行する場合も `--network host --ipc host --env-file .env.local` を指定します。ホスト IPC は信頼できるコンテナとのみ共有してください。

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

購読ノードは `[FRAME OK]` と画像の幅、高さを表示します。`camera_topic` と `cmd_vel_topic` の ROS パラメーターでトピックを変更できます。

[Apache-2.0](LICENSE)
