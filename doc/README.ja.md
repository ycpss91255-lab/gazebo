<a name="gazebo"></a>

# gazebo

**[English](../README.md)** | **[繁體中文](README.zh-TW.md)** | **[简体中文](README.zh-CN.md)** | **[日本語](README.ja.md)**

Gazebo Harmonic の開発コンテナは `ubuntu:24.04` をベースとし、ROS を含みません。共通のアセット変換レイヤーが Gazebo 用の SDF、URDF、メッシュを生成します。このリポジトリは `models/` に置いた変換結果を利用し、`GZ_SIM_RESOURCE_PATH` でパスを解決します。

システムはシミュレーターとビューアーの二層構成です。このリポジトリはシミュレーションを実行し、`stream` ステージが WebSocket プロトコルを提供します。静的な `gazebo_web_viewer` はブラウザー内でシーンを描画し、ビューアーのコンテナに GPU は不要です。

<a name="official-image"></a>

## 公式イメージとの違い

[Dockerfile](../Dockerfile) は `packages.osrfoundation.org` からバージョンを固定した Harmonic パッケージをインストールします。ホストにもシミュレーターにも ROS は不要です。

外部イメージは既定で `config/upstream-versions.json` のタグとダイジェストを使用します。ボットが毎週プルリクエストでダイジェストの更新を提案します。ボットは `ros:jazzy` の各ダイジェストに、インストール済みのすべての Jazzy パッケージとバージョンが一致する署名付き apt スナップショットを対応付けます。ROS サンプルのビルドはインストールの前後にバージョンを確認します。OSRF が古いパッケージをインデックスから削除することがあります。apt が指定バージョンを見つけられない場合は Noble のインデックスを確認し、Dockerfile の固定バージョンと `config/gazebo/harmonic.lock` を併せて見直してから再ビルドしてください。ビルドは停止し、新しいバージョンに自動で切り替わることはありません。

| 項目 | このリポジトリでの変更 |
|---|---|
| 起動 | `gz-up` を追加します。`gui`、`headless`、`stream` ステージは起動後にコマンドを待ちます。Compose で X11 を有効にするのは `gui` のみです。 |
| シミュレーションと配信 | `gz-harmonic` + `gz-launch7-cli` をインストールし、配信ステージ用の WebSocket 起動テンプレートを用意します。 |
| 開発 | ホストと UID/GID が一致する非 root アカウントを作成します。`test` サービスには pytest、Bats、ShellCheck、Hadolint も含まれます。 |

<a name="prerequisites"></a>

## 前提条件

- Linux、Docker Engine、Compose プラグイン、`just`。
- チェックアウトと起動スクリプトには Git、Bash、Python 3 が必要です。WebSocket の統合テストにはホストに Node.js、npm も必要です。
- `gui` には X11 ディスプレイが必要です。ヘッドレスの物理シミュレーションと WebSocket サーバーは CPU で動作します。

<a name="quick-start"></a>

## クイックスタート

チェックアウトごとに `./script/checkout_identity.sh isolate` を実行し、イメージ名とプロジェクト名を設定します。このコマンドは、チェックアウト固有の `GZ_PARTITION` と `ROS_DOMAIN_ID`（1～101）、`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`、および Gazebo Transport のループバック設定 `GZ_IP=127.0.0.1` を `.env.local` に補います。自動割り当てでは `mujoco_ros_io` の既定のドメイン 73 を除外します。`just docker run` も起動時に不足する設定を補います。コンテナを起動した後で `just docker exec -t stream gz-up stream` を実行します。

`gz-up stream` は SIGINT と SIGTERM を子プロセスに転送します。停止時に子プロセスが異常終了すると、ランチャーは非ゼロの終了コードを返します。

WSL では `GALLIUM_DRIVER=d3d12` を設定し、WSL のライブラリディレクトリを `LD_LIBRARY_PATH` に追加してください。イメージ内の `gz sim` は `libd3d12core.so` を自動的にプリロードし、カメラの終了処理が完了するまで保持します。`gz-up`、`docker exec`、`--entrypoint bash` で起動する場合も同様です。

