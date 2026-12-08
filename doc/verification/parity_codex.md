# Independent sim and viewer parity verdict

Audited fresh GitHub `main` clones on 2026-12-08. Commit IDs pin the code cited in each table.

| Role | Repository | Commit |
|---|---|---|
| Reference | isaac | `0e6545d7b94eed18959a4595c2aa3db997a1e74e` |
| Reference | omniverse_web_viewer | `364b39af9ab3d3aef08a42364c202cf1cfeb9547` |
| Target | gazebo | `941f33fc7cb224ce890bb4e9d6b459427f9e5075` |
| Target | mujoco | `065da2adb3115e13b5d34b58a278fd5aefe1219e` |
| Target | gazebo_web_viewer | `5b994317b005659349df84c5db9fbe5d7c243d53` |
| Target | mujoco_web_viewer | `c862e83210639580648d11003602292537b6f876` |

PASS means present and exercised by a source test, a live run, a build assertion, or a direct inspection of emitted configuration as appropriate. PARTIAL includes narrower behavior and acceptance checks still missing. FAIL has an observed missing requirement. N/A-OK records an engine-specific or explicitly excluded capability. No N/A-BAD determination was needed.

## Run evidence

### Simulators

- Gazebo built `stream`, `headless` and `devel-test`. The test image ran 129 pytest cases and 60 Bats cases. MuJoCo built the same targets and ran 39 pytest cases and 52 Bats cases. Read-only checkout mounts caused two pytest cache warnings in the direct runs. [gazebo-unit-built](evidence/codex-scratch/logs/gazebo-unit-built.log), [gazebo-bats-built](evidence/codex-scratch/logs/gazebo-bats-built.log), mujoco-unit-built (not retained), mujoco-bats-built (not retained).
- The locally built viewer overrides drove `just docker run -t stream -d` → idle `sleep infinity` under init → `just docker exec -t stream -T gz-up stream` or `mj-up stream` → stream progress → `just docker stop`. Both viewer roots returned HTTP 200. Gazebo simulation time advanced and MuJoCo changed qpos over 0.260 s. Project containers and viewers were gone after stop. The Gazebo quick-stream default was the empty world. Its pendulum motion is separately demonstrated in Chromium. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log), mujoco-live (not retained).
- `just run scene example/camera_bot.yaml` started in the idle headless container for both engines. Gazebo listed `camera_bot`, `marker_0`, and `marker_1`, and its clock advanced. MuJoCo logged steps at 0.002 and 0.100 s. Separate headless smoke scripts verified exit zero after SIGINT. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log), [gazebo-headless-smoke](evidence/codex-scratch/logs/gazebo-headless-smoke.log), mujoco-live (not retained), mujoco-headless-smoke (not retained).
- Each real-sim Chromium gate observed canvas motion. Gazebo reported five changed canvas samples and 0.9711 m of pendulum motion. MuJoCo reported advancing qpos and changing canvas frames. Gazebo with `GZ_RUN=0` failed both its headless and visual gates. The MuJoCo frozen-timestep pytest passed. A full frozen-model browser mutation remains unverified for MuJoCo. [gazebo-visual](evidence/codex-scratch/logs/gazebo-visual.log), mujoco-visual (not retained), [gazebo-frozen](evidence/codex-scratch/logs/gazebo-frozen.log), [gazebo-frozen-visual](evidence/codex-scratch/logs/gazebo-frozen-visual.log).
- Both ROS Jazzy example suites reported 22 tests, zero errors and failures, and two skipped. Live `/joint_states` and ROS RGB subscribers worked. Camera bots moved 1.363 m (Gazebo) and 0.051 m (MuJoCo), and both subscribers logged 640×480 RGB frames. Gazebo also delivered nonconstant uint8 RGB without ROS. MuJoCo exercised the equivalent in `test_camera_output_without_ros`. [gazebo-ros](evidence/codex-scratch/logs/gazebo-ros.log), [gazebo-headless-smoke](evidence/codex-scratch/logs/gazebo-headless-smoke.log), mujoco-ros (not retained), mujoco-unit-built (not retained).
- Two separate same-basename checkout pairs each kept the second stream service and viewer running when the first stopped. MuJoCo also refused a missing model mount and gave the expected `mkdir -p` path. Its staged stream served `scene.xml` and `assets/robot/meshes/bob.obj`; the client matched the hello and manifest hashes and saw motion. [gazebo-two-checkouts](evidence/codex-scratch/logs/gazebo-two-checkouts.log), mujoco-two-checkouts (not retained), mujoco-staged-stream (not retained).

- Both stock stream smoke probes passed with the freshly built stream images. Gazebo found the world service, spawned the mesh fixture, measured 0.0296 m of pendulum movement, and fetched 70 mesh bytes. MuJoCo authenticated, checked the manifest and advancing qpos, and observed advancing ROS `/clock` and a moving `/joint_states` swing joint. [gazebo-stock-smoke](evidence/codex-scratch/logs/gazebo-stock-smoke.log), mujoco-stock-smoke (not retained).

### Viewers

- Both built `runtime`, `runtime-test`, `devel-test`, `e2e-test` and `example`. MuJoCo also built `example-test`. Runtime boot verified the served index, unchanged environment, zero restarts, Node parentage and graceful SIGTERM on both. The missing-env mutation passed in both Bats suites. [gazebo_web_viewer-runtime-boot](evidence/codex-scratch/logs/gazebo_web_viewer-runtime-boot.log), mujoco_web_viewer-runtime-boot (not retained).
- Gazebo passed six core unit tests and 17 Bats cases. Coverage was 100% for the entrypoint and 30.3% for CI shell scripts. MuJoCo passed 17 Node unit tests and 11 Bats cases, with 83.7% shell coverage. [gazebo_web_viewer-unit](evidence/codex-scratch/logs/gazebo_web_viewer-unit.log), [gazebo_web_viewer-coverage](evidence/codex-scratch/logs/gazebo_web_viewer-coverage.log), mujoco_web_viewer-unit (not retained), mujoco_web_viewer-coverage (not retained).
- Mock Chromium exercised boot injection, production query guards, status, stalls and embedding. Both real producers rendered in Chromium. Silent-producer timeouts displayed in both apps. The Gazebo wrong-key test against real Harmonic showed `Authentication rejected` and exactly one socket over 21 s. [gazebo_web_viewer-e2e-test](evidence/codex-scratch/logs/gazebo_web_viewer-e2e-test.log), mujoco_web_viewer-e2e-test (not retained), mujoco_web_viewer-example-test (not retained), [gazebo_web_viewer-real-e2e](evidence/codex-scratch/logs/gazebo_web_viewer-real-e2e.log), mujoco_web_viewer-real-e2e (not retained), [gazebo_web_viewer-auth-real](evidence/codex-scratch/logs/gazebo_web_viewer-auth-real.log).
- Both `gh release view v0.1.0` calls returned `release not found`. Both pinned GHCR anonymous pulls returned `denied`. This is a release availability failure and the expected reason for using the built-image overrides. [gazebo_web_viewer-release](evidence/codex-scratch/logs/gazebo_web_viewer-release.log), mujoco_web_viewer-release (not retained).

### Test environment

Docker uses a shared daemon. Builds used a scratch-local Docker client configuration because the standard buildx activity directory is read-only. The sim builds supplied `test-tools:v0.43.0-rc9` explicitly, used the official Ubuntu apt mirror, and tagged the resulting images under the generated isolated checkout names for the wrapper checks. Dynamic ports, distinct Gazebo partitions and separated ROS domains were used. The run/exec wrappers used `-T` for the noninteractive exec transcript. Acceptance used AMD64, software WebGL and headless engines. Native desktop GUI, ARM64, scheduled CI runs and real tag publishing were unverified. Exact GitHub-hosted CI orchestration and release mutation were inspected through the source and workflow contract tests.

## gazebo

