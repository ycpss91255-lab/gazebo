# gazebo

**[English](../README.md)** | **[繁體中文](README.zh-TW.md)** | **[简体中文](README.zh-CN.md)** | **[日本語](README.ja.md)**

`osrf/ros:jazzy-desktop-full` をベースとした ROS 2 Jazzy と Gazebo Harmonic の開発コンテナです。共通のアセット変換レイヤーが Gazebo 用の SDF、URDF、メッシュを生成します。このリポジトリは `models/` に置いた変換結果を利用し、`GZ_SIM_RESOURCE_PATH` でパスを解決します。

システムはシミュレーターとビューアーの二層構成です。このリポジトリはシミュレーションを実行し、`stream` ステージが WebSocket プロトコルを提供します。静的な `gazebo_web_viewer` はブラウザー内でシーンを描画し、ビューアーのコンテナに GPU は不要です。

## 前提条件

- Linux、Docker Engine、Compose プラグイン、`just`。
- `gui` には X11 ディスプレイが必要です。ヘッドレスの物理シミュレーションと WebSocket サーバーは CPU で動作します。

## クイックスタート

チェックアウトごとに `./script/checkout_identity.sh isolate` を実行し、イメージ名とプロジェクト名を設定します。コンテナを起動した後で `just docker exec -t stream gz-up stream` を実行します。複数のインスタンスには `multi_run -p` を使い、各 `.env.local` に異なる `GZ_PARTITION`、`ROS_DOMAIN_ID` とポートを設定します。

| 用途 | ビルド | 実行 |
|---|---|---|
| ヘッドレスでシミュレーションを実行 | `just docker build -t headless` | `just docker run -t headless -d` → `just docker exec -t headless gz-up headless` |
| 開発シェルを開く | `just docker build` | `just docker run` |
| Gazebo のデスクトップ画面を開く | `just docker build -t gui` | `just docker run -t gui -d` → `just docker exec -t gui gz-up gui` |
| WebSocket でシミュレーションを配信 | `just docker build -t stream` | `just docker run -t stream -d` |

Compose は ROS ワークスペースを `~/work` に、リポジトリのサンプルを `/opt/gazebo/example` にマウントします。振り子のサンプルを実行するには、起動前にローカルの `.env.local` に次の設定を追加します。

```dotenv
GZ_WORLD=/opt/gazebo/example/worlds/pendulum.sdf
```

停止するには `just docker stop` を実行します。

## ローカルのモデルとメッシュ

URDF が `package://my_robot/meshes/body.dae` を参照する場合は、ファイルを `models/my_robot/meshes/body.dae` に配置します。Gazebo は URI を `model://my_robot/meshes/body.dae` に書き換えます。Gazebo と WebSocket サーバーの両方の `GZ_SIM_RESOURCE_PATH` に `my_robot` の**親ディレクトリ**を含めてください。複数のディレクトリはコロンで区切ります。Compose の既定値には `/opt/gazebo/models` と `/opt/gazebo/example/worlds` が含まれます。

## ブラウザービューアー

stream ステージをバックグラウンド起動すると、ビューアーも `http://127.0.0.1:5173/` で起動します。ローカルイメージは `GZ_VIEWER_IMAGE` で指定できます。ビューアーを個別に管理する場合は `GZ_SKIP_STREAM_POST_RUN=1` を設定します。

`stream` を起動し、[gazebo_web_viewer](https://github.com/ycpss91255-lab/gazebo_web_viewer) を `ws://<シミュレーションホスト>:9002` に接続します。ブラウザーから到達できるアドレスを使い、Gazebo Transport のサービス検出のためにコンテナをホストネットワークで実行します。ビューアーは gzweb と WebGL を使い、シーン、姿勢、メッシュをブラウザー内で描画します。

## 起動設定

`config/host.yaml.example` を `config/host.yaml` にコピーすると、ブラウザーの接続先やポート、物理エンジンを設定できます。環境変数が優先されます。モデルを読み取り専用でマウントする例は `setup.gazebo_sample.toml` にあります。

変数を `.env.local` に設定します。WebSocket の設定は `stream` に適用されます。

| 変数 | 既定値 | 用途 |
|---|---|---|
| `GZ_WORLD` | `empty.sdf` | ワールドの SDF パス、インストール済みの名前、または Fuel URL |
| `GZ_RUN` | `1` | `1` で実行開始、`0` で一時停止状態から起動 |
| `GZ_VERBOSE` | `3` | Gazebo のログ詳細度、0〜4 |
| `GZ_SIM_EXTRA_ARGS` | 未設定 | 空白で区切った `gz sim` の追加引数 |
| `GZ_BRIDGE_CONFIG` | 未設定 | コンテナ内のブリッジ用 YAML ファイルのパス |
| `GZ_WS_PORT` | `9002` | WebSocket ポート、先頭にゼロを付けず 1〜65535 |
| `GZ_WS_PUBLICATION_HZ` | `60` | WebSocket の配信頻度の上限 |
| `GZ_WS_MAX_CONNECTIONS` | `-1` | 接続数の上限、`-1` は無制限 |
| `GZ_WS_AUTH_KEY` | 未設定 | クライアント認証キー |
| `GZ_WS_ADMIN_AUTH_KEY` | 未設定 | 管理者認証キー |
| `GZ_WS_WAIT_TIMEOUT` | `120` | WebSocket サーバー起動前にワールドの準備を待つ秒数 |

### ROS ブリッジ

`.env.local` に `GZ_BRIDGE_CONFIG=/opt/gazebo/example/ros_gz_bridge/clock.yaml` を追加すると、Gazebo と一緒に `ros_gz_bridge parameter_bridge` が起動し、シミュレーション時刻を ROS に渡します。ワールドが動いている間に、ROS 環境を読み込んだシェルで確認します。

```bash
ros2 topic echo /clock --once
```

## スモークテスト

ビルド時の検査は `just docker build -t test`、WebSocket の統合テストは `bash script/ci/stream_smoke.sh` で実行します。[TEST.md](test/TEST.md) と[組織設定](ORG_SETUP.md)を参照してください。

## PR チェックリスト

- `bash script/ci/record_demo.sh` を実行し、振り子のデモをローカルで録画します。
- `gh pr create --attach` または `gh pr edit --attach` で `.demo-artifacts/demo.mp4` を添付します。[録画と添付のコマンド](test/TEST.md#pr-demo-recording)を参照してください。
