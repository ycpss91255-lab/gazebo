<a name="ros-example"></a>

# ROS 2 Jazzy サンプル

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

Python と C++ の両パッケージに `cmd_vel_publisher` と `camera_subscriber` が含まれます。

<a name="topics"></a>

## トピック

| Topic | Type | Parameter |
|---|---|---|
| `/camera/image` | `sensor_msgs/msg/Image` | `camera_topic`（既定値は `/camera_bot/camera/color/image_raw`。`--ros-args -p camera_topic:=/camera/image` を指定） |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | `cmd_vel_topic` |

<a name="build-test"></a>

## ビルドとテスト

[gazebo_ros_io v0.1.0-rc3](https://github.com/ycpss91255-lab/gazebo_ros_io/releases/tag/v0.1.0-rc3) · Docker を導入した Linux ホストで、リポジトリのルートから確認済みの設定を読み込み、両イメージをダイジェストで取得してからサンプルを実行します。

```bash
source script/ci/ros_io.sh
docker pull "$ROS_LAYER_IMAGE"
docker pull "$ROS_SIDECAR_IMAGE"
bash script/ci/ros_example.sh
```

スクリプトはドメインの分離を確認し、シミュレーター層と Jazzy サイドカーを起動してから、colcon で両パッケージをビルドしてテストします。`/joint_states` を読み取り、`/camera/image` を購読し、`/cmd_vel` を送信します。`[FRAME OK]` の解像度が 640×480 で、移動距離が 0.05 m を超えることを確認してください。終了時にコンテナを削除します。

<a name="run"></a>

## Gazebo への接続

モデルが Gazebo Transport で配信する `/camera_bot/camera/color/image_raw` をプラグインが ROS の `/camera/image` に変換します。両クライアントの既定値は従来通りです。スクリプトは Python の購読ノードに `--ros-args -p camera_topic:=/camera/image` を渡し、C++ の速度配信ノードを実行します。

既定の `LOCALHOST` では、シミュレーターは `--network bridge` でポートを公開せず、Fuel からモデルを取得できます。サイドカーと ROS クライアントは `--network container:<sim>` または `docker exec` で同じネットワーク名前空間を使います。サイドカーは Fast DDS をループバックに限定します。`ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` を指定すると、すべてホストネットワークを使います。

リポジトリは `/repo` に読み取り専用でマウントし、サイドカーでは `GZ_IO_DIR=/io` も読み取り専用です。rc3 では `--ipc=none` が必要です。UDP で受信できても Fast DDS が共有メモリエラーを出す場合があります。別の Jazzy ビルドコンテナは XML スキーマの検証にネットワーク接続を使います。

[Apache-2.0](LICENSE)