| Item | Verdict | Evidence | Notes |
|---|---|---|---|
| 1.1 Dockerfile stage tree | PASS | Dockerfile stage declarations. `Dockerfile:233` | Stream/headless builds exercise inheritance. GUI type checked by stage tests. |
| 1.2 `devel` CMD | PASS | Dockerfile CMD bash. `Dockerfile:589` | Inspected image profile and Dockerfile. |
| 1.3 `gui` CMD | PASS | Dockerfile AS gui; setup.toml stage:gui. `Dockerfile:594` | Stage/GUI mount tests passed. X11 session not exercised. |
| 1.4 `headless` CMD | PASS | Dockerfile AS headless; script/ci/headless_smoke.sh. `Dockerfile:600` | Idle container and explicit scene execution. |
| 1.5 `stream` CMD | PASS | Dockerfile AS stream; script/ci/wait_idle.sh. `Dockerfile:607` | Live stream idle check. Gazebo equivalent uses docker top. |
| 1.6 `devel-test` CMD and content | PASS | Dockerfile AS devel-test. `Dockerfile:615` | Lint, pytest tools, Bats and idle CMD. |
| 1.7 run vs exec split ("run = infra, exec = workload") | PASS | script/docker/justfile.docker; script/ci/stream_smoke.sh. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log). [gazebo-stock-smoke](evidence/codex-scratch/logs/gazebo-stock-smoke.log) | See wrapper transcript. |
| 1.8 Healthcheck | PASS | Dockerfile HEALTHCHECK NONE. `Dockerfile:588` | Checked runtime profile and engine-readiness scripts. |
| 1.9 Wrapper hooks (base #440), 7×pre/post | PASS | script/hooks/{pre,post}; hook Bats. `script/hooks/pre/run.sh:5` | Identity, mount guard, run/stop sidecar. Other hook slots may be no-ops. |
| 1.10 `just run scene <file> [--driver x.py]` | PASS | script/local/run/justfile.run; framework run_scene.py. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log). `script/local/run/justfile.run:5` | See scene transcript and driver selection test. |
| 2.1 `config/host.yaml` (gitignored, per host) | PASS | config/host.yaml.example; .gitignore. `config/host.yaml.example:2` | Hook Bats cover absent and populated config. |
| 2.2 `host_yaml.sh` resolver library | PASS | script/host_yaml.sh; host YAML Bats. `script/host_yaml.sh:57` | Absent file, quoted address, invalid port. |
| 2.3 Host settings handed to the exec'd workload | PASS | script/hooks/post/run.sh; launcher config. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log). `script/hooks/post/run.sh:63` | Staged host config feeds exec and sidecar. |
| 2.4 No-driver quick-stream wrapper | PASS | script/{gz-up.sh,mj-up}. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log). [gazebo-stock-smoke](evidence/codex-scratch/logs/gazebo-stock-smoke.log) | Quick stream via explicit exec. |
| 2.5 Bundled web viewer **[premise≠actual]** | PASS | script/hooks/post/run.sh; hook Bats. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log). `script/hooks/post/run.sh:79` | Image override and pin. Release availability is tracked under viewer P1.4. |
| 2.6 `just docker run -t stream -d` starts sim and viewer; `just docker stop` stops both | PASS | script/hooks/post/{run,stop}.sh. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log). `script/hooks/post/run.sh:84` | Separate container at run, workload at exec, teardown at stop. |
| 2.7 Stream UI picture (`livestream.ui: scene&#124;ui`) | N/A-OK | Browser renders and owns the UI | Isaac-specific Kit UI toggle. |
| 2.8 Physics engine selection | PARTIAL | Gazebo host_yaml.sh and dart selection Bats. `script/gz-up.sh:124`. [gazebo-physics-gz-physics-audit-nonexistent-plugin](evidence/codex-scratch/logs/gazebo-physics-gz-physics-audit-nonexistent-plugin.log) | DART booted and advanced. A nonexistent alternative produced a Gazebo plugin-load error but left the launcher running and the clock advancing. |
| 2.9 Stream auth and limits | PARTIAL | Gazebo launch template; MuJoCo test_stream.py | Gazebo config validated, admin/client limit behavior not exercised. MuJoCo stream and slow-peer tests passed. |
| 3.1 Importable framework package on `PYTHONPATH` | PASS | setup.toml environment; framework package __init__.py. `framework/gz_devkit/__init__.py:1` | Engine-free import tests passed. |
| 3.2 Driver base class lifecycle | PASS | framework driver.py; lifecycle pytest. `framework/gz_devkit/driver.py:146` | Driver discovery, signal and exception tests passed. |
| 3.3 Default driver | PASS | Gazebo DefaultWorldDriver, MuJoCo default_driver.py. `framework/gz_devkit/driver.py:191` | Headless smoke checks progress and shutdown. |
| 3.4 `run_scene` entry point | PASS | framework run_scene.py; test_driver.py / test_devkit.py. `framework/gz_devkit/run_scene.py:11` | Custom driver's model wins and subclass selection tested. |
| 3.5 Scene YAML declarative assembly | PARTIAL | framework scene.py; Gazebo test_scene_expands_and_resolves; MuJoCo test_spawn_specs/test_staged_assets. `framework/gz_devkit/scene.py:101`. [gazebo-edge](evidence/codex-scratch/logs/gazebo-edge.log) | Two objects and independent asset staging work. A reference-supported `spawn_overrides.visible` setting is ignored by Gazebo. |
| 3.6 Per-sensor YAML camera config **[premise≠actual]** | PASS | framework scene.py rejects sensors; Gazebo sensors.py / MuJoCo output.py. `framework/gz_devkit/scene.py:43` | Tests plus discovered example RGB. YAML-authored sensor settings are invalid per decision 4. |
| 3.7 Output mode and Python output hub **[premise≠actual]** | PARTIAL | Gazebo output_hub.py and transport.py; MuJoCo output.py; Python output tests. `framework/gz_devkit/output.py:18` | Python-only mode, plugin validation and nonconstant RGB exercised. Full native depth, IMU and lidar frame equivalence remains unverified. |
| 3.8 ROS output as a plugin | PASS | Gazebo ros_bridge.py; MuJoCo io.py and mjviz/ros.py. `framework/gz_devkit/ros_bridge.py:17` | Plugin resolution tests and live ROS runs where logged. |
| 3.9 Extra engine args env var | PASS | Gazebo gz-up.sh and driver.py | Gazebo carries native CLI flags. MuJoCo uses MJCF options. |
| 3.10 Livestream mode env | N/A-OK | Native launcher mode or MJ_STREAM | Isaac numeric Kit transport mode has no required equivalent. |
| 3.11 USD model introspection and joint drive | N/A-OK | Asset conversion decision 7 and matrix 3.11 | Engine-specific introspection and drive authoring are out of scope. |
| 3.12 Model conversion (SW→URDF→USD, L1 pipeline, URDF/USD ingestion fidelity ADR-0020) | N/A-OK | DECISIONS.md item 7 | Unified asset layer. |
| 4.1 Mounting local models | PASS | setup.*_sample.toml and launcher/model path resolution tests | Read-only sample and relative native model resolution. |
| 4.2 Pre-run bind-source check (refuses missing sources so docker does not create them root-owned) | PASS | script/hooks/pre/run.sh; mount Bats | Missing selected source rejected with a repair command. |
| 4.3 Cache layout and `init_*_dirs.sh` | PASS | script/init_*_dirs.sh setup.toml and mount Bats | Gazebo caches and ROS logs. MuJoCo ROS logs. |
| 4.4 Container user | PASS | Dockerfile user setup | Runtime UID/GID checked in the live transcripts. |
| 4.5 Container permissions doc | PASS | README Container permissions and setup.toml security. `setup.toml:152` | Defaults and documented overrides checked in source and heading tests. |
| 4.6 One instance per checkout | PASS | script/checkout_identity.sh; identity Bats. `script/checkout_identity.sh:11`. [gazebo-two-checkouts](evidence/codex-scratch/logs/gazebo-two-checkouts.log) | Same-basename cloned checkouts got distinct images and projects. Stopping one preserved the other sim service and viewer. |
| 4.7 EULA, privacy, NVIDIA GPU caps, NVENC | N/A-OK | setup.toml deploy and browser rendering | Isaac vendor EULA, privacy and NVENC do not apply. |
| 4.8 NVIDIA single-client WebRTC limit | N/A-OK | Native WS transports | Isaac WebRTC single-client limitation does not apply. |
| 5.1 `example/ros2` app templates | PASS | example/ros2/src and script/ci/ros_example.sh. `script/ci/ros_example.sh:14`. [gazebo-ros](evidence/codex-scratch/logs/gazebo-ros.log) | Jazzy colcon passed. Live camera bot motion exceeded 5 cm and subscriber logged a 640×480 frame. |
| 5.2 Standalone smoke drivers | PASS | script/ci/{headless_smoke,stream_smoke}.sh. [gazebo-stock-smoke](evidence/codex-scratch/logs/gazebo-stock-smoke.log) | Per-engine smoke probes provide standalone coverage. |
| 6.1 Bats smoke (build-time in devel-test) | PASS | Dockerfile Bats RUN; Bats build log. [gazebo-bats-built](evidence/codex-scratch/logs/gazebo-bats-built.log) | Build-time engine and lifecycle checks. |
| 6.2 pytest toolkit in devel-test | PASS | Dockerfile pytest tool installations; script/ci/unit.sh. `Dockerfile:633`. [gazebo-just-test](evidence/codex-scratch/logs/gazebo-just-test.log) | Test-image acceptance recorded below. |
| 6.3 Unit tests of the framework (host, no GPU) | PASS | script/ci/unit.sh and pytest floor. `script/ci/unit.sh:4`. [gazebo-just-test](evidence/codex-scratch/logs/gazebo-just-test.log) | 129 Gazebo and 39 MuJoCo source tests passed. |
| 6.4 Integration tests (engine boots) | PASS | script/ci/headless_smoke.sh and driver integration tests. [gazebo-headless-smoke](evidence/codex-scratch/logs/gazebo-headless-smoke.log) | Native driver, sensor, ROS and browser integration exercised. See individual sensor payload caveats in 3.7. |
| 6.5 Visual end-to-end | PASS | script/ci/stream_visual_e2e.sh and CI rollup tests. `.github/workflows/main.yaml:81`. [gazebo-visual](evidence/codex-scratch/logs/gazebo-visual.log) | Rollup requires it and the real viewer canvas changed during the live sim check. |
| 6.6 CI jobs | PASS | .github/workflows/main.yaml; workflow unit tests. `.github/workflows/main.yaml:105` | Build, unit, headless, stream, browser, ROS, rollup and release gates checked. Isaac-specific official tests do not apply. |
| 6.7 Headless smoke | PASS | script/ci/headless_smoke.sh. `script/ci/headless_smoke.sh:47`. [gazebo-headless-smoke](evidence/codex-scratch/logs/gazebo-headless-smoke.log) | Clock/time advances and SIGINT exits zero. See run details. |
| 6.8 Base version monitor | PARTIAL | .github/workflows/base-version-monitor.yaml. `.github/workflows/base-version-monitor.yaml:12` | Workflow is present. Scheduled execution not triggered in this audit. |
| 7.1 i18n READMEs (en, zh-TW, zh-CN, ja) | PASS | test_readme_headings.py / test_docs.py | Localized heading tests passed. |
| 7.2 TEST.md, CHANGELOG, arch overview, ADRs | PASS | doc/test/TEST.md; doc/changelog; doc/adr/0001–0003. `doc/adr/0001-run-exec.md:1` | Test guide, changelog, engine architecture prose and ADRs are present. The documentation uses Markdown. |
| P0-1 Idle runtime stages and the run/exec split | PASS | Rows 1.3–1.8; live transcript. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log). [gazebo-stock-smoke](evidence/codex-scratch/logs/gazebo-stock-smoke.log) | Idle-before-exec and sim progress. |
| P0-2 Viewer lifecycle in hooks | PASS | Rows 1.9, 2.5–2.6; live transcript and Bats. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log) | Local override tests the binding image delivery design. |
| P0-3 `config/host.yaml` and `script/host_yaml.sh` | PASS | Rows 2.1–2.4; host YAML and config Bats/pytest | Quoted address, defaults, invalid values and env precedence. |
| P1-1 Driver framework: `gz_devkit` / `mj_devkit` | PASS | Rows 1.10, 3.1–3.4; driver tests. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log) | Example CLI, engine-free import, subclass, precedence, signals and traceback. |
| P1-2 Scene YAML assembly | PARTIAL | Rows 3.5–3.6; scene tests. [gazebo-edge](evidence/codex-scratch/logs/gazebo-edge.log) | Two objects and independent asset staging work. A reference-supported `spawn_overrides.visible` setting is ignored by Gazebo. |
| P1-3 Python output hub and ROS through an IO plugin | PARTIAL | Rows 3.6–3.8; output tests and native camera probes | Python-only mode, plugin validation and nonconstant RGB exercised. Full native depth, IMU and lidar frame equivalence remains unverified. |
| P1-4 Example world/model and `example/ros2` | PASS | Row 5.1; ROS examples and live motion/logs. [gazebo-ros](evidence/codex-scratch/logs/gazebo-ros.log) | Jazzy colcon passed. Live camera bot motion exceeded 5 cm and subscriber logged a 640×480 frame. |
| P1-5 pytest toolkit in devel-test plus a unit CI job | PASS | Rows 6.1–6.3; build and unit logs. [gazebo-just-test](evidence/codex-scratch/logs/gazebo-just-test.log) | Test image and count floor. |
| P2-1 One instance per checkout | PASS | Row 4.6; identity specs. [gazebo-two-checkouts](evidence/codex-scratch/logs/gazebo-two-checkouts.log) | Same-basename cloned checkouts got distinct images and projects. Stopping one preserved the other sim service and viewer. |
| P2-2 Models mount sample, bind-source check, cache dirs | PASS | Rows 4.1–4.3; mount specifications | Missing bind, ownership, and mounted path tests. |
| P2-3 Headless smoke job and visual e2e gate | PARTIAL | Rows 6.5–6.7; workflow tests. [gazebo-visual](evidence/codex-scratch/logs/gazebo-visual.log) | Both live gates passed. Both gates failed with GZ_RUN=0. |
| P3 Docs | PASS | Rows 4.5, 7.1–7.2; docs tests | Permissions, ADRs and localized headings. |

