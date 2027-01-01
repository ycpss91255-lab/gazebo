<a name="gazebo"></a>

# gazebo

**[English](../README.md)** | **[繁體中文](README.zh-TW.md)** | **[简体中文](README.zh-CN.md)** | **[日本語](README.ja.md)**

Gazebo Harmonic 開發容器以 `ubuntu:24.04` 為基礎，不含 ROS。統一的資產轉換層提供 Gazebo 使用的 SDF、URDF 與網格。本儲存庫使用放在 `models/` 的轉換結果，並透過 `GZ_SIM_RESOURCE_PATH` 解析路徑。

系統分成模擬與檢視兩層。本儲存庫執行模擬，由 `stream` 階段提供 WebSocket 通訊協定。靜態的 `gazebo_web_viewer` 在瀏覽器中繪製場景，檢視器容器不需要 GPU。

<a name="official-image"></a>

## 與官方映像的差異

[Dockerfile](../Dockerfile) 從 `packages.osrfoundation.org` 安裝固定版本的 Harmonic 套件。主機與模擬器都不需要安裝 ROS。

外部映像預設使用 `config/upstream-versions.json` 中的標籤與摘要。機器人每週透過拉取請求提議更新摘要。機器人會為每個 `ros:jazzy` 摘要配對與所有已安裝 Jazzy 套件版本相符的已簽署 apt 快照。ROS 範例建置程式會在安裝前後檢查版本。OSRF 可能從索引移除舊版套件。若 apt 找不到指定版本，請檢查 Noble 索引，一併審查 Dockerfile 的固定版本與 `config/gazebo/harmonic.lock` 後再建置。建置會停止，不會自動改用新版。

| 項目 | 本專案的變更 |
|---|---|
| 啟動 | 加入 `gz-up`。`gui`、`headless` 與 `stream` 階段啟動後會等待指令。Compose 只為 `gui` 啟用 X11。 |
| 模擬與串流 | 安裝 `gz-harmonic` + `gz-launch7-cli`，並提供串流階段使用的 WebSocket 啟動範本。 |
| 開發 | 建立 UID/GID 與主機一致的非 root 帳號。`test` 服務另含 pytest、Bats、ShellCheck 與 Hadolint。 |

<a name="prerequisites"></a>

## 系統需求

- Linux、Docker Engine、Compose 外掛與 `just`。
- 下載與啟動指令需要 Git、Bash 與 Python 3。WebSocket 整合測試也需要在主機安裝 Node.js 與 npm。
- `gui` 需要 X11 顯示環境。無頭物理模擬和 WebSocket 伺服器可在 CPU 上執行。

<a name="quick-start"></a>

## 快速開始

先執行 `./script/checkout_identity.sh isolate`，為各工作副本設定獨立的映像與專案名稱。指令也會將各工作副本專用的 `GZ_PARTITION`、`ROS_DOMAIN_ID`（1–101）、`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` 和 Gazebo Transport 的回送介面設定 `GZ_IP=127.0.0.1` 補入 `.env.local`。自動分配時會略過 `mujoco_ros_io` 預設使用的域 73。啟動容器時，`just docker run` 也會補入缺少的設定。接著透過 `just docker exec -t stream gz-up stream` 啟動模擬。

`gz-up stream` 會將 SIGINT 和 SIGTERM 轉送至子行程。若子行程在關閉時異常結束，啟動程式會回傳非零結束碼。

在 WSL 上，請設定 `GALLIUM_DRIVER=d3d12`，並將 WSL 函式庫目錄加入 `LD_LIBRARY_PATH`。映像檔中的 `gz sim` 會自動預先載入 `libd3d12core.so`，讓相機在關閉期間仍能使用該函式庫。透過 `gz-up`、`docker exec` 或 `--entrypoint bash` 啟動時也適用。

