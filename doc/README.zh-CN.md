<a name="gazebo"></a>

# gazebo

**[English](../README.md)** | **[繁體中文](README.zh-TW.md)** | **[简体中文](README.zh-CN.md)** | **[日本語](README.ja.md)**

Gazebo Harmonic 开发容器基于 `ubuntu:24.04`，不含 ROS。统一的资产转换层提供 Gazebo 所需的 SDF、URDF 和网格。本仓库使用放在 `models/` 中的转换结果，并通过 `GZ_SIM_RESOURCE_PATH` 解析路径。

系统由仿真和查看器两层组成。本仓库运行仿真，由 `stream` 阶段提供 WebSocket 协议。静态的 `gazebo_web_viewer` 在浏览器中渲染场景，查看器容器无需 GPU。

<a name="official-image"></a>

## 与官方镜像的差异

[Dockerfile](../Dockerfile) 从 `packages.osrfoundation.org` 安装固定版本的 Harmonic 软件包。主机与仿真器都不需要安装 ROS。

外部镜像默认使用 `config/upstream-versions.json` 中的标签和摘要。机器人每周通过拉取请求提议更新摘要。机器人会为每个 `ros:jazzy` 摘要匹配与所有已安装 Jazzy 软件包版本一致的已签名 apt 快照。ROS 示例构建程序会在安装前后检查版本。OSRF 可能从索引中移除旧版软件包。若 apt 找不到指定版本，请检查 Noble 索引，同时审查 Dockerfile 中的固定版本和 `config/gazebo/harmonic.lock` 后再构建。构建会停止，不会自动改用新版。

| 项目 | 本项目的变更 |
|---|---|
| 启动 | 加入 `gz-up`。`gui`、`headless` 和 `stream` 阶段启动后等待命令。Compose 只为 `gui` 启用 X11。 |
| 仿真与串流 | 安装 `gz-harmonic` + `gz-launch7-cli`，并提供串流阶段使用的 WebSocket 启动模板。 |
| 开发 | 创建 UID/GID 与主机一致的非 root 账户。`test` 服务另含 pytest、Bats、ShellCheck 和 Hadolint。 |

<a name="prerequisites"></a>

## 系统要求

- Linux、Docker Engine、Compose 插件和 `just`。
- 下载和启动脚本需要 Git、Bash 与 Python 3。WebSocket 集成测试也需要在主机安装 Node.js 和 npm。
- `gui` 需要 X11 显示环境。无头物理仿真和 WebSocket 服务器可在 CPU 上运行。

<a name="quick-start"></a>

## 快速开始

先运行 `./script/checkout_identity.sh isolate`，为各工作副本设置独立的镜像与项目名称。命令也会将各工作副本专用的 `GZ_PARTITION`、`ROS_DOMAIN_ID`（1–101）、`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` 和 Gazebo Transport 的回环接口设置 `GZ_IP=127.0.0.1` 补入 `.env.local`。自动分配时会跳过 `mujoco_ros_io` 默认使用的域 73。启动容器时，`just docker run` 也会补入缺少的设置。接着通过 `just docker exec -t stream gz-up stream` 启动仿真。

`gz-up stream` 会将 SIGINT 和 SIGTERM 转发给子进程。如果子进程在关闭时异常退出，启动程序会返回非零退出码。

在 WSL 上，请设置 `GALLIUM_DRIVER=d3d12`，并将 WSL 库目录加入 `LD_LIBRARY_PATH`。镜像中的 `gz sim` 会自动预加载 `libd3d12core.so`，让相机在关闭期间仍能使用该库。通过 `gz-up`、`docker exec` 或 `--entrypoint bash` 启动时也适用。