## mujoco

| Item | Verdict | Evidence | Notes |
|---|---|---|---|
| 1.1 Dockerfile stage tree | PASS | Dockerfile stage declarations. `Dockerfile:212` | Stream/headless builds exercise inheritance. GUI type checked by stage tests. |
| 1.2 `devel` CMD | PASS | Dockerfile CMD bash. `Dockerfile:555` | Inspected image profile and Dockerfile. |
| 1.3 `gui` CMD | PASS | Dockerfile AS gui; setup.toml stage:gui. `Dockerfile:560` | Stage/GUI mount tests passed. X11 session not exercised. |
| 1.4 `headless` CMD | PASS | Dockerfile AS headless; script/ci/headless_smoke.sh. `Dockerfile:564` | Idle container and explicit scene execution. |
| 1.5 `stream` CMD | PASS | Dockerfile AS stream; script/ci/wait_idle.sh. `Dockerfile:568` | Live stream idle check. Gazebo equivalent uses docker top. |
| 1.6 `devel-test` CMD and content | PASS | Dockerfile AS devel-test. `Dockerfile:575` | Lint, pytest tools, Bats and idle CMD. |
| 1.7 run vs exec split ("run = infra, exec = workload") | PASS | script/docker/justfile.docker; script/ci/stream_smoke.sh. mujoco-live (not retained). mujoco-stock-smoke (not retained) | See wrapper transcript. |
| 1.8 Healthcheck | PASS | Dockerfile HEALTHCHECK NONE. `Dockerfile:561` | Checked runtime profile and engine-readiness scripts. |
| 1.9 Wrapper hooks (base #440), 7×pre/post | PARTIAL | script/hooks/{pre,post}; hook Bats. mujoco-live (not retained). `script/hooks/pre/run.sh:5`. mujoco-viewer-remove-edge (not retained) | Identity, mount guard, run/stop sidecar. Other hook slots may be no-ops. Normal stop passed. Viewer removal suppresses Docker errors and lacks a project-label ownership check. |
| 1.10 `just run scene <file> [--driver x.py]` | PASS | script/local/run/justfile.run; framework run_scene.py. mujoco-live (not retained). `script/local/run/justfile.run:5` | See scene transcript and driver selection test. |
| 2.1 `config/host.yaml` (gitignored, per host) | PASS | config/host.yaml.example; .gitignore | Hook Bats cover absent and populated config. |
| 2.2 `host_yaml.sh` resolver library | PASS | script/host_yaml.sh; host YAML Bats. `script/host_yaml.sh:56` | Absent file, quoted address, invalid port. |
| 2.3 Host settings handed to the exec'd workload | PASS | script/hooks/post/run.sh; launcher config. mujoco-live (not retained). `script/hooks/post/run.sh:39` | Staged host config feeds exec and sidecar. |
| 2.4 No-driver quick-stream wrapper | PASS | script/{gz-up.sh,mj-up}. mujoco-live (not retained). mujoco-stock-smoke (not retained) | Quick stream via explicit exec. |
| 2.5 Bundled web viewer **[premise≠actual]** | PASS | script/hooks/post/run.sh; hook Bats. mujoco-live (not retained). `script/hooks/post/run.sh:28` | Image override and pin. Release availability is tracked under viewer P1.4. |
| 2.6 `just docker run -t stream -d` starts sim and viewer; `just docker stop` stops both | PARTIAL | script/hooks/post/{run,stop}.sh. mujoco-live (not retained). `script/hooks/post/run.sh:78`. mujoco-viewer-remove-edge (not retained) | Separate container at run, workload at exec, teardown at stop. Normal stop passed. Viewer removal suppresses Docker errors and lacks a project-label ownership check. |
| 2.7 Stream UI picture (`livestream.ui: scene&#124;ui`) | N/A-OK | Browser renders and owns the UI | Isaac-specific Kit UI toggle. |
| 2.8 Physics engine selection | N/A-OK | Gazebo host_yaml.sh and dart selection Bats | MuJoCo engine options are native MJCF settings. |
| 2.9 Stream auth and limits | PASS | Gazebo launch template; MuJoCo test_stream.py | Gazebo config validated, admin/client limit behavior not exercised. MuJoCo stream and slow-peer tests passed. |
| 3.1 Importable framework package on `PYTHONPATH` | PASS | setup.toml environment; framework package __init__.py. `framework/mj_devkit/__init__.py:1` | Engine-free import tests passed. |
| 3.2 Driver base class lifecycle | PASS | framework driver.py; lifecycle pytest. `framework/mj_devkit/driver.py:53` | Driver discovery, signal and exception tests passed. |
| 3.3 Default driver | PASS | Gazebo DefaultWorldDriver, MuJoCo default_driver.py. `framework/mj_devkit/default_driver.py:4` | Headless smoke checks progress and shutdown. |
| 3.4 `run_scene` entry point | PASS | framework run_scene.py; test_driver.py / test_devkit.py. `framework/mj_devkit/run_scene.py:12` | Custom driver's model wins and subclass selection tested. |
| 3.5 Scene YAML declarative assembly | PARTIAL | framework scene.py; Gazebo test_scene_expands_and_resolves; MuJoCo test_spawn_specs/test_staged_assets. `framework/mj_devkit/scene.py:72`. mujoco-edge (not retained) | Two objects and independent asset staging work. A reference-supported `spawn_overrides.visible` setting is rejected by MuJoCo. The mjviz.v1 staged manifest and hello hashes match. |
| 3.6 Per-sensor YAML camera config **[premise≠actual]** | PASS | framework scene.py rejects sensors; Gazebo sensors.py / MuJoCo output.py. `framework/mj_devkit/scene.py:20` | Tests plus discovered example RGB. YAML-authored sensor settings are invalid per decision 4. |
| 3.7 Output mode and Python output hub **[premise≠actual]** | PARTIAL | Gazebo output_hub.py and transport.py; MuJoCo output.py; Python output tests. `framework/mj_devkit/output.py:53` | Python-only mode, plugin validation and nonconstant RGB exercised. Full native depth, IMU and lidar frame equivalence remains unverified. |
| 3.8 ROS output as a plugin | PASS | Gazebo ros_bridge.py; MuJoCo io.py and mjviz/ros.py. `framework/mj_devkit/io.py:9` | Plugin resolution tests and live ROS runs where logged. |
| 3.9 Extra engine args env var | N/A-OK | Gazebo gz-up.sh and driver.py | Gazebo carries native CLI flags. MuJoCo uses MJCF options. |
| 3.10 Livestream mode env | N/A-OK | Native launcher mode or MJ_STREAM | Isaac numeric Kit transport mode has no required equivalent. |
| 3.11 USD model introspection and joint drive | N/A-OK | Asset conversion decision 7 and matrix 3.11 | Engine-specific introspection and drive authoring are out of scope. |
| 3.12 Model conversion (SW→URDF→USD, L1 pipeline, URDF/USD ingestion fidelity ADR-0020) | N/A-OK | DECISIONS.md item 7 | Unified asset layer. |
| 4.1 Mounting local models | PASS | setup.*_sample.toml and launcher/model path resolution tests | Read-only sample and relative native model resolution. |
| 4.2 Pre-run bind-source check (refuses missing sources so docker does not create them root-owned) | PASS | script/hooks/pre/run.sh; mount Bats | Missing selected source rejected with a repair command. |
| 4.3 Cache layout and `init_*_dirs.sh` | PASS | script/init_*_dirs.sh setup.toml and mount Bats | Gazebo caches and ROS logs. MuJoCo ROS logs. |
| 4.4 Container user | PASS | Dockerfile user setup | Runtime UID/GID checked in the live transcripts. |
| 4.5 Container permissions doc | PASS | README Container permissions and setup.toml security. `setup.toml:45` | Defaults and documented overrides checked in source and heading tests. |
| 4.6 One instance per checkout | PASS | script/checkout_identity.sh; identity Bats. `script/checkout_identity.sh:20`. mujoco-two-checkouts (not retained) | Same-basename cloned checkouts got distinct images and projects. Stopping one preserved the other sim service and viewer. |
| 4.7 EULA, privacy, NVIDIA GPU caps, NVENC | N/A-OK | setup.toml deploy and browser rendering | Isaac vendor EULA, privacy and NVENC do not apply. |
| 4.8 NVIDIA single-client WebRTC limit | N/A-OK | Native WS transports | Isaac WebRTC single-client limitation does not apply. |
| 5.1 `example/ros2` app templates | PASS | example/ros2/src and script/ci/ros_example.sh. `script/ci/ros_example.sh:26`. mujoco-ros (not retained) | Jazzy colcon passed. Live camera bot motion exceeded 5 cm and subscriber logged a 640×480 frame. |
| 5.2 Standalone smoke drivers | PASS | script/ci/{headless_smoke,stream_smoke}.sh. mujoco-stock-smoke (not retained) | Per-engine smoke probes provide standalone coverage. |
| 6.1 Bats smoke (build-time in devel-test) | PASS | Dockerfile Bats RUN; Bats build log. mujoco-bats-built (not retained) | Build-time engine and lifecycle checks. |
| 6.2 pytest toolkit in devel-test | PASS | Dockerfile pytest tool installations; script/ci/unit.sh. `Dockerfile:592`. mujoco-just-test (not retained) | Test-image acceptance recorded below. |
| 6.3 Unit tests of the framework (host, no GPU) | PASS | script/ci/unit.sh and pytest floor. `script/ci/unit.sh:7`. mujoco-just-test (not retained) | 129 Gazebo and 39 MuJoCo source tests passed. |
| 6.4 Integration tests (engine boots) | PASS | script/ci/headless_smoke.sh and driver integration tests. mujoco-ros (not retained) | Native driver, sensor, ROS and browser integration exercised. See individual sensor payload caveats in 3.7. |
| 6.5 Visual end-to-end | PASS | script/ci/stream_visual_e2e.sh and CI rollup tests. `.github/workflows/main.yaml:77`. mujoco-visual (not retained) | Rollup requires it and the real viewer canvas changed during the live sim check. |
| 6.6 CI jobs | PASS | .github/workflows/main.yaml; workflow unit tests. `.github/workflows/main.yaml:95` | Build, unit, headless, stream, browser, ROS, rollup and release gates checked. Isaac-specific official tests do not apply. |
| 6.7 Headless smoke | PASS | script/ci/headless_smoke.sh. `script/ci/headless_smoke.sh:27`. mujoco-headless-smoke (not retained) | Clock/time advances and SIGINT exits zero. See run details. |
| 6.8 Base version monitor | PARTIAL | .github/workflows/base-version-monitor.yaml. `.github/workflows/base-version-monitor.yaml:12` | Workflow is present. Scheduled execution not triggered in this audit. |
| 7.1 i18n READMEs (en, zh-TW, zh-CN, ja) | PASS | test_readme_headings.py / test_docs.py | Localized heading tests passed. |
| 7.2 TEST.md, CHANGELOG, arch overview, ADRs | PASS | doc/test/TEST.md; doc/changelog; doc/adr/0001–0003. `doc/adr/0001-run-exec.md:1` | Test guide, changelog, engine architecture prose and ADRs are present. The documentation uses Markdown. |
| P0-1 Idle runtime stages and the run/exec split | PASS | Rows 1.3–1.8; live transcript. mujoco-live (not retained). mujoco-stock-smoke (not retained) | Idle-before-exec and sim progress. |
| P0-2 Viewer lifecycle in hooks | PARTIAL | Rows 1.9, 2.5–2.6; live transcript and Bats. mujoco-live (not retained). mujoco-viewer-remove-edge (not retained) | Local override tests the binding image delivery design. Normal stop passed. Viewer removal suppresses Docker errors and lacks a project-label ownership check. |
| P0-3 `config/host.yaml` and `script/host_yaml.sh` | PASS | Rows 2.1–2.4; host YAML and config Bats/pytest | Quoted address, defaults, invalid values and env precedence. |
| P1-1 Driver framework: `gz_devkit` / `mj_devkit` | PASS | Rows 1.10, 3.1–3.4; driver tests. mujoco-live (not retained) | Example CLI, engine-free import, subclass, precedence, signals and traceback. |
| P1-2 Scene YAML assembly | PARTIAL | Rows 3.5–3.6; scene tests. mujoco-edge (not retained) | Two objects and independent asset staging work. A reference-supported `spawn_overrides.visible` setting is rejected by MuJoCo. The mjviz.v1 staged manifest and hello hashes match. |
| P1-3 Python output hub and ROS through an IO plugin | PARTIAL | Rows 3.6–3.8; output tests and native camera probes | Python-only mode, plugin validation and nonconstant RGB exercised. Full native depth, IMU and lidar frame equivalence remains unverified. |
| P1-4 Example world/model and `example/ros2` | PASS | Row 5.1; ROS examples and live motion/logs. mujoco-ros (not retained) | Jazzy colcon passed. Live camera bot motion exceeded 5 cm and subscriber logged a 640×480 frame. |
| P1-5 pytest toolkit in devel-test plus a unit CI job | PASS | Rows 6.1–6.3; build and unit logs. mujoco-just-test (not retained) | Test image and count floor. |
| P2-1 One instance per checkout | PASS | Row 4.6; identity specs. mujoco-two-checkouts (not retained) | Same-basename cloned checkouts got distinct images and projects. Stopping one preserved the other sim service and viewer. |
| P2-2 Models mount sample, bind-source check, cache dirs | PASS | Rows 4.1–4.3; mount specifications | Missing bind, ownership, and mounted path tests. |
| P2-3 Headless smoke job and visual e2e gate | PARTIAL | Rows 6.5–6.7; workflow tests. mujoco-visual (not retained) | Both live gates passed. Frozen timestep rejected by pytest. A frozen-model browser mutation was unverified. |
| P3 Docs | PASS | Rows 4.5, 7.1–7.2; docs tests | Permissions, ADRs and localized headings. |

## gazebo_web_viewer

| Item | Verdict | Evidence | Notes |
|---|---|---|---|
| 01 Lean `runtime` image separate from `devel` | PASS | Dockerfile AS runtime/devel; runtime-test. `Dockerfile:41` | Both runtime builds and tool absence checks. |
| 02 Multi-app build stage (`stream-only-build`) | PASS | Dockerfile AS scene-build and example-build. `Dockerfile:29` | Equivalent app build topology uses native scene clients. |
| 03 Static serve on port 5173 | PASS | Dockerfile and setup.toml environment. `setup.toml:206` | Gazebo 5173 and MuJoCo 5174 per decision 2. |
| 04 `SERVE_PORT=tcp://host:port` loopback bind; `unix:`/`pipe:` refused by name | PASS | script/entrypoint.sh and entrypoint Bats. `script/entrypoint.sh:35` | Loopback bind and named rejection of unix/pipe. |
| 05 Boot-time config injection (`*.js.tmpl` re-rendered on every boot, idempotent) | PASS | script/entrypoint.sh and runtime/entrypoint tests. `script/entrypoint.sh:51` | Re-renders from pristine templates. |
| 06 Invalid config makes the container exit 1 (no broken bundle) | PASS | script/entrypoint.sh and entrypoint tests. `script/entrypoint.sh:4` | Malformed configuration rejected. |
| 07 Built bundle ignores `?server=` query (only `npm run dev` honors it) | PASS | test/e2e/scene.mjs. [gazebo_web_viewer-e2e-test](evidence/codex-scratch/logs/gazebo_web_viewer-e2e-test.log). `test/e2e/scene.mjs:52` | Injected target wins over URL query. |
| 08 `serve` is a direct child of init (exec chain) | PASS | script/ci/serve_parentage.sh. [gazebo_web_viewer-runtime-boot](evidence/codex-scratch/logs/gazebo_web_viewer-runtime-boot.log). `script/ci/serve_parentage.sh:7` | Runtime boot checks PID 1 child. |
| 09 Architectures | PARTIAL | .github/workflows/main.yaml publish-image. `.github/workflows/main.yaml:168` | AMD64 exercised. ARM64 local build was not run. |
| 10 Auto-connect, full-screen, no click | PASS | app scene code and browser tests. [gazebo_web_viewer-e2e-test](evidence/codex-scratch/logs/gazebo_web_viewer-e2e-test.log) | Automatic connection and rendered scene. |
| 11 Transient status readout: "connecting to host:port" that hides once content renders | PASS | app scene code and browser tests. [gazebo_web_viewer-e2e-test](evidence/codex-scratch/logs/gazebo_web_viewer-e2e-test.log) | Status attaches and hides on ready. |
| 12 Connect timeout with a clear message | PASS | `apps/scene-only/src/main.ts:28`. [gazebo_web_viewer-timeout](evidence/codex-scratch/logs/gazebo_web_viewer-timeout.log) | A silent WebSocket producer triggered the visible timeout after 20.6 seconds. |
| 13 Auto-retry / reconnect | PASS | liveness/client tests. [gazebo_web_viewer-e2e-test](evidence/codex-scratch/logs/gazebo_web_viewer-e2e-test.log) | Reconnect after transport or frame stall. |
| 14 Stall detection (link up but no updates) → recoverable message → terminal message | PASS | Gazebo run-mock.sh; MuJoCo test/client.test.mjs and scene.mjs. [gazebo_web_viewer-e2e-test](evidence/codex-scratch/logs/gazebo_web_viewer-e2e-test.log) | Stall, recovery and forced reconnect. |
| 15 Terminal auth error | PASS | Gazebo packages/gz-core/test/liveness.test.js and mock browser; MuJoCo test/client.test.mjs. [gazebo_web_viewer-auth-real](evidence/codex-scratch/logs/gazebo_web_viewer-auth-real.log) | Real Harmonic refused the wrong key, the browser displayed a terminal message, and there was no retry for 21 s. |
| 16 Model reload | N/A-OK | gzweb scene protocol | No separate model-reload message is required. |
| 17 Troubleshooting hint: F12 console | PASS | README Troubleshooting and docs test. `README.md:99` | F12 guidance checked in source. |
| 18 `SIGNALING_SERVER` (sim host the browser dials, default 127.0.0.1) | PASS | setup.toml, entrypoint and target tests. `setup.toml:204` | Default browser host. |
| 19 `SIGNALING_PORT` (default 49100) | PASS | setup.toml, entrypoint and target tests. `setup.toml:205` | Engine-native WS port. |
| 20 `MEDIA_PORT` (optional, else SDP-negotiated) | N/A-OK | Native protocols | No separate WebRTC media endpoint. |
| 21 `SERVE_PORT` (5173) | PASS | setup.toml, entrypoint and runtime smoke. `setup.toml:206` | Binding decision 2 governs defaults. |
| 22 `EXAMPLE_PORT` (8080, `example` stage) | PASS | Dockerfile example and example browser tests. [gazebo_web_viewer-e2e-test](evidence/codex-scratch/logs/gazebo_web_viewer-e2e-test.log). `Dockerfile:67` | Embedded app serves on example port. |
| 23 `VIEWER_UI_MODE` (legacy; accepted and ignored, isaac still passes it) | N/A-OK | Native viewer entrypoints | Isaac legacy caller flag. |
| 24 Auth key | PASS | entrypoint and liveness/client tests. `script/entrypoint.sh:18` | Environment auth key. |
| 25 Host-config path override | PASS | entrypoint and entrypoint tests. `script/entrypoint.sh:16` | VIEWER_HOST_CONFIG supported. |
| 26 Consumer image override (`OWV_IMAGE` in isaac hook) | PASS | Companion sim post-run hook and Bats. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log) | Binding names GZ_VIEWER_IMAGE and MJ_VIEWER_IMAGE. |
| 27 Env defaults in `setup.toml [environment]` as `env_N = "K=V"` | PASS | setup.toml, generated Compose and runtime boot. `setup.toml:203` | Both required env defaults emitted. |
| 28 `config/host.yaml` `network.public_ip` overrides host. Column-0 key or unreadable file is refused | PASS | script/read-host-config.mjs and entrypoint tests. `script/read-host-config.mjs:6` | Nested public IP overrides default, flat key rejected. Access error path inspected. |
| 29 Ports via env/.env, not host.yaml | PASS | entrypoint and runtime boot | App ports from env. Sim hook may derive env from host YAML. |
| 30 Release workflow (tag → GitHub Release + GHCR image from the same run, no `:latest`, `v` stripped) | PASS | main.yaml and workflow unit tests. `.github/workflows/main.yaml:131` | Tag/version wiring checked without publishing. |
| 31 Release blocked unless a real picture was verified | PASS | main.yaml chromium-e2e and browser script. [gazebo_web_viewer-real-e2e](evidence/codex-scratch/logs/gazebo_web_viewer-real-e2e.log). `.github/workflows/main.yaml:42` | Gate requires real producer. See runtime test result. |
| 32 Republish guards (tag on main, tag = commit, Release exists) | PASS | verify-tag-on-main and check_republish.sh / verify_release.sh. `.github/workflows/main.yaml:83` | Workflow tests and stub release checks exercise guards. |
| 33 A released GHCR image exists | FAIL | gh release view v0.1.0 and docker pull. [gazebo_web_viewer-release](evidence/codex-scratch/logs/gazebo_web_viewer-release.log) | Release not found. GHCR denied anonymous pull. Maintainer publication gap. |
| 34 `runtime-boot` deploy smoke (`setup.toml`→`setup.sh`→`run.sh -t runtime -d`; RestartCount 0; env arrives unchanged; SIGTERM stops) | PASS | script/ci/runtime_boot_smoke.sh and mutation Bats. [gazebo_web_viewer-runtime-boot](evidence/codex-scratch/logs/gazebo_web_viewer-runtime-boot.log). `script/ci/runtime_boot_smoke.sh:78` | Setup, boot, env identity and SIGTERM. |
| 35 Multi-instance (one viewer per sim, distinct ports, iframes) | PASS | README Multi-instance and runtime smoke. [gazebo-two-checkouts](evidence/codex-scratch/logs/gazebo-two-checkouts.log) | Independent projects and viewer ports demonstrated in the companion sim flow. |
| 36 Default port co-hosting | PASS | setup.toml and runtime image config | Distinct defaults. |
| 37 Single client per sim | N/A-OK | Native sim transport | NVIDIA client limit not applicable. |
| 38 Signaling/media ports 49100/UDP | N/A-OK | Native sim transport | WS defaults 9002 and 9010. No NVIDIA signaling/media ports. |
| 39 Firefox incompatibility | N/A-OK | Native browser rendering | NVIDIA WebRTC-specific Firefox restriction. |
| 40 Embedded-site demo (viewer embedded in another site), `example` stage | PASS | Dockerfile example and examples/embedded-site-demo. [gazebo_web_viewer-e2e-test](evidence/codex-scratch/logs/gazebo_web_viewer-e2e-test.log). `Dockerfile:67` | Embedded scene fixture and docs. |
| 41 Reusable core package separate from the app | PASS | packages/gz-core or packages/mj-core and npm test | Reusable target/protocol/liveness package. |
| 42 `runtime-test` stage | PASS | Dockerfile runtime-test and runtime utilities scripts. [gazebo_web_viewer-runtime-test](evidence/codex-scratch/logs/gazebo_web_viewer-runtime-test.log). `Dockerfile:106` | Built with tool-absence and serve smoke checks. |
| 43 `e2e-test` stage (browser in image) | PASS | Dockerfile AS e2e-test and browser logs. [gazebo_web_viewer-e2e-test](evidence/codex-scratch/logs/gazebo_web_viewer-e2e-test.log). `Dockerfile:110` | Mock producer and injected target. |
| 44 `devel-test` stage with bats | PASS | Dockerfile AS devel-test and Bats/coverage log. [gazebo_web_viewer-coverage](evidence/codex-scratch/logs/gazebo_web_viewer-coverage.log). `Dockerfile:87` | Runs unit and Bats suites. |
| 45 `kcov-builder` + shell coverage gate (+ Python coverage gate) | PASS | Dockerfile kcov-builder and script/ci shell coverage. [gazebo_web_viewer-coverage](evidence/codex-scratch/logs/gazebo_web_viewer-coverage.log). `Dockerfile:78` | v43 plus threshold, see build and self-tests. |
| 46 Example-stage test | PASS | Gazebo parity.bats / MuJoCo example_demo.bats and browser tests. [gazebo_web_viewer-e2e-test](evidence/codex-scratch/logs/gazebo_web_viewer-e2e-test.log) | Stage and embedding exercised where logged. |
| 47 README-claims test | PASS | README operator tests | Required headings and env documentation. |
| 48 CI rollup / release-gate test | PASS | test/ci/workflow.test.mjs or test/ci.test.mjs. [gazebo_web_viewer-coverage](evidence/codex-scratch/logs/gazebo_web_viewer-coverage.log). `.github/workflows/main.yaml:101` | Workflow wiring unit checks. |
| 49 PR result video | PARTIAL | script/ci/record_demo.sh and CI unit tests. `script/ci/record_demo.sh:1` | Recording path exists. New video outside verification scope. |
| 50 README: How it works | PASS | README and docs tests | Explains in-browser rendering and producer. |
| 51 README: Quick Start | PASS | README and runtime boot wrapper acceptance | Wrapper and direct image commands documented. |
| 52 README: Released image (pull + `docker run` example, tag table) | PASS | README Released image and docs test | Tag table and run example exist. Release readiness tracked separately. |
| 53 README: Environment variables table | PASS | README Configuration and docs tests | Environment table. |
| 54 README: Multi-instance | PASS | README and docs tests | Instance isolation setup documented. |
| 55 README: Compatibility | PASS | README Compatibility and docs checks | Engine/browser table. |
| 56 README: Known limitations | PASS | README and docs tests | Known limitations heading. |
| 57 README: Troubleshooting | PASS | README and docs tests | Troubleshooting heading. |
| 58 README: Smoke Tests | PASS | README and docs tests | Smoke Tests heading. |
| 59 README: Examples | PASS | README and example structure tests | Examples heading. |
| 60 i18n READMEs (zh-TW, zh-CN, ja) with the same sections | PASS | README translations and docs tests | Four language sections checked. |
| 61 TEST.md / CHANGELOG / ADR | PARTIAL | doc/test/TEST.md and doc/changelog/CHANGELOG.md | No tracked viewer architecture ADR. |
| 62 Sim repo launches the viewer sidecar (pinned GHCR image, `OWV_IMAGE` override, `--network=host`, per-project container name `…-owv${suffix}`) | PASS | Companion sim post-run and hook specs. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log) | Pin, host networking, override, generated identity. |
| 63 post-stop removes the viewer (`docker rm -f`) | PASS | Companion sim post-stop and hook specs. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log) | Live teardown results below. |
| 64 Sim-side `config/host.yaml` drives viewer host and ports (`network.public_ip`, `livestream.ports.signal/serve`) and is mounted ro into the viewer | PASS | Companion sim host_yaml.sh and hook specs. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log) | Host config plus read-only bind. |
| 65 Hook tested with stub docker | PASS | Gazebo parity_r1.bats / MuJoCo post_run_hook_spec.bats | Stub Docker sees argv and configuration. |
| 66 Git submodule | N/A-OK | DECISIONS.md item 1 | Pinned image delivery. |
| P0.1 Sim repo launches the viewer (post-run/post-stop hooks) | PASS | P0.1 companion sim hooks; live and Bats. [gazebo-live](evidence/codex-scratch/logs/gazebo-live.log) | Binding image variables and host config keys. |
| P0.2 mj `setup.toml [environment]` | PASS | P0.2 setup.toml, setup apply, Compose env | MuJoCo explicit defaults. Gazebo already had them. |
| P0.3 `runtime-boot` deploy smoke (both) | PASS | P0.3 runtime_boot_smoke.sh. [gazebo_web_viewer-runtime-boot](evidence/codex-scratch/logs/gazebo_web_viewer-runtime-boot.log). `script/ci/runtime_boot_smoke.sh:78` | Live deploy smoke and missing-env mutation. |
| P1.4 Cut a first release and pin it | FAIL | P1.4 docker pull and gh release view. [gazebo_web_viewer-release](evidence/codex-scratch/logs/gazebo_web_viewer-release.log) | Release unavailable, local override used. |
| P1.5 Stall detection UX | PASS | P1.5 liveness and browser suites. [gazebo_web_viewer-e2e-test](evidence/codex-scratch/logs/gazebo_web_viewer-e2e-test.log) | Stall, reconnect, recovery and hidden scene-ready. |
| P1.6 README sections (both, and all 3 translations) | PASS | P1.6 README operator tests | README contract and translations. |
| P1.7 `e2e-test` Dockerfile stage | PASS | P1.7 Dockerfile e2e-test; workflow tests. [gazebo_web_viewer-e2e-test](evidence/codex-scratch/logs/gazebo_web_viewer-e2e-test.log). `Dockerfile:110` | Mock browser build and real producer gate. Browser mutation not run. |
| P1.8 gz terminal auth error | PASS | P1.8 Gazebo unit and mock browser. [gazebo_web_viewer-auth-real](evidence/codex-scratch/logs/gazebo_web_viewer-auth-real.log) | Real Harmonic refused the wrong key, the browser displayed a terminal message, and there was no retry for 21 s. |
| P2.9 Embedded-site demo + `example` stage | PASS | P2.9 example target and embedded browser checks. [gazebo_web_viewer-e2e-test](evidence/codex-scratch/logs/gazebo_web_viewer-e2e-test.log). `Dockerfile:67` | Stage, nested canvas and localized docs. |
| P2.10 bats suite + kcov coverage | PASS | P2.10 devel-test and shell coverage scripts. [gazebo_web_viewer-coverage](evidence/codex-scratch/logs/gazebo_web_viewer-coverage.log). `Dockerfile:78` | Suite and threshold. See build output. |
| P2.11 runtime-test hardening | PASS | P2.11 runtime-test, runtime utility and parentage checks. [gazebo_web_viewer-runtime-test](evidence/codex-scratch/logs/gazebo_web_viewer-runtime-test.log). `Dockerfile:106` | Built runtime-test. PID parentage also checked by runtime boot. |
| P2.12 Release hardening | PASS | P2.12 tag guards and workflow tests. `.github/workflows/main.yaml:83` | Manual republish guards exercised with stubs. |
| P2.13 SERVE_PORT form messages | PASS | P2.13 entrypoint and named-scheme Bats. `script/entrypoint.sh:35` | unix and pipe name checks. |