預設 `LOCALHOST` 模式下，所有目標都能透過 Docker 橋接網路對外連線，`GZ_WORLD` 可使用 Fuel 網址，開發環境也能下載套件。`devel`、`gui`、`headless` 和 `test` 不對外開放連接埠。只有 `stream` 在主機回送介面開放 WebSocket 和檢視器連接埠。檢視器與模擬容器共用網路。請使用 `docker exec` 或以 `--network container:<sim>` 讓附屬容器共用網路。除了 `gui` 為了 X11 共用主機 IPC，其餘目標都使用獨立 IPC。所有目標都必須設定 `SUBNET` 才能使用主機網路、區域網路的 `GZ_IP` 或非空的 `GZ_RELAY`。

多實例使用 `multi_run -p`，每個實例使用自己的工作副本與不同的 WebSocket 和檢視器連接埠。若要啟用跨主機 ROS 2，在模擬端的 `.env.local` 及用戶端設定 `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET`，並使用相同的 `ROS_DOMAIN_ID`。若也要跨主機共享 Gazebo Transport 主題，請使用相同的 `GZ_PARTITION`，並將各端的 `GZ_IP` 設為自己的區域網路 IPv4 位址。兩台主機互相探索時，請將各端的 `GZ_RELAY` 設為對方的區域網路 IPv4 位址，並在兩端設定 `GZ_DISCOVERY_MSG_PORT=11317` 和 `GZ_DISCOVERY_SRV_PORT=11318`。中繼可因應區域網路多播探索不穩定的情況，專用 UDP 連接埠則將此工作階段的探索流量與使用預設連接埠的程序隔開。修改 `.env.local` 後請重建容器。

只要主機 `/var/tmp` 中的自動 ROS 域保留連結仍在，重新開機後就能沿用已儲存的 ID。若主機對 `/var/tmp` 採用 30 天清理政策，閒置的保留記錄可能會被清除。若其他工作副本已占用儲存的域，請在 `.env.local` 明確設定未使用的 `ROS_DOMAIN_ID`，再重建容器。分配時會回收指向已刪除工作副本的保留連結。若工作副本是在此變更前設定的，請執行一次 `./script/checkout_identity.sh isolate`，將現有的保留記錄儲存至 `/var/tmp`。請先停止工作副本的容器，再刪除工作副本。

| 用途 | 建置 | 執行 |
|---|---|---|
| 啟動無頭模擬 | `just docker build -t headless` | `just docker run -t headless -d` → `just docker exec -t headless gz-up headless` |
| 開啟開發終端機 | `just docker build` | `just docker run` |
| 開啟 Gazebo 桌面介面 | `just docker build -t gui` | `just docker run -t gui -d` → `just docker exec -t gui gz-up gui` |
| 提供 WebSocket 模擬資料 | `just docker build -t stream` | `just docker run -t stream -d` |

Compose 將 ROS 工作區掛載至 `~/work`，並將儲存庫範例掛載至 `/opt/gazebo/example`。要執行鐘擺範例，請在啟動前將下列設定加入本機的 `.env.local`。

```dotenv
GZ_WORLD=/opt/gazebo/example/worlds/pendulum.sdf
```

使用 `just docker stop` 停止專案。

<a name="checkout-cleanup"></a>

### 清理獨立工作副本

刪除獨立工作副本前，先產生 Compose 設定，再執行 `./script/checkout_identity.sh show` 確認專案名稱與映像儲存庫。在該副本中執行 `just docker stop`。如需一併移除映像標籤，將輸出中的完整儲存庫名稱去掉 `:<stage>`，用 `docker image ls <repository>` 列出標籤，再以 `docker image rm <repository>:<stage>` 移除指定標籤。

<a name="models"></a>

## 本機模型與網格

若 URDF 使用 `package://my_robot/meshes/body.dae`，請把檔案放在 `models/my_robot/meshes/body.dae`。Gazebo 會將 URI 改寫為 `model://my_robot/meshes/body.dae`。Gazebo 與 WebSocket 伺服器的 `GZ_SIM_RESOURCE_PATH` 都須包含 `my_robot` 的**上層目錄**，多個目錄以冒號分隔。Compose 預設包含 `/opt/gazebo/models` 與 `/opt/gazebo/example/worlds`。

