# R5 sim re-verification

I cloned GitHub main, built the simulator and viewer images locally, and ran the checks below. Selected [logs](evidence/codex-r5/logs/) are retained. The original probe scripts and scratch checkout were not retained.

| Repository | Main SHA |
|---|---|
| gazebo | `4f5bb783c0c41cfa233bec6954283f23aea5fc7d` |
| mujoco | `90801d5b27e3fbb60e2cb2e9fb5a6228e73019f7` |
| gazebo_web_viewer | `d778a0d83dd588dbfd338b2dae41b66bf7799adb` |
| mujoco_web_viewer (local runtime dependency) | `6d3d9bb7928dd05a7a4ceef0da198063563b2dbb` |

| Item | Verdict | Evidence |
|---|---|---|
| Gazebo tilted single-row GPU lidar | **FIXED** | An independent driver against the native SDF fixture read 32 finite points per sensor. At a tilt of 0.3 rad, x ranged from 1.894310 to 1.904688 m and z from 0.587120 to 0.667719 m. Each point met the expected tilt geometry. The planar control had z = 0. The repository's native regression test also passed in headless smoke. See [logs/lidar.log](evidence/codex-r5/logs/lidar.log) and [logs/gazebo-headless.log](evidence/codex-r5/logs/gazebo-headless.log). |
| Gazebo `GZ_WS_MAX_CONNECTIONS` semantics and regression test | **FIXED** | My two-client Harmonic probe with limit 1 saw A exchange messages, idle B connect, and A's next send close A with `1008 max_connections`. B then exchanged messages. At −1 three simultaneous clients could exchange messages. All four READMEs describe the idle-socket count, message-time check, close code and reason, and idle-newcomer example. The repository's stream regression test also passed. See [logs/gazebo-limit-independent.log](evidence/codex-r5/logs/gazebo-limit-independent.log), [logs/gazebo-stream.log](evidence/codex-r5/logs/gazebo-stream.log), and [logs/docs.log](evidence/codex-r5/logs/docs.log). |
| Gazebo repository-level Apache-2.0 LICENSE | **FIXED** | Tracked root `LICENSE` matches the Apache-2.0 text. See [logs/docs.log](evidence/codex-r5/logs/docs.log). |
| Gazebo camera subscriber docstring | **FIXED** | Parsed the module docstring and verified that it names the Gazebo driver and ROS 2 Jazzy. The headless smoke subscriber received a 640×480 frame. See [logs/docs.log](evidence/codex-r5/logs/docs.log) and [logs/gazebo-headless.log](evidence/codex-r5/logs/gazebo-headless.log). |
| MuJoCo `just docker run --target=stream -d` | **FIXED** | The exact command started the Compose stream service and the local `MJ_VIEWER_IMAGE` sidecar. The viewer served its HTML over HTTP. After `just docker exec -t stream mj-up stream`, `/healthz` returned `ok`, the manifest reported `mjviz.v1` and MuJoCo 3.12.0, and `/ws` delivered 463 frames, 462 different from the first. The wrapper Bats cases also passed for equals syntax, split syntax, and workload argument preservation. See `logs/mujoco-wrapper.log` (not retained), `logs/mujoco-manifest.json` (not retained), and `logs/mujoco-bats.log` (not retained). |
| MuJoCo viewer pull failure | **FIXED** | I stubbed Docker's pull with exit 73. With `MJ_VIEWER_IMAGE=codex-r5/test-viewer:missing`, stderr named that image, the pinned `ghcr.io/ycpss91255-lab/mujoco_web_viewer:0.1.0`, and the `MJ_VIEWER_IMAGE` variable. The hook preserved exit 73 and never attempted a sidecar run. The no-override case and the repository's Bats coverage passed too. See `logs/pull-message.log` (not retained), `logs/pull-calls.log` (not retained), and `logs/mujoco-bats.log` (not retained). |
| MuJoCo repository-level Apache-2.0 LICENSE | **FIXED** | Tracked root `LICENSE` matches the Apache-2.0 text after the copyright line. See [logs/docs.log](evidence/codex-r5/logs/docs.log). |
| MuJoCo translated environment tables | **FIXED** | Japanese, Simplified Chinese, and Traditional Chinese contain all 14 English environment variables with equivalent defaults. This includes `MODEL_PATH`, `MJ_STREAM`, and `MJ_OUTPUT_MODE`. See [logs/docs.log](evidence/codex-r5/logs/docs.log). |
| Gazebo Web Viewer repository-level Apache-2.0 LICENSE | **FIXED** | Tracked root `LICENSE` matches the Apache-2.0 text. See [logs/docs.log](evidence/codex-r5/logs/docs.log). |
| Viewer 0.1.0 release | **STILL OPEN** | Maintainer-pending per the handoff. Recorded only. Live checks used locally built runtimes selected via `GZ_VIEWER_IMAGE` and `MJ_VIEWER_IMAGE`. |

## Main flows

- Gazebo's detached stream wrapper started the simulator service and local viewer sidecar. The viewer served its HTML, and after running `gz-up stream` the WebSocket delivered 400 frames, 399 different from the first. The separate stream smoke test observed 0.0462 m of pendulum motion and retrieved all 70 mesh bytes. The headless smoke passed with an advancing clock, clean SIGINT, native lidar, 1.455 m of ROS-driven robot motion, and a 640×480 camera frame.
- MuJoCo's detached stream wrapper passed the HTTP and WebSocket checks above. All seven targeted Bats tests passed. Viewer checks exercised HTTP serving and simulator WebSocket delivery using a protocol client. Browser rendering was outside the exercised path.
- Both wrapper projects stopped cleanly. The Gazebo smoke scripts ran with only their Docker owner labels changed for attribution. I removed my image tags and verified that no verifier containers, project networks or project volumes remained. See [logs/cleanup.log](evidence/codex-r5/logs/cleanup.log).

## New problems

None observed in the R5 sim checks or the exercised main flows.