## mujoco_web_viewer

| Item | Verdict | Evidence | Notes |
|---|---|---|---|
| 01 Lean `runtime` image separate from `devel` | PASS | Dockerfile AS runtime/devel; runtime-test. `Dockerfile:47` | Both runtime builds and tool absence checks. |
| 02 Multi-app build stage (`stream-only-build`) | PASS | Dockerfile AS scene-build and example-build. `Dockerfile:28` | Equivalent app build topology uses native scene clients. |
| 03 Static serve on port 5173 | PASS | Dockerfile and setup.toml environment. `setup.toml:71` | Gazebo 5173 and MuJoCo 5174 per decision 2. |
| 04 `SERVE_PORT=tcp://host:port` loopback bind; `unix:`/`pipe:` refused by name | PASS | script/entrypoint.sh and entrypoint Bats. `script/entrypoint.sh:38` | Loopback bind and named rejection of unix/pipe. |
| 05 Boot-time config injection (`*.js.tmpl` re-rendered on every boot, idempotent) | PASS | script/entrypoint.sh and runtime/entrypoint tests. `script/entrypoint.sh:54` | Re-renders from pristine templates. |
| 06 Invalid config makes the container exit 1 (no broken bundle) | PASS | script/entrypoint.sh and entrypoint tests. `script/entrypoint.sh:4` | Malformed configuration rejected. |
| 07 Built bundle ignores `?server=` query (only `npm run dev` honors it) | PASS | test/e2e/scene.mjs. mujoco_web_viewer-e2e-test (not retained). `test/e2e/scene.mjs:81` | Injected target wins over URL query. |
| 08 `serve` is a direct child of init (exec chain) | PASS | script/ci/serve_parentage.sh. mujoco_web_viewer-runtime-boot (not retained). `script/ci/serve_parentage.sh:7` | Runtime boot checks PID 1 child. |
| 09 Architectures | PARTIAL | .github/workflows/main.yaml publish-image. `.github/workflows/main.yaml:166` | AMD64 exercised. ARM64 local build was not run. |
| 10 Auto-connect, full-screen, no click | PASS | app scene code and browser tests. mujoco_web_viewer-e2e-test (not retained) | Automatic connection and rendered scene. |
| 11 Transient status readout: "connecting to host:port" that hides once content renders | PARTIAL | `apps/scene-only/main.js:7`, `packages/mj-core/index.mjs:89` and browser test | Connecting label omits the dial target host and port. Ready status hides as required. |
| 12 Connect timeout with a clear message | PASS | `packages/mj-core/index.mjs:119`. mujoco_web_viewer-timeout (not retained) | A silent WebSocket producer triggered the visible timeout after 8.5 seconds. |
| 13 Auto-retry / reconnect | PASS | liveness/client tests. mujoco_web_viewer-e2e-test (not retained) | Reconnect after transport or frame stall. |
| 14 Stall detection (link up but no updates) → recoverable message → terminal message | PASS | Gazebo run-mock.sh; MuJoCo test/client.test.mjs and scene.mjs. mujoco_web_viewer-e2e-test (not retained) | Stall, recovery and forced reconnect. |
| 15 Terminal auth error | PASS | `test/client.test.mjs` rejects credentials. mujoco_web_viewer-unit (not retained) | Rejected key terminates the client with Authentication rejected. |
| 16 Model reload | PASS | `test/client.test.mjs` replaces models | Model-change event triggers model replacement. |
| 17 Troubleshooting hint: F12 console | PASS | README Troubleshooting and docs test. `README.md:69` | F12 guidance checked in source. |
| 18 `SIGNALING_SERVER` (sim host the browser dials, default 127.0.0.1) | PASS | setup.toml, entrypoint and target tests. `setup.toml:69` | Default browser host. |
| 19 `SIGNALING_PORT` (default 49100) | PASS | setup.toml, entrypoint and target tests. `setup.toml:70` | Engine-native WS port. |
| 20 `MEDIA_PORT` (optional, else SDP-negotiated) | N/A-OK | Native protocols | No separate WebRTC media endpoint. |
| 21 `SERVE_PORT` (5173) | PASS | setup.toml, entrypoint and runtime smoke. `setup.toml:71` | Binding decision 2 governs defaults. |
| 22 `EXAMPLE_PORT` (8080, `example` stage) | PASS | Dockerfile example and example browser tests. mujoco_web_viewer-example-test (not retained). `Dockerfile:117` | Embedded app serves on example port. |
| 23 `VIEWER_UI_MODE` (legacy; accepted and ignored, isaac still passes it) | N/A-OK | Native viewer entrypoints | Isaac legacy caller flag. |
| 24 Auth key | PASS | entrypoint and liveness/client tests. `script/entrypoint.sh:18` | Environment auth key. |
| 25 Host-config path override | PASS | entrypoint and entrypoint tests. `script/entrypoint.sh:16` | VIEWER_HOST_CONFIG supported. |
| 26 Consumer image override (`OWV_IMAGE` in isaac hook) | PASS | Companion sim post-run hook and Bats. mujoco-live (not retained) | Binding names GZ_VIEWER_IMAGE and MJ_VIEWER_IMAGE. |
| 27 Env defaults in `setup.toml [environment]` as `env_N = "K=V"` | PASS | setup.toml, generated Compose and runtime boot. `setup.toml:68` | Both required env defaults emitted. |
| 28 `config/host.yaml` `network.public_ip` overrides host. Column-0 key or unreadable file is refused | PASS | script/read-host-config.mjs and entrypoint tests. `script/read-host-config.mjs:6` | Nested public IP overrides default, flat key rejected. Access error path inspected. |
| 29 Ports via env/.env, not host.yaml | PASS | entrypoint and runtime boot | App ports from env. Sim hook may derive env from host YAML. |
| 30 Release workflow (tag → GitHub Release + GHCR image from the same run, no `:latest`, `v` stripped) | PASS | main.yaml and workflow unit tests. `.github/workflows/main.yaml:135` | Tag/version wiring checked without publishing. |
| 31 Release blocked unless a real picture was verified | PASS | main.yaml chromium-e2e and browser script. mujoco_web_viewer-real-e2e (not retained). `.github/workflows/main.yaml:43` | Gate requires real producer. See runtime test result. |
| 32 Republish guards (tag on main, tag = commit, Release exists) | PASS | verify-tag-on-main and check_republish.sh / verify_release.sh. `.github/workflows/main.yaml:90` | Workflow tests and stub release checks exercise guards. |
| 33 A released GHCR image exists | FAIL | gh release view v0.1.0 and docker pull. mujoco_web_viewer-release (not retained) | Release not found. GHCR denied anonymous pull. Maintainer publication gap. |
| 34 `runtime-boot` deploy smoke (`setup.toml`→`setup.sh`→`run.sh -t runtime -d`; RestartCount 0; env arrives unchanged; SIGTERM stops) | PASS | script/ci/runtime_boot_smoke.sh and mutation Bats. mujoco_web_viewer-runtime-boot (not retained). `script/ci/runtime_boot_smoke.sh:77` | Setup, boot, env identity and SIGTERM. |
| 35 Multi-instance (one viewer per sim, distinct ports, iframes) | PASS | README Multi-instance and runtime smoke. mujoco-two-checkouts (not retained) | Independent projects and viewer ports demonstrated in the companion sim flow. |
| 36 Default port co-hosting | PASS | setup.toml and runtime image config | Distinct defaults. |
| 37 Single client per sim | N/A-OK | Native sim transport | NVIDIA client limit not applicable. |
| 38 Signaling/media ports 49100/UDP | N/A-OK | Native sim transport | WS defaults 9002 and 9010. No NVIDIA signaling/media ports. |
| 39 Firefox incompatibility | N/A-OK | Native browser rendering | NVIDIA WebRTC-specific Firefox restriction. |
| 40 Embedded-site demo (viewer embedded in another site), `example` stage | PASS | Dockerfile example and examples/embedded-site-demo. mujoco_web_viewer-example-test (not retained). `Dockerfile:117` | Embedded scene fixture and docs. |
| 41 Reusable core package separate from the app | PASS | packages/gz-core or packages/mj-core and npm test | Reusable target/protocol/liveness package. |
| 42 `runtime-test` stage | PASS | Dockerfile runtime-test and runtime utilities scripts. mujoco_web_viewer-runtime-test (not retained). `Dockerfile:98` | Built with tool-absence and serve smoke checks. |
| 43 `e2e-test` stage (browser in image) | PASS | Dockerfile AS e2e-test and browser logs. mujoco_web_viewer-e2e-test (not retained). `Dockerfile:103` | Mock producer and injected target. |
| 44 `devel-test` stage with bats | PASS | Dockerfile AS devel-test and Bats/coverage log. mujoco_web_viewer-coverage (not retained). `Dockerfile:81` | Runs unit and Bats suites. |
| 45 `kcov-builder` + shell coverage gate (+ Python coverage gate) | PASS | Dockerfile kcov-builder and script/ci shell coverage. mujoco_web_viewer-coverage (not retained). `Dockerfile:68` | v43 plus threshold, see build and self-tests. |
| 46 Example-stage test | PASS | Gazebo parity.bats / MuJoCo example_demo.bats and browser tests. mujoco_web_viewer-example-test (not retained) | Stage and embedding exercised where logged. |
| 47 README-claims test | PASS | README operator tests | Required headings and env documentation. |
| 48 CI rollup / release-gate test | PASS | test/ci/workflow.test.mjs or test/ci.test.mjs. mujoco_web_viewer-coverage (not retained). `.github/workflows/main.yaml:106` | Workflow wiring unit checks. |
| 49 PR result video | PARTIAL | script/ci/record_demo.sh and CI unit tests. `script/ci/record_demo.sh:1` | Recording path exists. New video outside verification scope. |
| 50 README: How it works | PASS | README and docs tests | Explains in-browser rendering and producer. |
| 51 README: Quick Start | PASS | README and runtime boot wrapper acceptance | Wrapper and direct image commands documented. |
| 52 README: Released image (pull + `docker run` example, tag table) | PASS | README Released image and docs test | Tag table and run example exist. Release readiness tracked separately. |
| 53 README: Environment variables table | PASS | README Configuration and docs tests | Environment table. |
| 54 README: Multi-instance | PASS | README and docs tests | Instance isolation setup documented. |
| 55 README: Compatibility | PASS | README Compatibility and docs checks | Engine/browser table. |
| 56 README: Known limitations | PASS | README and docs tests | Known limitations heading. |
| 57 README: Troubleshooting | PASS | README and docs tests | Troubleshooting heading. |
| 58 README: Smoke Tests | PASS | README and docs tests | Smoke Tests heading. |
| 59 README: Examples | PASS | README and example structure tests | Examples heading. |
| 60 i18n READMEs (zh-TW, zh-CN, ja) with the same sections | PASS | README translations and docs tests | Four language sections checked. |
| 61 TEST.md / CHANGELOG / ADR | PARTIAL | doc/test/TEST.md and doc/changelog/CHANGELOG.md | No tracked viewer architecture ADR. |
| 62 Sim repo launches the viewer sidecar (pinned GHCR image, `OWV_IMAGE` override, `--network=host`, per-project container name `…-owv${suffix}`) | PASS | Companion sim post-run and hook specs. mujoco-live (not retained) | Pin, host networking, override, generated identity. |
| 63 post-stop removes the viewer (`docker rm -f`) | PARTIAL | Companion sim post-stop and hook specs. mujoco-live (not retained). mujoco-viewer-remove-edge (not retained) | Normal teardown passed. Docker remove failures are suppressed and ownership is inferred from the name alone. |
| 64 Sim-side `config/host.yaml` drives viewer host and ports (`network.public_ip`, `livestream.ports.signal/serve`) and is mounted ro into the viewer | PASS | Companion sim host_yaml.sh and hook specs. mujoco-live (not retained) | Host config plus read-only bind. |
| 65 Hook tested with stub docker | PASS | Gazebo parity_r1.bats / MuJoCo post_run_hook_spec.bats | Stub Docker sees argv and configuration. |
| 66 Git submodule | N/A-OK | DECISIONS.md item 1 | Pinned image delivery. |
| P0.1 Sim repo launches the viewer (post-run/post-stop hooks) | PARTIAL | P0.1 companion sim hooks; live and Bats. mujoco-live (not retained). mujoco-viewer-remove-edge (not retained) | Normal teardown passed. Docker remove failures are suppressed and ownership is inferred from the name alone. |
| P0.2 mj `setup.toml [environment]` | PASS | P0.2 setup.toml, setup apply, Compose env | MuJoCo explicit defaults. Gazebo already had them. |
| P0.3 `runtime-boot` deploy smoke (both) | PASS | P0.3 runtime_boot_smoke.sh. mujoco_web_viewer-runtime-boot (not retained). `script/ci/runtime_boot_smoke.sh:77` | Live deploy smoke and missing-env mutation. |
| P1.4 Cut a first release and pin it | FAIL | P1.4 docker pull and gh release view. mujoco_web_viewer-release (not retained) | Release unavailable, local override used. |
| P1.5 Stall detection UX | PASS | P1.5 liveness and browser suites. mujoco_web_viewer-e2e-test (not retained) | Stall, reconnect, recovery and hidden scene-ready. |
| P1.6 README sections (both, and all 3 translations) | PASS | P1.6 README operator tests | README contract and translations. |
| P1.7 `e2e-test` Dockerfile stage | PASS | P1.7 Dockerfile e2e-test; workflow tests. mujoco_web_viewer-e2e-test (not retained). `Dockerfile:103` | Mock browser build and real producer gate. Browser mutation not run. |
| P1.8 gz terminal auth error | N/A-OK | Viewer gap P1.8 | Gazebo-only change. MuJoCo terminal auth has its own matrix row. |
| P2.9 Embedded-site demo + `example` stage | PASS | P2.9 example target and embedded browser checks. mujoco_web_viewer-example-test (not retained). `Dockerfile:117` | Stage, nested canvas and localized docs. |
| P2.10 bats suite + kcov coverage | PASS | P2.10 devel-test and shell coverage scripts. mujoco_web_viewer-coverage (not retained). `Dockerfile:68` | Suite and threshold. See build output. |
| P2.11 runtime-test hardening | PASS | P2.11 runtime-test, runtime utility and parentage checks. mujoco_web_viewer-runtime-test (not retained). `Dockerfile:98` | Built runtime-test. PID parentage also checked by runtime boot. |
| P2.12 Release hardening | PASS | P2.12 tag guards and workflow tests. `.github/workflows/main.yaml:90` | Manual republish guards exercised with stubs. |
| P2.13 SERVE_PORT form messages | PASS | P2.13 entrypoint and named-scheme Bats. `script/entrypoint.sh:38` | unix and pipe name checks. |

