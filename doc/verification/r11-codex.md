# R11 independent verification of gazebo

Target revision [`a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d`](https://github.com/ycpss91255-lab/gazebo/commit/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d). Reference revision [`fd987abfd2e0e0e8052edf4e7de42125ddcb5034`](https://github.com/ycpss91255-lab/isaac/commit/fd987abfd2e0e0e8052edf4e7de42125ddcb5034) in `isaac`.

PRESENT means demonstrated in this round. PARTIAL covers a reduced counterpart or one identified by source inspection with execution pending. MISSING means the audited surface has no identified counterpart. N/A gives the reason the reference behavior does not transfer.

## Cross-repository summary

Both simulator main checkouts built their stream stages on core.cyc-nuc-003 and both published RC1 viewers rendered moving pendulums. Both loaded camera_bot and warehouse_pushback. The Gazebo probe captured the transition from connected to rendered. The MuJoCo example canvases were stable after settling during the short capture. Warehouse interaction and sensor parity remain partial.
A-212, B-218, D1, planar drive and loaded precision passed their target law checks on both engines. The μ=1 Coulomb slide-law check is N/A because tipping can occur. A-212 high-stiffness sag diverged from Isaac, B-218 lacks an Isaac pitch comparison, and D1 contact-only back-off is unavailable on a like-for-like Isaac lane. Planar tracking has no timed Isaac trace. Load precision agreed to within 0.5% at both gains.
All 33 linked law-video entries reported a nominal 60 fps. Gazebo D1-viz retained 92 of 300 frames under duplicate filtering. The two #209 clips intentionally hold a static scene. FPS metadata and duplicate filtering leave exact simulation-clock alignment open where matching telemetry is absent.
P1. Add per-example state and canvas checks for the pinned viewer image and an actuation test for warehouse_pushback. P2. Capture aligned Isaac B-218 pitch, D1 loaded/unloaded traces, and a timed planar trajectory. P3. Put a closing issue reference and evidence checklist in each PR.

## Runtime on core.cyc-nuc-003

Isolated checkout using `./script/checkout_identity.sh isolate`. Executed `just docker build -t stream`, `GZ_VIEWER_IMAGE=ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1 just docker run -t stream -d`, and `just docker exec -T -t stream gz-up stream`. Ran each YAML in a fresh stack using `GZ_SCENE_STAGE=stream just run scene example/<name>.yaml`. Browser screenshots were captured after connect and again 1.3 s later. Owner labels were added in the disposable checkout.

| Test | Result |
| --- | --- |
| pendulum | PRESENT · moving canvas; 556 sampled WS messages |
| camera_bot.yaml | PRESENT · decoded and rendered; 171 messages. Camera output and control remain untested. |
| warehouse_pushback.yaml | PRESENT · rendered after initial waiting screen; 172 messages. Push/contact control remains untested. |
| stop | PARTIAL · project-scoped stop removed simulator and viewer. Automatic orphan reclaim was disabled in the disposable checkout to protect shared host resources. |

![camera_bot 2](evidence/r11-codex/camera_bot-2.png)

![pendulum 1](evidence/r11-codex/pendulum-1.png)

![pendulum 2](evidence/r11-codex/pendulum-2.png)

![warehouse_pushback 2](evidence/r11-codex/warehouse_pushback-2.png)

## Isaac capability mapping

| Reference capability | Target |
| --- | --- |
| Isolate, build, idle stream, explicitly launch workload, browser autoconnect | PRESENT · `checkout_identity.sh isolate`, stream build/run, `gz-up stream`, Chromium on 5173 and WS 9002 |
| Play a USD and customize the driver | PARTIAL · SDF/YAML and GzDriver |
| Kit flags, startup plugin, output API | PARTIAL · ROS IO and Python output. Kit extension and CLI protocol are N/A because launcher is native to the engine. |
| Network public IP, WebRTC signal/media/viewer/API ports, scene/UI toggle | PARTIAL · WebSocket port, viewer port, auth and publish rate in host.yaml. N/A for SDP, ICE, media/API ports and Kit UI streaming. |
| Engine selection via host.yaml | PARTIAL · DART/Bullet plugin selection, PhysX and Newton N/A |
| Per-host overrides and multi-instance | PARTIAL · isolated project and repository-local config. LAN, second live instance, and conflicts not exercised. |
| Headless/GUI, caches, permission modes | PARTIAL · stages and permission knobs present, separate GUI and cache behaviors not exercised. |
| ROS/IO, custom-loaded models and meshes | PARTIAL · documented and examples loaded; sensor topics, sample timing, and local imported asset fidelity unverified. |
| Smoke, toolkit, release promotion | PARTIAL · stream smoke and test stage are available. Independent tag-release gate execution was not part of this runtime run. |
| NVIDIA startup warning list and EULA | N/A · Kit bootstrap and NVIDIA-specific image terms. |

## Docker layering

| Isaac reference | Target |
| --- | --- |
| `ARG BASE_IMAGE="nvcr.io/nvidia/isaac-sim:6.2.0.1"`<br>`ARG TEST_TOOLS_IMAGE="test-tools:local"`<br>`FROM ${BASE_IMAGE} AS base`<br>`FROM ${BASE_IMAGE} AS sys`<br>`FROM sys AS devel-base`<br>`FROM devel-base AS devel`<br>`FROM ${TEST_TOOLS_IMAGE} AS test-tools-stage`<br>`FROM devel AS devel-test`<br>`FROM devel AS gui`<br>`FROM devel AS headless`<br>`FROM devel AS stream` | `ARG BASE_IMAGE="osrf/ros:jazzy-desktop-full"`<br>`FROM ${BASE_IMAGE} AS sys`<br>`FROM sys AS devel-base`<br>`FROM devel-base AS devel`<br>`FROM devel AS gui`<br>`FROM devel AS headless`<br>`FROM devel AS stream`<br>`FROM ${TEST_TOOLS_IMAGE} AS test-tools-stage`<br>`FROM devel AS devel-test` |

Both use a vendored org base under `.base` for the tooling/Compose wrappers. Isaac also exposes a distinct NVIDIA `base` stage. The target starts with upstream OSRF ROS Jazzy and adds the simulator through its own stages.

## Ranked repository fixes

1. Exercise target state changes within the rendered canvas for both YAML examples, including a documented warehouse command and sensor sample checks.
2. Cover host override, two isolated instances, and stop in the published-image integration job.
3. Link one issue and attach relevant runtime evidence on each PR.

## Recipes and hooks

| Reference recipe or hook | Target |
| --- | --- |
| `just default` | PARTIAL |
| `just base completions` | PARTIAL |
| `just base default` | PARTIAL |
| `just base help` | PARTIAL |
| `just base init` | PARTIAL |
| `just base update` | PARTIAL |
| `just base upgrade` | PARTIAL |
| `just docker build` | PRESENT |
| `just docker default` | PARTIAL |
| `just docker exec` | PRESENT |
| `just docker help` | PARTIAL |
| `just docker prune` | PARTIAL |
| `just docker run` | PRESENT |
| `just docker setup` | PARTIAL |
| `just docker setup-tui` | PARTIAL |
| `just docker start` | PARTIAL |
| `just docker stop` | PARTIAL · project stop and sidecar teardown demonstrated with automatic reclaim disabled on the shared host |
| `just run scene` | PRESENT |
| `just template default` | PARTIAL |
| `just template help` | PARTIAL |
| `just template new` | PARTIAL |
| [`script/hooks/post/build.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/post/build.sh) | PARTIAL · `script/hooks/post/build.sh` |
| [`script/hooks/post/exec.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/post/exec.sh) | PARTIAL · `script/hooks/post/exec.sh` |
| [`script/hooks/post/prune.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/post/prune.sh) | PARTIAL · `script/hooks/post/prune.sh` |
| [`script/hooks/post/run.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/post/run.sh) | PARTIAL · `script/hooks/post/run.sh` |
| [`script/hooks/post/setup.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/post/setup.sh) | PARTIAL · `script/hooks/post/setup.sh` |
| [`script/hooks/post/setup_tui.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/post/setup_tui.sh) | PARTIAL · `script/hooks/post/setup_tui.sh` |
| [`script/hooks/post/stop.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/post/stop.sh) | PARTIAL · `script/hooks/post/stop.sh` |
| [`script/hooks/pre/build.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/pre/build.sh) | PARTIAL · `script/hooks/pre/build.sh` |
| [`script/hooks/pre/exec.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/pre/exec.sh) | PARTIAL · `script/hooks/pre/exec.sh` |
| [`script/hooks/pre/prune.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/pre/prune.sh) | PARTIAL · `script/hooks/pre/prune.sh` |
| [`script/hooks/pre/run.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/pre/run.sh) | PARTIAL · `script/hooks/pre/run.sh` |
| [`script/hooks/pre/setup.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/pre/setup.sh) | PARTIAL · `script/hooks/pre/setup.sh` |
| [`script/hooks/pre/setup_tui.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/pre/setup_tui.sh) | PARTIAL · `script/hooks/pre/setup_tui.sh` |
| [`script/hooks/pre/stop.sh`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/script/hooks/pre/stop.sh) | PARTIAL · `script/hooks/pre/stop.sh` |

## Configuration keys

| Reference setup.toml key | Target |
| --- | --- |
| `image.rules[].rule` | PARTIAL · `image.rules[].rule` |
| `build.target_arch` | PARTIAL · `build.target_arch` |
| `build.network` | PARTIAL · `build.network` |
| `build.args[].key` | PARTIAL · `build.args[].key` |
| `build.args[].value` | PARTIAL · `build.args[].value` |
| `deploy.gpu_mode` | PARTIAL · `deploy.gpu_mode` |
| `deploy.gpu_count` | PARTIAL · `deploy.gpu_count` |
| `deploy.gpu_capabilities` | PARTIAL · `deploy.gpu_capabilities` |
| `deploy.gpu_runtime` | PARTIAL · `deploy.gpu_runtime` |
| `gui.mode` | PARTIAL · `gui.mode` |
| `network.mode` | PARTIAL · `network.mode` |
| `network.ipc` | PARTIAL · `network.ipc` |
| `network.pid` | PARTIAL · `network.pid` |
| `network.network_name` | PARTIAL · `network.network_name` |
| `network.ports` | PARTIAL · shared setup feature where applicable; key absent from target default file |
| `security.privileged` | PARTIAL · `security.privileged` |
| `security.cap_drop` | PARTIAL · shared setup feature where applicable; key absent from target default file |
| `resources.shm_size` | PARTIAL · `resources.shm_size` |
| `environment.env_1` | PARTIAL · `environment.env_1` |
| `environment.env_2` | PARTIAL · shared setup feature where applicable; key absent from target default file |
| `environment.env_8` | PARTIAL · `environment.env_8` |
| `devices.cgroup_rules` | PARTIAL · shared setup feature where applicable; key absent from target default file |
| `volumes[].source` | PARTIAL · `volumes[].source` |
| `volumes[].target` | PARTIAL · `volumes[].target` |
| `stage:gui.gui.mode` | PARTIAL · `stage:gui.gui.mode` |
| `stage:headless.gui.mode` | PARTIAL · shared setup feature where applicable; key absent from target default file |
| `stage:stream.gui.mode` | PARTIAL · shared setup feature where applicable; key absent from target default file |
| `stage:test-tools-stage.deploy.gpu_mode` | PARTIAL · shared setup feature where applicable; key absent from target default file |
| `stage:test-tools-stage.gui.mode` | PARTIAL · shared setup feature where applicable; key absent from target default file |
| `stage:devel-test.deploy.gpu_mode` | PARTIAL · shared setup feature where applicable; key absent from target default file |
| `stage:devel-test.gui.mode` | PARTIAL · shared setup feature where applicable; key absent from target default file |

<details><summary>Reference documentation section index</summary>

| Reference section | Target coverage |
| --- | --- |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Prerequisites | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Differences from the official NVIDIA image | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Quick Start | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Headless: bring Isaac up and run a scene | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Startup warnings you can ignore | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Stopping a driver script | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · One image and one compose project per checkout | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Running multiple instances | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Mounting local USD models | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Connecting to the WebRTC livestream | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Browser-based viewer (omniverse_web_viewer) | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Driver configuration | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Extra Kit arguments (`ISAAC_KIT_EXTRA_ARGS`) | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Install plugin sources for a build | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Startup plugin (`ISAAC_IO_PLUGIN`) | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Python output API (isaac#365) | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Cache layout | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Container user | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Container permissions | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · EULA | N/A · NVIDIA terms, Kit APIs or the NVIDIA engine matrix |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Smoke Tests | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Python testing toolkit (devel-test stage) | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`README.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/README.md) · Promoting a release candidate | PARTIAL · [`README.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/README.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · Tests by group (isaac#434) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · Local pre-push timing (#672) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · RC and patch release checks (#673) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · Same USD on PhysX and Newton (#420) | N/A · NVIDIA terms, Kit APIs or the NVIDIA engine matrix |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · Formal release promotion (#674) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · Plugin installer (#669) | N/A · NVIDIA terms, Kit APIs or the NVIDIA engine matrix |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · GUI runtime (#428) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · Sensor sample time (#607) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · Official Isaac Sim standalone tests (#437) | N/A · NVIDIA terms, Kit APIs or the NVIDIA engine matrix |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · Framework purity (#137) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · Official Isaac Sim Python buckets (#438, #440) | N/A · NVIDIA terms, Kit APIs or the NVIDIA engine matrix |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/host_yaml_spec.bats (24) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/runheadless_host_config_spec.bats (23) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/post_run_hook_spec.bats (27) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/post_stop_hook_spec.bats (2) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/headless_smoke_spec.bats (13) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/stream_smoke_isolation_spec.bats (20) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/stream_smoke_lib_spec.bats (25) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/docker_env.bats (5) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/isaac_smoke.bats (7) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/init_isaac_dirs_spec.bats (13) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/python_testing.bats (3) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/assert_pytest_baseline_isolation_spec.bats (2) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/assert_pytest_baseline_gpu_spec.bats (6) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/checkout_identity_spec.bats (18) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/gpu_job_scripts_spec.bats (29) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/gui_stage_static_spec.bats (3) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/pr_template_gui_spec.bats (4) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/workflow_pin_spec.bats (4) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/run_bats_spec.bats (8) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/assert_pytest_baseline_group_spec.bats (7) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/bats/smoke/uid_matrix_spec.bats (6) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/unit/pytest/ — hosted unit (pytest, not in the bats count above) | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/integration/ — GPU integration | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/integration/pytest/ | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/test/TEST.md) · test/integration/no_ros/ | PARTIAL · [`doc/test/TEST.md`](https://github.com/ycpss91255-lab/gazebo/blob/a06b0611dec1e8f7b6a06d000c8c32932f2b6a7d/doc/test/TEST.md) is the target topic entry point |
| [`doc/workflow-naming.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/workflow-naming.md) · Why | PARTIAL · see the capability mapping and target README. Dedicated reference section has no same-path document. |
| [`doc/workflow-naming.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/workflow-naming.md) · Categories | PARTIAL · see the capability mapping and target README. Dedicated reference section has no same-path document. |
| [`doc/workflow-naming.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/workflow-naming.md) · Rules | PARTIAL · see the capability mapping and target README. Dedicated reference section has no same-path document. |
| [`doc/workflow-naming.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/workflow-naming.md) · Exemptions | PARTIAL · see the capability mapping and target README. Dedicated reference section has no same-path document. |
| [`doc/workflow-naming.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/workflow-naming.md) · Renames done with this rule | PARTIAL · see the capability mapping and target README. Dedicated reference section has no same-path document. |
| [`doc/workflow-naming.md`](https://github.com/ycpss91255-lab/isaac/blob/fd987abfd2e0e0e8052edf4e7de42125ddcb5034/doc/workflow-naming.md) · Adding a workflow | PARTIAL · see the capability mapping and target README. Dedicated reference section has no same-path document. |

</details>

## PR process audit

Available PRs numbered 8 and above at the start of verification. The title and issue link identify the declared event. One commit is the clearest minimum. Review each multi-commit or multi-topic row before accepting scope. The comment scan covers added standalone comment lines in source diffs. Inline comments and docstrings need review. Attachment links are evidence cues. Video and chart format were checked separately where reported below.

| PR / declared event | Issue evidence | Commits | Code comments | Evidence on PR |
| --- | --- | --- | --- | --- |
| [#8](https://github.com/ycpss91255-lab/gazebo/pull/8) docs: archive independent Gazebo verification evidence | No issue link found | 1 | no code paths in changed-file list | video or attachment link / body/comment table / chart path or reference |
| [#9](https://github.com/ycpss91255-lab/gazebo/pull/9) Verify the published Gazebo viewer RC1 | No issue link found | 2 | 0 added comment candidates | video or attachment link / body/comment table |
| [#11](https://github.com/ycpss91255-lab/gazebo/pull/11) Add the primitive warehouse push-back scene | #10 | 2 | 0 added comment candidates | video or attachment link / body/comment table |
| [#13](https://github.com/ycpss91255-lab/gazebo/pull/13) Measure Gazebo pendulum viewer frame and WebSocket rates | #12 | 6 | 0 added comment candidates | video or attachment link / body/comment table |