默认 `LOCALHOST` 模式下，所有目标都能通过 Docker 桥接网络访问外网，`GZ_WORLD` 可使用 Fuel 网址，开发环境也能下载软件包。`devel`、`gui`、`headless` 和 `test` 不发布端口。只有 `stream` 在主机回环接口开放 WebSocket 和查看器端口。查看器与仿真容器共享网络。请使用 `docker exec` 或用 `--network container:<sim>` 让附属容器共享网络。除了 `gui` 为了 X11 共享主机 IPC，其余目标都使用独立 IPC。所有目标都必须设置 `SUBNET` 才能使用主机网络、局域网的 `GZ_IP` 或非空的 `GZ_RELAY`。

多实例使用 `multi_run -p`，每个实例使用自己的工作副本与不同的 WebSocket 和查看器端口。若要启用跨主机 ROS 2，在仿真端的 `.env.local` 及客户端设置 `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET`，并使用相同的 `ROS_DOMAIN_ID`。若也要跨主机共享 Gazebo Transport 话题，请使用相同的 `GZ_PARTITION`，并将各端的 `GZ_IP` 设为自己的局域网 IPv4 地址。两台主机相互发现时，请将各端的 `GZ_RELAY` 设置为对端的局域网 IPv4 地址，并在两端设置 `GZ_DISCOVERY_MSG_PORT=11317` 和 `GZ_DISCOVERY_SRV_PORT=11318`。中继用于应对局域网组播发现不稳定的情况，专用 UDP 端口可将此会话的发现流量与使用默认端口的进程隔开。修改 `.env.local` 后请重新创建容器。

只要主机 `/var/tmp` 中的自动 ROS 域保留链接仍在，重启后就能沿用已保存的 ID。如果主机对 `/var/tmp` 采用 30 天清理策略，闲置的保留记录可能会被清除。如果其他工作副本已占用保存的域，请在 `.env.local` 中显式设置未使用的 `ROS_DOMAIN_ID`，然后重新创建容器。分配时会回收指向已删除工作副本的保留链接。如果工作副本是在此变更前配置的，请运行一次 `./script/checkout_identity.sh isolate`，将现有的保留记录保存到 `/var/tmp`。请先停止工作副本的容器，再删除工作副本。

| 用途 | 构建 | 运行 |
|---|---|---|
| 启动无头仿真 | `just docker build -t headless` | `just docker run -t headless -d` → `just docker exec -t headless gz-up headless` |
| 打开开发终端 | `just docker build` | `just docker run` |
| 打开 Gazebo 桌面界面 | `just docker build -t gui` | `just docker run -t gui -d` → `just docker exec -t gui gz-up gui` |
| 通过 WebSocket 提供仿真数据 | `just docker build -t stream` | `just docker run -t stream -d` |

Compose 将 ROS 工作区挂载到 `~/work`，并将仓库示例挂载到 `/opt/gazebo/example`。要运行摆锤示例，请在启动前将以下设置加入本地 `.env.local`。

```dotenv
GZ_WORLD=/opt/gazebo/example/worlds/pendulum.sdf
```

使用 `just docker stop` 停止项目。

<a name="checkout-cleanup"></a>

### 清理独立工作副本

删除独立工作副本前，先生成 Compose 配置，再运行 `./script/checkout_identity.sh show` 确认项目名和镜像仓库。在该副本中运行 `just docker stop`。如需一并移除镜像标签，将输出中的完整仓库名去掉 `:<stage>`，用 `docker image ls <repository>` 列出标签，再用 `docker image rm <repository>:<stage>` 移除指定标签。

<a name="models"></a>

## 本地模型与网格

如果 URDF 引用 `package://my_robot/meshes/body.dae`，请将文件放在 `models/my_robot/meshes/body.dae`。Gazebo 会将 URI 改写为 `model://my_robot/meshes/body.dae`。Gazebo 和 WebSocket 服务器的 `GZ_SIM_RESOURCE_PATH` 都必须包含 `my_robot` 的**父目录**，多个目录用冒号分隔。Compose 默认包含 `/opt/gazebo/models` 和 `/opt/gazebo/example/worlds`。