## Disagreements with the spec

- The matrix snapshots predate the audited target commits. The code and runs above replace their historical missing and partial marks.
- Isaac and the targets use pinned viewer images. Decision 1 supersedes the submodule proposal and the viewer gap list’s `GZV_IMAGE` and `MJV_IMAGE` spellings. The binding override names are `GZ_VIEWER_IMAGE` and `MJ_VIEWER_IMAGE`.
- The sim run command brings up idle infrastructure and starts the viewer. The exec command starts the workload. This follows decision 6 and the reference wrappers, despite the older shorthand that says the run command starts the sim.
- The sim host schema uses `stream.ports.ws` and `stream.ports.serve`. Isaac uses `livestream.ports` for WebRTC. The viewer gap text also mentions `websocket.ports`. The implemented sim schema drives the sidecar via env and the browser host via mounted YAML.
- Decision 2 sets the MuJoCo viewer default to 5174 over the 5173 example in viewer P0.2. The stream ports remain 9002 and 9010. The viewer runtime convention remains `just docker build` and `just docker run -t runtime -d`, with direct Docker commands also documented.
- Gazebo’s Step 0 import returned `ModuleNotFoundError: No module named gz`. The spec allows the native CLI subprocess route, which the current driver uses. MuJoCo uses its pinned native Python API and the staged Option A design. Asset conversion stays out of scope. [gazebo-bindings](evidence/codex-scratch/logs/gazebo-bindings.log).
- Isaac and both targets use `just run scene <native-file-or-YAML> [--driver file.py]`, preceded by an idle headless run. Engine-specific modifiers are `GZ_SCENE_STAGE` and `MJ_SCENE_TARGET` for choosing a stream container. All use a Python-only output mode and a separate IO plugin. Gazebo retains `GZ_BRIDGE_CONFIG` as a fallback and MuJoCo retains the deprecated `MJ_ROS` alias.