<a name="cache-layout"></a>

## 快取與日誌目錄

預設的 [setup.toml](../setup.toml) 會繫結掛載這些目錄。請查看 `.env.generated` 的 `WS_PATH`，確認主機上的實際根目錄。即使 Compose 專案不同，指向同一工作區的副本仍會共用這些目錄。執行 `just docker stop` 後，主機目錄仍會保留。

| 主機目錄 | 容器目錄 | 用途 |
|---|---|---|
| `${WS_PATH}/gz-sim/fuel` | `~/.gz/fuel` | Gazebo Fuel 資產快取 |
| `${WS_PATH}/gz-sim/gui` | `~/.gz/gui` | Gazebo GUI 設定 |
| `${WS_PATH}/gz-sim/log` | `~/.gz/sim/log` | Gazebo 模擬日誌 |
| `${WS_PATH}/ros/log` | `~/.ros/log` | ROS 日誌 |

<a name="browser-viewer"></a>

## 瀏覽器檢視器

背景啟動 stream 階段也會啟動檢視器 `ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc3`，預設網址為 `http://127.0.0.1:5173/`。使用 `GZ_VIEWER_IMAGE` 指定本機映像，或設定 `GZ_SKIP_STREAM_POST_RUN=1` 自行管理檢視器。

啟動 `stream`，將 [gazebo_web_viewer](https://github.com/ycpss91255-lab/gazebo_web_viewer) 連到 `ws://<模擬主機>:9002`。在 `LOCALHOST` 模式下請使用本機瀏覽器或 SSH 通道。檢視器透過 gzweb 與 WebGL 在瀏覽器繪製場景、姿態與網格。
若要達到 60 fps，請使用具備 GPU 硬體加速 WebGL 的瀏覽器。軟體 WebGL 的畫面更新率可能較低。

瀏覽器檢視器以 WebSocket 資料繪製場景，無法顯示 Gazebo 桌面選單或面板，也不支援 `livestream.ui: ui` 模式。若要使用桌面介面，請啟動 `gui` 階段。

<a name="launcher"></a>

## 啟動設定

將 `config/host.yaml.example` 複製為 `config/host.yaml`，可設定瀏覽器存取位址、連接埠和物理引擎。工作負載的環境變數優先。模型唯讀掛載範例見 `setup.gazebo_sample.toml`。

在 `.env.local` 中設定變數。WebSocket 設定適用於 `stream`。

| 變數 | 預設值 | 用途 |
|---|---|---|
| `GZ_WORLD` | `empty.sdf` | 世界 SDF 路徑、已安裝的名稱或 Fuel URL |
| `GZ_RUN` | `1` | `1` 啟動即執行，`0` 啟動時暫停 |
| `GZ_VERBOSE` | `3` | Gazebo 日誌詳細程度，0 至 4 |
| `GZ_SIM_EXTRA_ARGS` | 未設定 | 以空白分隔的 `gz sim` 額外參數 |
| `GZ_WS_PORT` | `9002` | WebSocket 連接埠，1–65535，開頭不可為零 |
| `GZ_WS_PUBLICATION_HZ` | `120` | WebSocket 發布頻率上限 |
| `GZ_WS_MAX_CONNECTIONS` | `-1` | `-1` 表示無上限。Harmonic 會計入所有已建立的連線，包含閒置連線，並在收到訊息時檢查上限。超過上限時，會關閉傳送該訊息的連線，關閉代碼為 `1008`，原因為 `max_connections`。上限為 `1` 時，新客戶端可先連線並保持閒置，既有檢視器下次傳送訊息時可能遭斷線，之後新客戶端即可收發訊息。 |
| `GZ_WS_AUTH_KEY` | 未設定 | 用戶端驗證金鑰 |
| `GZ_WS_ADMIN_AUTH_KEY` | 未設定 | 管理員驗證金鑰 |
| `GZ_WS_WAIT_TIMEOUT` | `120` | 啟動 WebSocket 伺服器前等待世界就緒的秒數 |

<a name="ros-bridge"></a>

### ROS 橋接

[gazebo_ros_io v0.1.0-rc3](https://github.com/ycpss91255-lab/gazebo_ros_io/releases/tag/v0.1.0-rc3) · 請在裝有 Docker 的 Linux 主機上，從儲存庫根目錄載入已審核的映像設定，依摘要拉取兩個映像，再執行範例。

```bash
source script/ci/ros_io.sh
docker pull "$ROS_LAYER_IMAGE"
docker pull "$ROS_SIDECAR_IMAGE"
bash script/ci/ros_example.sh
```

預設的 `LOCALHOST` 模式下，模擬器使用 `--network bridge`，不對外開放連接埠，仍可從 Fuel 下載模型。側車與 ROS 用戶端透過 `--network container:<sim>` 或 `docker exec` 共用模擬器的網路命名空間。側車將 Fast DDS 限制在回送介面。設定 `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` 後，三者都使用主機網路。

腳本會檢查網域隔離，啟動模擬層與 Jazzy 側車容器，再用 colcon 建置並測試兩個套件。它會讀取 `/joint_states`、訂閱 `/camera/image` 並發布 `/cmd_vel`。請確認 `[FRAME OK]` 顯示 640×480 且位移超過 0.05 公尺。結束時腳本會移除容器。

<a name="driver"></a>

## 驅動程式設定

用 `just docker run -t headless -d` 啟動閒置容器，再執行
`just run scene example/camera_bot.yaml`。串流容器請在執行場景時設
`GZ_SCENE_STAGE=stream`。使用 `--driver file.py` 載入單一 `GzDriver`
子類別，類別的 `WORLD` 可覆寫場景引數。

場景可使用 SDF 或 YAML。YAML 支援 `robot`、`objects` 和
`environment`。位置使用公尺、RPY 使用度，物件支援 `count`、
`spacing` 與 `mobility`。透過 `MODEL_PATH` 尋找模型，感測器定義在 SDF。
[ROS 2 Jazzy 範例](../example/ros2/README.zh-TW.md)

預設的 `GZ_SCENE_STAGE` 是 `headless`。請從儲存庫目錄執行場景指令，
儲存庫可位於工作區根目錄或 `<workspace>/src/gazebo`。

機器人和物件可用 `spawn_overrides: {visible: false}` 隱藏外觀，同時保留
碰撞、關節和感測器。`visible` 為布林值，預設為 `true`。未知的覆寫鍵會報錯。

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

日光與地面預設開啟，可將 `light` 或 `ground_plane` 設為 `false` 關閉。
`light` 接受 `intensity`（非負）、`color`（漫反射 RGB，各值 0 到 1）及
`direction`（非零 XYZ 光線向量）。內層 `spawn_overrides` 的 `intensities`、
`colors`、`direction` 優先。此處的 `visible: false` 會移除光源，
在 `ground_overrides` 中則只隱藏地面外觀。

地面 `size` 以公尺指定平面長寬（碰撞面仍無限延伸），加上第三個值可建立
頂面位於 Z = 0 的長方體。將 `size` 換成 `usd_path: models/floor` 可從與
機器人相同的搜尋根目錄載入本機 SDF 模型，不接受遠端 URI。SDF 沒有對應的
`angle`/`angles`（角直徑）、`labels`、`taxonomy` 或 USD `scales`，使用時會報錯。

設定 `physics_engine` 或 `GZ_PHYSICS_ENGINE` 時，啟動流程會驗證 Gazebo
載入的引擎。驗證失敗時，`gz-up` 和場景驅動程式都會回傳非零結束碼。

<a name="external-io"></a>

### 外部 I/O 層

在 `.env.local` 設定 `GZ_IO_PLUGIN=my_io:attach`，並在 `GZ_IO_PLUGIN_PATH`
以冒號分隔掛載的 Python 目錄。驅動程式會在解除暫停前呼叫
`attach(world_name, model_name, config)`。API v1 提供感測器與關節主題、
網路識別資訊及可寫入的 `io_dir`。預設使用暫存目錄。可透過
[選用設定檔](../config/io.setup.toml) 設定 `GZ_IO_DIR`，與輔助容器共用檔案。
外掛失敗時會停止執行。掛載與清理方式請見 [I/O 介面規格](io-plugin.md)。
每次執行只呼叫一次外掛。請用發行說明中的摘要鎖定 headless 映像版本。
可掛載 Python 目錄或將其複製到衍生映像中。請用 `write_io_file` 寫入 TF 等主題的設定檔，最後呼叫 `mark_ready()`。

<a name="io-versioning"></a>

#### 版本規則

新增感測器 `kind` 或選用的 `config` 鍵時，`api_version` 仍為 1。
外掛遇到未知的 `kind` 時，必須發出警告，跳過該項目並繼續執行。
只有不相容的變更才會提高版本號，例如移除或重新命名 `config` 鍵或 `Sensor` 欄位、
變更欄位的型別或含義、重新定義既有的 `kind`，或變更每次執行呼叫一次的規則、
清理順序或 `ready` 標記的內容。

v1 目前的種類為
`rgb`、`depth`、`lidar_2d`、`lidar_3d`、`imu`、`joint_state`、`cmd_vel`、
`camera_info`、`joint_command`、`clock`、`tf`。

隨附的 gz-sim 8.16.0 會採用 PosePublisher 有效的 `<topic>` 設定。探索時，`links` 會顯示為 `/links`，啟用 `static_publisher` 後還會列出 `/links_static`。無效的主題會在探索時引發 `ValueError`。

<a name="stopping-a-driver"></a>

### 停止驅動程式

在執行 `just run scene` 的互動式終端機按 Ctrl+C 即可停止場景。如果 exec 用戶端被終止，驅動程式可能仍在容器內執行。若需從另一個終端機停止，請在啟動時記下 PID。以下範例假設 headless 容器已啟動並等待指令。

```bash
just docker exec -t headless -T -- bash -ec '
  if [[ ! -f script/run_scene.sh ]]; then cd src/gazebo; fi
  echo "$$" > /tmp/gazebo-driver.pid
  exec bash script/run_scene.sh /opt/gazebo/example/worlds/pendulum.sdf
'
```

在同一工作副本的另一個主機終端機中，向同一容器內的驅動程式傳送訊號。PID 檔僅供目前這次執行使用。

```bash
just docker exec -t headless -T -- bash -ec 'kill -INT "$(cat /tmp/gazebo-driver.pid)"'
```

驅動程式收到 SIGINT 後會關閉自己啟動的 Gazebo 程序，容器可繼續執行下一個場景。要停止此工作副本的整個專案並移除檢視器，請執行 `just docker stop`。

<a name="python-output"></a>

### Python 輸出 API

以 `self.setup_output()` 建立輸出，使用 `out.register(callback, kinds=["rgb"])`
訂閱資料，再在迴圈呼叫 `self.step_output(out)`，由驅動程式從世界統計取得讀取時間與迭代次數。
預設模式為 `GZ_OUTPUT_MODE=python`。

感測器訊息使用原始時間戳記，且 `stamp_estimated=False`。若模擬從零開始且
`max_step_size` 固定，驅動程式會依感測器時間戳記換算 `physics_step`。
若時間戳記為負值或不是步長的整數倍，則會引發 `ValueError`。
只傳回資料的讀取器必須提供讀取時間與迭代次數，手動呼叫時使用
`out.step(stamp, physics_step=step)`，產生的影格會標記 `stamp_estimated=True`。

<a name="container-permissions"></a>

## 容器權限

容器以與主機相同的 UID 執行，預設停用 privileged 模式。
如需特定裝置，請在 `setup.local.toml` 設定對應的掛載。

```toml
[[devices.bindings]]
path = "/dev/video0:/dev/video0"
```

<a name="smoke-tests"></a>

## 冒煙測試

執行 `just docker build -t test` 進行建置檢查，執行 `bash script/ci/stream_smoke.sh` 進行 WebSocket 整合測試。請參閱 [TEST.md](test/TEST.md) 與[組織設定](ORG_SETUP.md)。

執行 `bash script/ci/gui_runtime.sh`，確認 Gazebo 在 Xvfb 下使用軟體 OpenGL 渲染擺錘場景。指令會將 GUI 截圖及日誌存到 `.demo-artifacts/gui-runtime/`。CI 會將這些檔案上傳為 `gazebo-gui-runtime` 成品。

安裝 Python 3、pytest、NumPy 和 PyYAML 後，即可在本機執行檢查。
`./script/test --changed` 會依與 `origin/main` 的共同祖先之間的差異（含未提交的變更）選擇檢查，`./script/test --all` 則執行所有本機檢查。可設定 `GZ_TEST_BASE` 以指定其他比較基準。
指令會列出選定的群組，並在本機執行 Python 單元測試與 README 檢查。建置、Bats 與整合測試由 CI 執行。

執行 `git config core.hooksPath .githooks` 可啟用選用的 pre-push hook。它會在暫存工作樹中對即將推送的提交執行 `script/test --changed`。
推送新分支時，hook 會使用該遠端的本機 main 追蹤參照，找不到時則使用 `origin/main`。

如需重現物理實驗，或比較 Gazebo、Isaac Sim 與 MuJoCo，請參閱 [Gazebo 物理測試](https://github.com/ycpss91255-lab/gazebo_physics_test)。

CI 會掃描 `.base` 以外由 Git 追蹤的文字檔，檢查組織密鑰
`FORBIDDEN_NAMES` 所列的名稱。若清單為空，CI 只會在來自 fork 或由
`dependabot[bot]` 觸發的 `pull_request` 執行中略過掃描。Dependabot 的略過是暫時措施，
等 Dependabot 能讀取該 secret 後就恢復（ycpss91255-lab/.github#119）。

<a name="release-tags"></a>

## 發行標籤

推送以 `v` 開頭的標籤會執行 CI。只有 `vX.Y.Z` 和 `vX.Y.Z-rcN` 能在 CI 通過後啟動發行工作。標籤格式錯誤會導致 CI 失敗。

<a name="release-promotion"></a>

## 將候選版升級為正式版

推送 `vX.Y.Z-rcN` 標籤，並等待 Main CI/CD 成功。接著將 `vX.Y.Z` 標籤推送到與該版本編號最高的候選版具有相同 Git 樹的提交。若 Git 樹有變更，請推送編號更高的候選版，並再次等待 CI 成功。

<a name="upstream-version-tracking"></a>

## 上游版本追蹤

**Bot: Gazebo Upstream Versions** 工作流程於每週一 05:17 UTC 執行。
它比對 Docker Hub 的 `osrf/ros:jazzy-desktop-full` 及其變體標籤摘要、
OSRF Noble amd64 的 `gz-harmonic` 與 `libgz-sim8` 候選版本，以及
ROS Noble amd64 的 `ros-jazzy-ros-gz` 候選版本。模擬器使用 OSRF 套件，ROS vendor 版本僅供比對。

機器人維護一筆追蹤議題，並在上游版本重新一致時關閉議題。
請分開審查映像摘要更新的拉取請求與套件變更。更新套件固定版本時，請一併更新基準。本機預覽需要 Docker Buildx。
可手動執行工作流程並啟用 dry-run，或在本機執行
`python3 script/ci/track_upstream.py run --dry-run` 預覽結果。

<a name="pr-checklist"></a>

## PR 檢查清單

GUI 驗收與 CI 維護方式請參閱[貢獻指南](../CONTRIBUTING.md)。

- 執行 `bash script/ci/record_demo.sh`，在本機錄製擺錘示範影片。
- 使用 `gh pr create --attach` 或 `gh pr edit --attach` 附上 `.demo-artifacts/demo.mp4`。請參閱[錄製與附件指令](test/TEST.md#pr-demo-recording)。