既定の `LOCALHOST` では、全ターゲットが Docker ブリッジ経由で外部に接続できます。`GZ_WORLD` に Fuel URL を指定でき、開発シェルでパッケージをダウンロードできます。`devel`、`gui`、`headless`、`test` はポートを公開しません。`stream` だけが WebSocket とビューアーのポートをホストのループバックに公開します。ビューアーはシミュレーターとネットワークを共有します。`docker exec` を使うか、サイドカーを `--network container:<sim>` で接続します。X11 用にホスト IPC を共有する `gui` 以外は独立した IPC を使います。どのターゲットでも、ホストネットワーク、LAN 用の `GZ_IP`、空でない `GZ_RELAY` を使うには `SUBNET` が必要です。

複数のインスタンスには `multi_run -p` を使い、インスタンスごとに別のチェックアウトと WebSocket・ビューアーポートを使用します。ホスト間で ROS 2 を使う場合は、シミュレーターの `.env.local` とクライアントに `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` と同じ `ROS_DOMAIN_ID` を設定します。ホスト間で Gazebo Transport のトピックも共有する場合は、同じ `GZ_PARTITION` を使い、各参加側の `GZ_IP` に自身の LAN の IPv4 アドレスを設定します。2 台のホスト間で探索するには、各ホストの `GZ_RELAY` に相手ホストの LAN の IPv4 アドレスを指定し、両方に `GZ_DISCOVERY_MSG_PORT=11317` と `GZ_DISCOVERY_SRV_PORT=11318` を設定します。リレーは LAN のマルチキャスト探索が不安定な場合に備え、専用の UDP ポートはこのセッションの探索トラフィックを既定のポートを使うプロセスから分離します。`.env.local` を変更した後はコンテナを作り直してください。

ホストの `/var/tmp` に自動割り当てされた ROS ドメインの予約リンクが残っていれば、再起動後も同じ ID を使えます。`/var/tmp` を 30 日でクリーンアップするホストでは、長期間使われていない予約が削除されることがあります。保存済みのドメインを別のチェックアウトが取得した場合は、`.env.local` に未使用の `ROS_DOMAIN_ID` を明示的に設定し、コンテナを作り直してください。割り当て時には削除済みのチェックアウトへの予約リンクを回収します。この変更より前に設定したチェックアウトでは、`./script/checkout_identity.sh isolate` を一度実行して既存の予約を `/var/tmp` に保存してください。チェックアウトを削除する前に、そのコンテナを停止してください。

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

<a name="checkout-cleanup"></a>

### チェックアウトの後片付け

分離したチェックアウトを削除する前に、Compose 設定を生成した状態で `./script/checkout_identity.sh show` を実行し、プロジェクト名とイメージのリポジトリ名を確認します。そのチェックアウトで `just docker stop` を実行します。イメージのタグも削除する場合は、表示された完全なリポジトリ名から `:<stage>` を除いて `docker image ls <repository>` でタグを確認し、`docker image rm <repository>:<stage>` で対象のタグを削除します。

<a name="models"></a>

## ローカルのモデルとメッシュ

URDF が `package://my_robot/meshes/body.dae` を参照する場合は、ファイルを `models/my_robot/meshes/body.dae` に配置します。Gazebo は URI を `model://my_robot/meshes/body.dae` に書き換えます。Gazebo と WebSocket サーバーの両方の `GZ_SIM_RESOURCE_PATH` に `my_robot` の**親ディレクトリ**を含めてください。複数のディレクトリはコロンで区切ります。Compose の既定値には `/opt/gazebo/models` と `/opt/gazebo/example/worlds` が含まれます。

<a name="cache-layout"></a>

## キャッシュとログの配置

既定の [setup.toml](../setup.toml) は以下のディレクトリをバインドマウントします。ホスト側の実際のルートは `.env.generated` の `WS_PATH` で確認できます。Compose プロジェクトが別でも、同じワークスペースを参照するチェックアウトはこれらのディレクトリを共有します。`just docker stop` の後もホスト側に残ります。

