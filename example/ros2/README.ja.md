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

Gazebo コンテナを起動する前に `.env.local` で `GZ_IO_PLUGIN=gz_devkit.ros_bridge:setup` を設定し、`just run scene example/camera_bot.yaml` でシーンを開始します。Gazebo のチェックアウトで `just docker exec -t headless printenv ROS_DOMAIN_ID ROS_AUTOMATIC_DISCOVERY_RANGE` を実行し、起動中のシミュレーターの設定を確認します。Jazzy の各端末でビルド済みワークスペースの `install/setup.bash` を読み込み、同じ設定を入力してからノードを一つずつ実行します。既定ではチェックアウト固有のドメインと `LOCALHOST` を使います。別ホストのクライアントを使用する場合は、クライアントとシミュレーターの `.env.local` に同じドメインと `SUBNET` を設定し、コンテナを作り直してください。

```bash
read -r -p 'ROS_DOMAIN_ID: ' ROS_DOMAIN_ID
read -r -p 'ROS_AUTOMATIC_DISCOVERY_RANGE: ' ROS_AUTOMATIC_DISCOVERY_RANGE
export ROS_DOMAIN_ID ROS_AUTOMATIC_DISCOVERY_RANGE

ros2 run example_app_py camera_subscriber
ros2 run example_app_py cmd_vel_publisher
```

購読ノードは `[FRAME OK]` と画像の幅、高さを表示します。`camera_topic` と `cmd_vel_topic` の ROS パラメーターでトピックを変更できます。

[Apache-2.0](LICENSE)