<a name="cache-layout"></a>

## 缓存与日志目录

默认的 [setup.toml](../setup.toml) 会绑定挂载这些目录。查看 `.env.generated` 中的 `WS_PATH` 确认主机上的实际根目录。即使 Compose 项目不同，指向同一工作区的副本仍会共享这些目录。运行 `just docker stop` 后，主机目录仍会保留。

| 主机目录 | 容器目录 | 用途 |
|---|---|---|
| `${WS_PATH}/gz-sim/fuel` | `~/.gz/fuel` | Gazebo Fuel 资源缓存 |
| `${WS_PATH}/gz-sim/gui` | `~/.gz/gui` | Gazebo GUI 设置 |
| `${WS_PATH}/gz-sim/log` | `~/.gz/sim/log` | Gazebo 仿真日志 |
| `${WS_PATH}/ros/log` | `~/.ros/log` | ROS 日志 |

<a name="browser-viewer"></a>

## 浏览器查看器

后台启动 stream 阶段也会启动查看器 `ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc3`，默认地址为 `http://127.0.0.1:5173/`。使用 `GZ_VIEWER_IMAGE` 指定本地镜像，或设置 `GZ_SKIP_STREAM_POST_RUN=1` 自行管理查看器。

启动 `stream`，将 [gazebo_web_viewer](https://github.com/ycpss91255-lab/gazebo_web_viewer) 连接到 `ws://<仿真主机>:9002`。在 `LOCALHOST` 模式下请使用本机浏览器或 SSH 隧道。查看器通过 gzweb 和 WebGL 在浏览器中渲染场景、姿态和网格。
若要达到 60 fps，请使用支持 GPU 硬件加速 WebGL 的浏览器。软件 WebGL 的帧率可能较低。

浏览器查看器使用 WebSocket 数据绘制场景，无法显示 Gazebo 桌面菜单或面板，也不支持 `livestream.ui: ui` 模式。要使用桌面界面，请启动 `gui` 阶段。

<a name="launcher"></a>

## 启动配置

将 `config/host.yaml.example` 复制为 `config/host.yaml`，可设置浏览器访问地址、端口和物理引擎。工作负载的环境变量优先。模型只读挂载示例见 `setup.gazebo_sample.toml`。

在 `.env.local` 中设置变量。WebSocket 设置适用于 `stream`。

| 变量 | 默认值 | 用途 |
|---|---|---|
| `GZ_WORLD` | `empty.sdf` | 世界 SDF 路径、已安装的名称或 Fuel URL |
| `GZ_RUN` | `1` | `1` 表示启动即运行，`0` 表示启动时暂停 |
| `GZ_VERBOSE` | `3` | Gazebo 日志详细程度，0 至 4 |
| `GZ_SIM_EXTRA_ARGS` | 未设置 | 以空白字符分隔的 `gz sim` 附加参数 |
| `GZ_WS_PORT` | `9002` | WebSocket 端口，1–65535，开头不能为零 |
| `GZ_WS_PUBLICATION_HZ` | `120` | WebSocket 发布频率上限 |
| `GZ_WS_MAX_CONNECTIONS` | `-1` | `-1` 表示无限制。Harmonic 会计入所有已建立的连接，包括空闲连接，并在收到消息时检查上限。超过上限时，会关闭发送该消息的连接，关闭代码为 `1008`，原因为 `max_connections`。上限为 `1` 时，新客户端可以先连接并保持空闲，现有查看器下次发送消息时可能被断开，之后新客户端即可收发消息。 |
| `GZ_WS_AUTH_KEY` | 未设置 | 客户端认证密钥 |
| `GZ_WS_ADMIN_AUTH_KEY` | 未设置 | 管理员认证密钥 |
| `GZ_WS_WAIT_TIMEOUT` | `120` | 启动 WebSocket 服务器前等待世界就绪的秒数 |

<a name="ros-bridge"></a>

### ROS 桥接

[gazebo_ros_io v0.1.0-rc3](https://github.com/ycpss91255-lab/gazebo_ros_io/releases/tag/v0.1.0-rc3) · 请在装有 Docker 的 Linux 主机上，从仓库根目录加载已审核的镜像设置，按摘要拉取两个镜像，再运行示例。

```bash
source script/ci/ros_io.sh
docker pull "$ROS_LAYER_IMAGE"
docker pull "$ROS_SIDECAR_IMAGE"
bash script/ci/ros_example.sh
```

默认的 `LOCALHOST` 模式下，模拟器使用 `--network bridge`，不对外开放端口，仍可从 Fuel 下载模型。边车和 ROS 客户端通过 `--network container:<sim>` 或 `docker exec` 共享模拟器的网络命名空间。边车将 Fast DDS 限制在回环接口。设置 `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` 后，三者均使用主机网络。

脚本会检查域隔离，启动仿真层与 Jazzy 边车容器，再用 colcon 构建并测试两个包。它会读取 `/joint_states`、订阅 `/camera/image` 并发布 `/cmd_vel`。请确认 `[FRAME OK]` 显示 640×480 且位移超过 0.05 米。退出时脚本会移除容器。

<a name="driver"></a>

## 驱动程序配置

用 `just docker run -t headless -d` 启动空闲容器，再运行
`just run scene example/camera_bot.yaml`。使用串流容器时，在运行场景时设置
`GZ_SCENE_STAGE=stream`。用 `--driver file.py` 加载一个 `GzDriver`
子类，类的 `WORLD` 可覆盖场景参数。

场景可使用 SDF 或 YAML。YAML 支持 `robot`、`objects` 和
`environment`。位置使用米，RPY 使用度，物体支持 `count`、
`spacing` 和 `mobility`。通过 `MODEL_PATH` 查找模型，传感器在 SDF 中定义。
[ROS 2 Jazzy 示例](../example/ros2/README.zh-CN.md)

`GZ_SCENE_STAGE` 默认为 `headless`。请从仓库目录运行场景命令，
仓库可以位于工作区根目录或 `<workspace>/src/gazebo`。

机器人和物体可用 `spawn_overrides: {visible: false}` 隐藏外观，同时保留
碰撞、关节和传感器。`visible` 为布尔值，默认为 `true`。未知的覆盖键会报错。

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

日光和地面默认开启，可将 `light` 或 `ground_plane` 设为 `false` 关闭。
`light` 接受 `intensity`（非负）、`color`（漫反射 RGB，各值 0 到 1）和
`direction`（非零 XYZ 光线向量）。内层 `spawn_overrides` 的 `intensities`、
`colors`、`direction` 优先。此处的 `visible: false` 会移除光源，
在 `ground_overrides` 中则只隐藏地面外观。

地面 `size` 以米指定平面长宽（碰撞面仍无限延伸），加上第三个值可创建
顶面位于 Z = 0 的长方体。将 `size` 换成 `usd_path: models/floor` 可从与
机器人相同的搜索根目录加载本地 SDF 模型，不接受远程 URI。SDF 没有对应的
`angle`/`angles`（角直径）、`labels`、`taxonomy` 或 USD `scales`，使用时会报错。

设置 `physics_engine` 或 `GZ_PHYSICS_ENGINE` 时，启动流程会验证 Gazebo
加载的引擎。验证失败时，`gz-up` 和场景驱动程序均以非零状态退出。

<a name="external-io"></a>

### 外部 I/O 层

在 `.env.local` 中设置 `GZ_IO_PLUGIN=my_io:attach`，并在 `GZ_IO_PLUGIN_PATH`
中用冒号分隔挂载的 Python 目录。驱动程序会在解除暂停前调用
`attach(world_name, model_name, config)`。API v1 提供传感器和关节话题、
网络标识信息以及可写的 `io_dir`。默认使用临时目录。可通过
[可选配置文件](../config/io.setup.toml) 设置 `GZ_IO_DIR`，与辅助容器共享文件。
插件失败时会停止运行。挂载和清理方法请参阅 [I/O 接口规范](io-plugin.md)。
每次运行只调用一次插件。请用发行说明中的摘要锁定 headless 镜像版本。
可挂载 Python 目录或将其复制到派生镜像中。请用 `write_io_file` 写入 TF 等话题的配置文件，最后调用 `mark_ready()`。

<a name="io-versioning"></a>

#### 版本规则

新增传感器 `kind` 或可选的 `config` 键时，`api_version` 仍为 1。
插件遇到未知的 `kind` 时，必须发出警告，跳过该条目并继续运行。
只有不兼容的变更才会提高版本号，例如删除或重命名 `config` 键或 `Sensor` 字段、
改变字段的类型或含义、重新定义已有的 `kind`，或改变每次运行调用一次的规则、
清理顺序或 `ready` 标记的内容。

v1 当前的种类为
`rgb`、`depth`、`lidar_2d`、`lidar_3d`、`imu`、`joint_state`、`cmd_vel`、
`camera_info`、`joint_command`、`clock`、`tf`。

随附的 gz-sim 8.16.0 会采用 PosePublisher 有效的 `<topic>` 设置。发现时，`links` 会显示为 `/links`，启用 `static_publisher` 后还会列出 `/links_static`。无效的主题会在发现时引发 `ValueError`。

<a name="stopping-a-driver"></a>

### 停止驱动程序

在运行 `just run scene` 的交互式终端中按 Ctrl+C 即可停止场景。如果 exec 客户端被终止，驱动程序可能仍在容器内运行。如需从另一终端停止，请在启动时记录 PID。以下示例假设 headless 容器已启动并等待命令。

```bash
just docker exec -t headless -T -- bash -ec '
  if [[ ! -f script/run_scene.sh ]]; then cd src/gazebo; fi
  echo "$$" > /tmp/gazebo-driver.pid
  exec bash script/run_scene.sh /opt/gazebo/example/worlds/pendulum.sdf
'
```

在同一工作副本的另一个主机终端中，向同一容器内的驱动程序发送信号。PID 文件仅用于当前这次运行。

```bash
just docker exec -t headless -T -- bash -ec 'kill -INT "$(cat /tmp/gazebo-driver.pid)"'
```

驱动程序收到 SIGINT 后会关闭自己启动的 Gazebo 进程，容器可继续运行下一个场景。要停止此工作副本的整个项目并移除查看器，请运行 `just docker stop`。

<a name="python-output"></a>

### Python 输出 API

用 `self.setup_output()` 创建输出，使用 `out.register(callback, kinds=["rgb"])`
订阅数据，再在循环中调用 `self.step_output(out)`，由驱动程序从世界统计获取读取时间与迭代次数。
默认模式为 `GZ_OUTPUT_MODE=python`。

传感器消息使用原始时间戳，且 `stamp_estimated=False`。若仿真从零开始且
`max_step_size` 固定，驱动程序会根据传感器时间戳换算 `physics_step`。
如果时间戳为负值或不是步长的整数倍，则会引发 `ValueError`。
只返回数据的读取器必须提供读取时间与迭代次数，手动调用时使用
`out.step(stamp, physics_step=step)`，生成的帧会标记 `stamp_estimated=True`。

<a name="container-permissions"></a>

## 容器权限

容器以与主机相同的 UID 运行，默认禁用 privileged 模式。
如需特定设备，请在 `setup.local.toml` 中添加相应的映射。

```toml
[[devices.bindings]]
path = "/dev/video0:/dev/video0"
```

<a name="smoke-tests"></a>

## 冒烟测试

运行 `just docker build -t test` 进行构建检查，运行 `bash script/ci/stream_smoke.sh` 进行 WebSocket 集成测试。参见 [TEST.md](test/TEST.md) 和[组织设置](ORG_SETUP.md)。

运行 `bash script/ci/gui_runtime.sh`，确认 Gazebo 在 Xvfb 下使用软件 OpenGL 渲染摆锤场景。脚本会将 GUI 截图和日志保存到 `.demo-artifacts/gui-runtime/`。CI 会将这些文件上传为 `gazebo-gui-runtime` 构建产物。

安装 Python 3、pytest、NumPy 和 PyYAML 后，即可在本地运行检查。
`./script/test --changed` 会根据与 `origin/main` 的共同祖先之间的差异（含未提交的改动）选择检查，`./script/test --all` 则运行所有本地检查。可设置 `GZ_TEST_BASE` 来指定其他比较基准。
命令会列出选定的分组，并在本地运行 Python 单元测试与 README 检查。构建、Bats 与集成测试由 CI 运行。

运行 `git config core.hooksPath .githooks` 可启用可选的 pre-push hook。它会在临时工作树中对即将推送的提交运行 `script/test --changed`。
推送新分支时，hook 会使用该远程的本地 main 跟踪引用，找不到时则使用 `origin/main`。

如需复现物理实验，或比较 Gazebo、Isaac Sim 与 MuJoCo，请参阅 [Gazebo 物理测试](https://github.com/ycpss91255-lab/gazebo_physics_test)。

CI 会扫描 `.base` 以外由 Git 跟踪的文本文件，检查组织密钥
`FORBIDDEN_NAMES` 所列的名称。若列表为空，CI 只会在来自 fork 或由
`dependabot[bot]` 触发的 `pull_request` 运行中跳过扫描。Dependabot 的跳过是临时措施，
待 Dependabot 能读取该 secret 后即恢复（ycpss91255-lab/.github#119）。

<a name="release-tags"></a>

## 发布标签

推送以 `v` 开头的标签会运行 CI。只有 `vX.Y.Z` 和 `vX.Y.Z-rcN` 能在 CI 通过后启动发布任务。标签格式错误会导致 CI 失败。

<a name="release-promotion"></a>

## 将候选版本提升为正式版本

推送 `vX.Y.Z-rcN` 标签，并等待 Main CI/CD 成功。然后将 `vX.Y.Z` 标签推送到与该版本编号最高的候选版本具有相同 Git 树的提交。如果 Git 树有变化，请推送编号更高的候选版本，并再次等待 CI 成功。

<a name="upstream-version-tracking"></a>

## 上游版本跟踪

**Bot: Gazebo Upstream Versions** 工作流于每周一 05:17 UTC 运行。
它比较 Docker Hub 的 `osrf/ros:jazzy-desktop-full` 及其变体标签摘要、
OSRF Noble amd64 的 `gz-harmonic` 和 `libgz-sim8` 候选版本，以及
ROS Noble amd64 的 `ros-jazzy-ros-gz` 候选版本。仿真器使用 OSRF 软件包，ROS vendor 版本仅供比较。

机器人维护一条跟踪议题，并在上游版本重新一致时关闭议题。
请分别审查镜像摘要更新的拉取请求和软件包变更。更新软件包固定版本时，请同步更新基准。本地预览需要 Docker Buildx。
可手动运行工作流并启用 dry-run，或在本地执行
`python3 script/ci/track_upstream.py run --dry-run` 预览结果。

<a name="pr-checklist"></a>

## PR 检查清单

GUI 验收与 CI 维护方式请参阅[贡献指南（繁体中文）](../CONTRIBUTING.md)。

- 运行 `bash script/ci/record_demo.sh`，在本地录制摆锤演示视频。
- 使用 `gh pr create --attach` 或 `gh pr edit --attach` 附上 `.demo-artifacts/demo.mp4`。参见[录制与附件命令](test/TEST.md#pr-demo-recording)。
