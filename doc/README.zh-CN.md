# gazebo

**[English](../README.md)** | **[繁體中文](README.zh-TW.md)** | **[简体中文](README.zh-CN.md)** | **[日本語](README.ja.md)**

基于 `osrf/ros:jazzy-desktop-full` 的 ROS 2 Jazzy 和 Gazebo Harmonic 开发容器。统一的资产转换层提供 Gazebo 所需的 SDF、URDF 和网格。本仓库使用放在 `models/` 中的转换结果，并通过 `GZ_SIM_RESOURCE_PATH` 解析路径。

系统由仿真和查看器两层组成。本仓库运行仿真，由 `stream` 阶段提供 WebSocket 协议。静态的 `gazebo_web_viewer` 在浏览器中渲染场景，查看器容器无需 GPU。

## 系统要求

- Linux、Docker Engine、Compose 插件和 `just`。
- `gui` 需要 X11 显示环境。无头物理仿真和 WebSocket 服务器可在 CPU 上运行。

## 快速开始

先运行 `./script/checkout_identity.sh isolate`，为各工作副本设置独立的镜像与项目名称。容器启动后，通过 `just docker exec -t stream gz-up stream` 启动仿真。多实例使用 `multi_run -p`，并在各自的 `.env.local` 设置不同的 `GZ_PARTITION`、`ROS_DOMAIN_ID` 和端口。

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

## 本地模型与网格

如果 URDF 引用 `package://my_robot/meshes/body.dae`，请将文件放在 `models/my_robot/meshes/body.dae`。Gazebo 会将 URI 改写为 `model://my_robot/meshes/body.dae`。Gazebo 和 WebSocket 服务器的 `GZ_SIM_RESOURCE_PATH` 都必须包含 `my_robot` 的**父目录**，多个目录用冒号分隔。Compose 默认包含 `/opt/gazebo/models` 和 `/opt/gazebo/example/worlds`。

## 浏览器查看器

后台启动 stream 阶段也会启动查看器，默认地址为 `http://127.0.0.1:5173/`。使用 `GZ_VIEWER_IMAGE` 指定本地镜像，或设置 `GZ_SKIP_STREAM_POST_RUN=1` 自行管理查看器。

启动 `stream`，将 [gazebo_web_viewer](https://github.com/ycpss91255-lab/gazebo_web_viewer) 连接到 `ws://<仿真主机>:9002`。使用浏览器能访问的地址，并让仿真容器使用 host 网络，供 Gazebo Transport 发现服务。查看器通过 gzweb 和 WebGL 在浏览器中渲染场景、姿态和网格。

## 启动配置

将 `config/host.yaml.example` 复制为 `config/host.yaml`，可设置浏览器访问地址、端口和物理引擎。工作负载的环境变量优先。模型只读挂载示例见 `setup.gazebo_sample.toml`。

在 `.env.local` 中设置变量。WebSocket 设置适用于 `stream`。

| 变量 | 默认值 | 用途 |
|---|---|---|
| `GZ_WORLD` | `empty.sdf` | 世界 SDF 路径、已安装的名称或 Fuel URL |
| `GZ_RUN` | `1` | `1` 表示启动即运行，`0` 表示启动时暂停 |
| `GZ_VERBOSE` | `3` | Gazebo 日志详细程度，0 至 4 |
| `GZ_SIM_EXTRA_ARGS` | 未设置 | 以空白字符分隔的 `gz sim` 附加参数 |
| `GZ_BRIDGE_CONFIG` | 未设置 | 容器中的桥接 YAML 路径 |
| `GZ_WS_PORT` | `9002` | WebSocket 端口，1–65535，开头不能为零 |
| `GZ_WS_PUBLICATION_HZ` | `60` | WebSocket 发布频率上限 |
| `GZ_WS_MAX_CONNECTIONS` | `-1` | 连接数上限，`-1` 表示无限制 |
| `GZ_WS_AUTH_KEY` | 未设置 | 客户端认证密钥 |
| `GZ_WS_ADMIN_AUTH_KEY` | 未设置 | 管理员认证密钥 |
| `GZ_WS_WAIT_TIMEOUT` | `120` | 启动 WebSocket 服务器前等待世界就绪的秒数 |

### ROS 桥接

在 `.env.local` 中加入 `GZ_BRIDGE_CONFIG=/opt/gazebo/example/ros_gz_bridge/clock.yaml`，即可随 Gazebo 启动 `ros_gz_bridge parameter_bridge`，将仿真时间传给 ROS。世界运行时，在已加载 ROS 环境的终端中检查。

```bash
ros2 topic echo /clock --once
```

## 冒烟测试

运行 `just docker build -t test` 进行构建检查，运行 `bash script/ci/stream_smoke.sh` 进行 WebSocket 集成测试。参见 [TEST.md](test/TEST.md) 和[组织设置](ORG_SETUP.md)。

## PR 检查清单

- 运行 `bash script/ci/record_demo.sh`，在本地录制摆锤演示视频。
- 使用 `gh pr create --attach` 或 `gh pr edit --attach` 附上 `.demo-artifacts/demo.mp4`。参见[录制与附件命令](test/TEST.md#pr-demo-recording)。