| ホスト側 | コンテナ側 | 用途 |
|---|---|---|
| `${WS_PATH}/gz-sim/fuel` | `~/.gz/fuel` | Gazebo Fuel のアセットキャッシュ |
| `${WS_PATH}/gz-sim/gui` | `~/.gz/gui` | Gazebo GUI の設定 |
| `${WS_PATH}/gz-sim/log` | `~/.gz/sim/log` | Gazebo のシミュレーションログ |
| `${WS_PATH}/ros/log` | `~/.ros/log` | ROS のログ |

<a name="browser-viewer"></a>

## ブラウザービューアー

stream ステージをバックグラウンド起動すると、ビューアー `ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc3` も `http://127.0.0.1:5173/` で起動します。ローカルイメージは `GZ_VIEWER_IMAGE` で指定できます。ビューアーを個別に管理する場合は `GZ_SKIP_STREAM_POST_RUN=1` を設定します。

`stream` を起動し、[gazebo_web_viewer](https://github.com/ycpss91255-lab/gazebo_web_viewer) を `ws://<シミュレーションホスト>:9002` に接続します。`LOCALHOST` ではローカルブラウザーまたは SSH トンネルを使います。ビューアーは gzweb と WebGL を使い、シーン、姿勢、メッシュをブラウザー内で描画します。
60 fps を目指す場合は、GPU による WebGL のハードウェアアクセラレーションを有効にしたブラウザーを使用してください。ソフトウェア WebGL ではフレームレートが下がることがあります。

ブラウザービューアーは WebSocket のデータからシーンを描画します。Gazebo デスクトップのメニューやパネルは表示できず、`livestream.ui: ui` モードにも対応していません。デスクトップの操作画面を使うには `gui` ステージを起動してください。

<a name="launcher"></a>

## 起動設定

`config/host.yaml.example` を `config/host.yaml` にコピーすると、ブラウザーの接続先やポート、物理エンジンを設定できます。環境変数が優先されます。モデルを読み取り専用でマウントする例は `setup.gazebo_sample.toml` にあります。

変数を `.env.local` に設定します。WebSocket の設定は `stream` に適用されます。

| 変数 | 既定値 | 用途 |
|---|---|---|
| `GZ_WORLD` | `empty.sdf` | ワールドの SDF パス、インストール済みの名前、または Fuel URL |
| `GZ_RUN` | `1` | `1` で実行開始、`0` で一時停止状態から起動 |
| `GZ_VERBOSE` | `3` | Gazebo のログ詳細度、0〜4 |
| `GZ_SIM_EXTRA_ARGS` | 未設定 | 空白で区切った `gz sim` の追加引数 |
| `GZ_WS_PORT` | `9002` | WebSocket ポート、先頭にゼロを付けず 1〜65535 |
| `GZ_WS_PUBLICATION_HZ` | `120` | WebSocket の配信頻度の上限 |
| `GZ_WS_MAX_CONNECTIONS` | `-1` | `-1` は無制限です。Harmonic はアイドル状態を含む確立済みの接続を数え、メッセージ受信時に上限を確認します。上限を超えると、送信元の接続をコード `1008`、理由 `max_connections` で切断します。上限が `1` の場合でも、新しいクライアントは接続して待機でき、既存のビューアーが次のメッセージを送信した際に切断されると、その後は新しいクライアントがメッセージを送受信できます。 |
| `GZ_WS_AUTH_KEY` | 未設定 | クライアント認証キー |
| `GZ_WS_ADMIN_AUTH_KEY` | 未設定 | 管理者認証キー |
| `GZ_WS_WAIT_TIMEOUT` | `120` | WebSocket サーバー起動前にワールドの準備を待つ秒数 |

<a name="ros-bridge"></a>

### ROS ブリッジ

[gazebo_ros_io v0.1.0-rc3](https://github.com/ycpss91255-lab/gazebo_ros_io/releases/tag/v0.1.0-rc3) · Docker を導入した Linux ホストで、リポジトリのルートから確認済みの設定を読み込み、両イメージをダイジェストで取得してからサンプルを実行します。

```bash
source script/ci/ros_io.sh
docker pull "$ROS_LAYER_IMAGE"
docker pull "$ROS_SIDECAR_IMAGE"
bash script/ci/ros_example.sh
```

既定の `LOCALHOST` では、シミュレーターは `--network bridge` でポートを公開せず、Fuel からモデルを取得できます。サイドカーと ROS クライアントは `--network container:<sim>` または `docker exec` で同じネットワーク名前空間を使います。サイドカーは Fast DDS をループバックに限定します。`ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` を指定すると、すべてホストネットワークを使います。

スクリプトはドメインの分離を確認し、シミュレーター層と Jazzy サイドカーを起動してから、colcon で両パッケージをビルドしてテストします。`/joint_states` を読み取り、`/camera/image` を購読し、`/cmd_vel` を送信します。`[FRAME OK]` の解像度が 640×480 で、移動距離が 0.05 m を超えることを確認してください。終了時にコンテナを削除します。

<a name="driver"></a>

## ドライバーの設定

`just docker run -t headless -d` で待機コンテナを起動し、
`just run scene example/camera_bot.yaml` を実行します。ストリーム用コンテナを
使う場合はシーン起動時に `GZ_SCENE_STAGE=stream` を設定します。
`--driver file.py` で `GzDriver` のサブクラスを一つ読み込みます。
クラスの `WORLD` がシーン引数に優先します。

シーンは SDF または YAML で指定します。YAML の `robot`、`objects`、
`environment` を使い、位置はメートル、RPY は度で指定します。
モデルは `MODEL_PATH` から検索し、センサーは SDF に定義します。
[ROS 2 Jazzy サンプル](../example/ros2/README.ja.md)

`GZ_SCENE_STAGE` の既定値は `headless` です。リポジトリのディレクトリから
シーンを起動します。リポジトリはワークスペースのルート、または
`<workspace>/src/gazebo` に配置できます。

ロボットやオブジェクトに `spawn_overrides: {visible: false}` を指定すると、
衝突形状、関節、センサーを維持したまま外観を非表示にできます。
`visible` は真偽値で、既定値は `true` です。未対応のキーはエラーになります。

```yaml
environment:
  ground_plane: true
  ground_overrides:
    size: [20, 15]
  light:
    direction: [-0.4, 0.2, -1]
    spawn_overrides:
      intensities: 1.2
      colors: [1, 0.9, 0.8]
```

日光と地面は既定で有効です。`light` または `ground_plane` を `false` にすると無効になります。
`light` には `intensity`（非負）、`color`（拡散色 RGB、各値 0〜1）、
`direction`（ゼロ以外の XYZ 光線ベクトル）を指定できます。
内側の `spawn_overrides` にある `intensities`、`colors`、`direction` が優先されます。
ここで `visible: false` を指定すると光源を除外し、`ground_overrides` では地面の外観だけを隠します。

地面の `size` は平面の縦横をメートルで指定します。衝突面は無限に広がります。
3 番目の値を加えると上面が Z = 0 の直方体になります。`size` を `usd_path: models/floor`
に置き換えるとロボットと同じ検索先からローカル SDF モデルを読み込みます。リモート URI は使えません。
`angle`/`angles`（視直径）、`labels`、`taxonomy`、USD の `scales` は SDF に
対応する設定がないためエラーになります。

`physics_engine` または `GZ_PHYSICS_ENGINE` を指定すると、起動時に
Gazebo が読み込んだエンジンを検証します。検証に失敗した場合、
`gz-up` とシーンドライバーは非ゼロの終了コードを返します。

<a name="external-io"></a>

### 外部 I/O レイヤー

`.env.local` に `GZ_IO_PLUGIN=my_io:attach` を設定し、マウントした Python
ディレクトリを `GZ_IO_PLUGIN_PATH` にコロン区切りで指定します。ドライバーは
一時停止を解除する前に `attach(world_name, model_name, config)` を呼び出します。
API v1 はセンサーと関節のトピック、ネットワーク識別情報、書き込み可能な
`io_dir` を提供します。既定では一時ディレクトリを使います。
[追加設定](../config/io.setup.toml) で `GZ_IO_DIR` をサイドカーと共有できます。
プラグインの失敗時は実行を終了します。マウントと終了処理の詳細は
[I/O 仕様](io-plugin.md) を参照してください。
プラグインは実行ごとに一度呼ばれます。リリースノートのダイジェストで
headless イメージを固定します。Python ディレクトリはマウントするか、派生イメージにコピーします。
TF などの設定を `write_io_file` で書き込み、最後に `mark_ready()` を呼びます。

<a name="io-versioning"></a>

#### バージョン管理

センサーの `kind` や `config` の任意キーを追加しても、`api_version` は 1 のままです。
プラグインは未知の `kind` に対して警告を出し、その項目をスキップして処理を続けます。
バージョンを上げるのは互換性を失う場合だけです。例えば、`config` のキーや
`Sensor` のフィールドの削除や改名、フィールドの型や意味の変更、既存の `kind` の再定義が該当します。
実行ごとに一度呼び出す規則、終了処理の順序、`ready` マーカーの内容を変更する場合も同様です。

現在の v1 の種類は
`rgb`、`depth`、`lidar_2d`、`lidar_3d`、`imu`、`joint_state`、`cmd_vel`、
`camera_info`、`joint_command`、`clock`、`tf` です。

同梱の gz-sim 8.16.0 は PosePublisher の有効な `<topic>` を使用します。検出時には `links` は `/links` と表示され、`static_publisher` を有効にすると `/links_static` も表示されます。無効なトピックを指定すると検出時に `ValueError` が発生します。

<a name="stopping-a-driver"></a>

### ドライバースクリプトの停止

`just run scene` を実行中の対話ターミナルで Ctrl+C を押すとシーンが停止します。exec クライアントを終了した場合は、ドライバーがコンテナ内で動き続けることがあります。別のターミナルから停止する必要がある場合は、起動時に PID を記録します。以下は headless コンテナが起動して待機している場合の例です。

```bash
just docker exec -t headless -T -- bash -ec '
  if [[ ! -f script/run_scene.sh ]]; then cd src/gazebo; fi
  echo "$$" > /tmp/gazebo-driver.pid
  exec bash script/run_scene.sh /opt/gazebo/example/worlds/pendulum.sdf
'
```

ホストの別ターミナルで同じチェックアウトを開き、同じコンテナ内のドライバーにシグナルを送ります。PID ファイルは現在のセッションに限って使用してください。

```bash
just docker exec -t headless -T -- bash -ec 'kill -INT "$(cat /tmp/gazebo-driver.pid)"'
```

ドライバーは SIGINT を受け取ると、自分が起動した Gazebo プロセスを終了します。コンテナは次のシーンに再利用できます。チェックアウトのプロジェクト全体を停止してビューアーを削除するには `just docker stop` を実行します。

<a name="python-output"></a>

### Python 出力 API

`self.setup_output()` で出力を作り、`out.register(callback, kinds=["rgb"])`
で購読し、ループ内で `self.step_output(out)` を呼び出します。ドライバーは
ワールド統計から読み出し時刻と反復回数を取得します。既定値は
`GZ_OUTPUT_MODE=python` です。

センサーメッセージは元のタイムスタンプを使用し、`stamp_estimated=False`
になります。シミュレーション時刻がゼロから始まり、`max_step_size` が固定の
場合、センサーのタイムスタンプから `physics_step` を算出します。タイムスタンプが
負の値またはステップ幅の整数倍でない場合は、`ValueError` が発生します。データだけを
返すリーダーには読み出し時刻と反復回数が必要です。手動で呼び出す場合は
`out.step(stamp, physics_step=step)` を使用し、フレームには
`stamp_estimated=True` が設定されます。

<a name="container-permissions"></a>

## コンテナの権限

コンテナはホストと同じ UID で実行され、既定では特権モードを無効にします。
特定のデバイスが必要なら `setup.local.toml` で割り当てます。

```toml
[[devices.bindings]]
path = "/dev/video0:/dev/video0"
```

<a name="smoke-tests"></a>

## スモークテスト

ビルド時の検査は `just docker build -t test`、WebSocket の統合テストは `bash script/ci/stream_smoke.sh` で実行します。[TEST.md](test/TEST.md) と[組織設定](ORG_SETUP.md)を参照してください。

`bash script/ci/gui_runtime.sh` を実行すると、Gazebo が Xvfb 上でソフトウェア OpenGL を使って振り子のワールドを描画できることを確認できます。GUI のスクリーンショットとログは `.demo-artifacts/gui-runtime/` に保存され、CI では `gazebo-gui-runtime` アーティファクトとしてアップロードされます。

ローカルで検査を実行するには Python 3、pytest、NumPy、PyYAML をインストールします。
`./script/test --changed` は `origin/main` との共通祖先からの差分（未コミットの変更も含む）に応じて検査を選択し、`./script/test --all` はローカルで実行できる検査をすべて実行します。`GZ_TEST_BASE` で比較対象を指定できます。
コマンドは選択したグループを表示し、Python の単体テストと README の検査をローカルで実行します。ビルド、Bats、統合テストは CI で実行します。

任意の pre-push フックを有効にするには `git config core.hooksPath .githooks` を実行します。フックは一時的なワークツリーで、プッシュ対象のコミットに対して `script/test --changed` を実行します。
新しいブランチのプッシュ時は、リモートの main を追跡するローカル参照を使い、見つからない場合は `origin/main` を使います。

物理実験の再現手順や Isaac Sim および MuJoCo との比較は、[Gazebo の物理テスト](https://github.com/ycpss91255-lab/gazebo_physics_test)を参照してください。

CI は `.base` の外にある Git 管理下のテキストをスキャンし、組織シークレット
`FORBIDDEN_NAMES` に登録された名前を検出します。リストが空の場合、CI は
フォークからの `pull_request`、または実行者が `dependabot[bot]` の
`pull_request` でのみスキャンをスキップします。Dependabot のスキップは、Dependabot が
シークレットを読めるようになるまでの一時的な措置です（ycpss91255-lab/.github#119）。

<a name="release-tags"></a>

## リリースタグ

`v` で始まるタグをプッシュすると CI が実行されます。CI の成功後にリリースジョブを開始できるのは、`vX.Y.Z` と `vX.Y.Z-rcN` の形式だけです。タグの形式が無効な場合、CI は失敗します。

<a name="release-promotion"></a>

## リリース候補から正式版への昇格

`vX.Y.Z-rcN` タグをプッシュし、Main CI/CD の成功を待ちます。そのバージョンで番号が最大のリリース候補と Git ツリーが同じコミットに `vX.Y.Z` タグを付けてプッシュします。ツリーが変わった場合は、番号を上げたリリース候補をプッシュし、再度 CI の成功を待ちます。

<a name="upstream-version-tracking"></a>

## アップストリームのバージョン追跡

**Bot: Gazebo Upstream Versions** ワークフローは毎週月曜日の 05:17 UTC に実行されます。
Docker Hub の `osrf/ros:jazzy-desktop-full` とその派生タグのダイジェスト、
OSRF Noble amd64 の `gz-harmonic` と `libgz-sim8` の候補バージョン、
ROS Noble amd64 の `ros-jazzy-ros-gz` の候補バージョンを比較します。
シミュレーターは OSRF パッケージを使い、ROS vendor 版は比較用に追跡します。

ボットは追跡用 Issue を 1 件管理し、アップストリームのバージョンが再び一致すると閉じます。
イメージのダイジェスト更新のプルリクエストとパッケージの変更は別々に確認してください。パッケージの固定バージョンと基準値は一緒に更新します。ローカルでのプレビューには Docker Buildx が必要です。
ワークフローの手動実行で dry-run を有効にするか、ローカルで
`python3 script/ci/track_upstream.py run --dry-run` を実行すると結果をプレビューできます。

<a name="pr-checklist"></a>

## PR チェックリスト

GUI の受け入れ条件と CI の保守については、[コントリビューションガイド（繁体字中国語）](../CONTRIBUTING.md)を参照してください。

- `bash script/ci/record_demo.sh` を実行し、振り子のデモをローカルで録画します。
- `gh pr create --attach` または `gh pr edit --attach` で `.demo-artifacts/demo.mp4` を添付します。[録画と添付のコマンド](test/TEST.md#pr-demo-recording)を参照してください。