## Ranked gaps and fixes

1. **Publish both pinned viewer releases.** Cut the verified `v0.1.0` releases, publish the matching GHCR tags, and verify a clean pull and the default wrapper flow without overrides. Both local override flows worked.
2. **Make MuJoCo viewer cleanup report real failures and verify ownership.** `script/viewer_lifecycle.sh:40` returns success after an injected Docker failure. Add the generated project label to the viewer, select by label and exact name, and distinguish a missing viewer from a failed removal. Add a Bats test that forces the latter. mujoco-viewer-remove-edge (not retained).
3. **Handle supported YAML spawn overrides explicitly.** Gazebo silently ignored the reference-supported `visible` override and MuJoCo rejected it. Define which portable overrides are supported, implement native equivalents, and reject unsupported keys with an explicit message in both engines. Add golden output and engine tests. [gazebo-edge](evidence/codex-scratch/logs/gazebo-edge.log), mujoco-edge (not retained).
4. **Exercise native depth, IMU and lidar frames.** Add fixtures for all declared kinds, with dtype, shape, orientation and no-hit assertions against the reference contract. Gazebo depth is decoded directly from transport. MuJoCo passes reader payloads directly through `output.py:43` and its rangefinder path needs a documented no-hit convention.
5. **Fail Gazebo startup when the requested physics engine cannot load.** A nonexistent engine emitted a native error while the launcher remained alive and the clock advanced. Validate the effective engine against the request and make the driver and quick launcher return an error when they differ. [gazebo-physics-gz-physics-audit-nonexistent-plugin](evidence/codex-scratch/logs/gazebo-physics-gz-physics-audit-nonexistent-plugin.log).
6. **Show the dial target in MuJoCo’s connecting status.** Pass host and port into the ready-status component and assert both in the connecting browser state. The current browser test already proves the status hides on scene-ready.
7. **Close remaining coverage and documentation gaps.** Add local ARM64 acceptance and viewer stage/architecture ADRs. Add an end-to-end frozen-model mutation for MuJoCo and the browser query guard so the gates are exercised in both directions.
