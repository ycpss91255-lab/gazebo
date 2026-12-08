# Parity verification (claude): gazebo / mujoco / gazebo_web_viewer / mujoco_web_viewer vs isaac / owv

Verifier: Claude (independent; did not build these repos). Date 2026-12-08.

| Repo | Commit verified (fresh clone of main) |
|---|---|
| gazebo | `941f33f` (Merge PR #4 feat/parity-r2) |
| mujoco | `065da2a` (Merge PR #4 feat/parity-r2) |
| gazebo_web_viewer | `5b99431` (Merge PR #3 feat/parity-r1) |
| mujoco_web_viewer | `c862e83` (Merge PR #3 feat/parity-r1) |
| isaac (ref) | `0e6545d7` |
| omniverse_web_viewer (ref) | `364b39a` |

Retained logs and screenshots are under [evidence/claude-scratch](evidence/claude-scratch/). The original scratch checkout was not retained.

Verdicts: PASS = implemented, and a test or live run that I can point to demonstrates it. PARTIAL = present but weaker than the spec's acceptance, or not demonstrated end to end. FAIL = missing or broken, with evidence. N/A-OK / N/A-BAD = N/A with or without a valid reason. Where DECISIONS.md conflicts with PARITY_*.md, DECISIONS.md was applied (GZ_VIEWER_IMAGE / MJ_VIEWER_IMAGE, mj serve port 5174, python-only output mode, pinned image instead of a submodule). No N/A-BAD found.

Static row-by-row code audits were delegated to four sub-reviewers, one per repo. I re-checked every claim that changed a verdict, and I ran all live, docker and mutation checks myself. Their full notes, with file:line detail beyond this file, are in `sections/*.md` (not retained).

## 0. What I ran (live evidence)

Builds (rootless docker, isolated checkout identities `gazebo-a221e413`, `mujoco-mujoco-7382505678b5`):
- `just docker build -t stream|test|headless` succeeded for both sims ([Gazebo stream](evidence/claude-scratch/logs/gz_stream.log), [test](evidence/claude-scratch/logs/gz_test.log), [headless](evidence/claude-scratch/logs/gz_headless.log); MuJoCo build logs not retained here). gazebo devel-test build-time bats: `1..60`, all ok. mujoco: `1..52`, all ok.
- Viewers: `docker build --target runtime` for both, then devel-test / runtime-test / e2e-test / example (+ mj example-test), **with `--no-cache-filter` on each test stage**, all rc=0 (`logs/*_web_viewer_*.log` (not retained as a group)).
  - gzv devel-test: node 6/6, bats 17/17, `entrypoint.sh: 100.0%` (min 85), `ci/: 30.3%` (min 15).
  - gzv runtime-test: "Runtime served the index and the rendered JS bundle", "Node serve is a direct child of PID 9".
  - gzv e2e-test: "Mock Gazebo browser test passed (scene|auth|example)".
  - mjv devel-test: node 17/17, bats 11/11, "Shell coverage 103/123 lines (83.7%)".
  - mjv runtime-test: "Runtime served the built viewer with injected configuration".
  - mjv e2e-test / example-test: "Chromium rendered nonblank, moving geoms from the configured stream".
- `bash script/ci/runtime_boot_smoke.sh` passed for both viewers (rc 0).
  - gzv: "Node serve is a direct child of PID 1 / Runtime served its index, preserved every environment value, and stopped on SIGTERM".
  - mjv: "Runtime deployment served the viewer with unchanged environment and stopped on SIGTERM".
- The 0.1.0 viewer images are unpublished: `docker pull ghcr.io/ycpss91255-lab/{gazebo,mujoco}_web_viewer:0.1.0` returns `denied`. Live flows used `GZ_VIEWER_IMAGE=claude-verify/gzv:local` / `MJ_VIEWER_IMAGE=claude-verify/mjv:local`, built from viewer main. This is recorded as a known gap, not a hook failure.

isaac-style stream flow, gazebo (ports in `.env.local`: GZ_WS_PORT=19302, SERVE_PORT=15373, GZ_PARTITION unique):
1. `just docker run -t stream -d`, rc 0. The hook started `local-gazebo-a221e413-viewer-gazebo-a221e413` with `--network host` and env `GZ_WS_HOST=127.0.0.1 GZ_WS_PORT=19302 SERVE_PORT=15373`.
2. `docker top`: only `docker-init … sleep infinity` and `sleep infinity`. In-container `pgrep -c -f 'gz sim|gz-launch|ruby'` printed `0`.
3. `curl :15373/` returned 200.
4. `just docker exec -t stream gz-up stream` started `gz sim -s -v 3 -r …pendulum.sdf` and `gz-launch … websocket.gzlaunch`.
5. Playwright (Chromium/swiftshader): `#status data-status=scene-ready`, hidden. Two screenshots 2 s apart show the pendulum in clearly different positions ([gz_1.png](evidence/claude-scratch/pw/gz_1.png), [gz_2.png](evidence/claude-scratch/pw/gz_2.png)).
6. `just docker stop` removed both the stream container and the viewer (`docker ps -a | grep a221e413` printed nothing).

isaac-style stream flow, mujoco (MJ_WS_PORT=19310, SERVE_PORT=15374):
1. The same flow worked. Viewer `local-mujoco-mujoco-7382505678b5-mjv-mujoco-mujoco-7382505678b5` with `MJ_WS_PORT=19310 SERVE_PORT=15374`. Idle: only `sleep infinity`, `pgrep -c -f mjviz` = 0.
2. After `just docker exec -t stream mj-up stream`: `/healthz` returned `ok`, the viewer returned 200, and `stream_probe.py` printed "mjviz.v1 qpos changed".
3. The page reached scene-ready. A screenshot pair 2 s apart, right after workload start, shows the pendulum swinging (`pw/mjb_pair.png` (not retained)). (Thirty seconds later the damped pendulum is visually at rest; sim time keeps advancing: seq 1020→1139, t 50.4→52.5 s.)
4. `just docker stop` removed both containers.

Other live checks:

| Check | Result |
|---|---|
| gz `just run scene example/camera_bot.yaml` in idle headless | `/clock` sim 53.56 s → 55.69 s. `gz model --list` showed ground_plane, camera_bot, marker_0, marker_1. In-container `pkill -INT -f gz_devkit.run_scene` → recipe exit 0, children gone. |
| gz Ctrl-C through a real pty (`pw/ctrlc.py` (not retained)) | `just run scene example/worlds/pendulum.sdf`, `^C` → exit 0, nothing left in the container. |
| gz `just run scene … --driver test/integration/camera_output_driver.py` | Printed `Python RGB 640x480 uint8, nonconstant, without ROS`, rc 0. |
| gz in-image checks | `python3 -c 'import gz.transport13'` → `ModuleNotFoundError` (no bindings; devkit uses `gz topic/service` subprocesses). `GZ_OUTPUT_MODE=ros` → `ValueError invalid GZ_OUTPUT_MODE='ros'; allowed: 'python'`. `load_io_plugin('nocolon')` → `ValueError GZ_IO_PLUGIN must be module:function`. |
| gz `script/ci/headless_smoke.sh` (GZ_HEADLESS_IMAGE=my headless) | rc 0: clock advanced, SIGINT exit 0, Python RGB, `[FRAME OK] #1 frame 640x480`, cmd_vel distance assertion passed. |
| Same with `GZ_RUN=0` (frozen-sim mutation) | rc 1 (`AssertionError` on the clock stamp). The gate does bite, but only when run by hand (see P2-3). |
| gz checkout isolation (P2-1) | Second clone at `ws2_ws/src/gazebo` (not retained) got slug `gazebo-029bf1e8`. With both headless containers up, `just docker stop` in ws2 left `gazebo-a221e413-headless-1` running. Building before `isolate` was refused ("Fix, once per checkout: ./script/checkout_identity.sh isolate"). |
| **gz `just run scene` in a `*_ws/src/gazebo` layout** (the maintainer's real layout, [local path not retained]) | **FAILS.** `.env.generated` `WS_PATH=[local path not retained]`, so `~/work` = the workspace, not the repo. `just run scene example/camera_bot.yaml` → `error: recipe scene failed on line 6 with exit code 127`. In-container `PYTHONPATH=[local path not retained]` (nonexistent); `ls ~/work` = `gz-sim ros src`. |
| gz default image (no override) | `just docker run -t stream -d` → `Error response from daemon: error from registry: denied`, rc 1, with the stream container left running (expected until 0.1.0 is cut). |
| gz viewer, real producer, idle `shapes.sdf` | 30 s watch: `scene-ready` only, no false stall. |
| gz wrong key against the real gz-launch WebsocketServer (`GZ_WS_AUTH_KEY=right-key` on the sim, viewer `wrong-key`) | `auth-rejected | Authentication rejected` at 0.5 s, still the same at 30 s, exactly 1 websocket opened. The right key (hook-forwarded) reached scene-ready. |
| gz stall UX on the real sim (SIGSTOP of `gz sim`) | `stalled | Gazebo stopped sending updates — waiting…`, then about 10 s later `ended | Gazebo stream ended. Retrying in 1 s…`, then reconnect attempts with backoff 1→2→4→8→16 s. After a stream restart in the same page, `scene-ready` again (1 page, 2 websockets). Side note: SIGSTOP/SIGCONT of gz sim made `gz-up stream` exit 139; this is an artifact of my freeze method, not counted. |
| gzv `example` stage | Default boot serves on :8080 (`curl :8080/` contains `scene-panel`). `-e EXAMPLE_PORT=18080` serves on :18080. |
| mj `just run scene example/camera_bot.yaml` in idle headless | Log `MuJoCo stepping: time=0.002000 / 0.100000`. In-container `pkill -INT` → recipe exit 0. |
| **mj Ctrl-C through a real pty** | **FAILS.** `^C` → `recipe scene was terminated … by signal 2`, exit 130, but `python -m mj_devkit.run_scene example/camera_bot.yaml` (PID 17) **still runs in the container** 5 s later. Cause: `script/local/run/justfile.run:6` passes `-T` to exec (isaac does not). The gazebo control (no `-T`) exits 0 with nothing left. |
| mj `script/ci/headless_smoke.sh` (HEADLESS_IMAGE=my headless) | rc 0, "Headless time advanced and SIGINT exited with status 0". |
| mj unit suite `./script/run.sh -t test -- bash script/ci/unit.sh` | `39 passed`. gz: `129 passed`. |
| **mj IMU discovery** | **Broken.** In the mujoco image, a model with accelerometer + gyro + framequat + rangefinder on one site: `SensorReaders(m,d).sensors(True,True)` → `[('body_1','lidar_2d'),('body_1','lidar_3d')]`, no imu. Root cause: `m.sensor_type[0]` is `numpy.int32`, and `np.int32 in {mjtSensor.mjSENS_ACCELEROMETER: …}` → `False` (`int(k) in f` → `True`). `framework/mj_devkit/output.py:109-120`. |
| Viewer gate mutations | gzv: keeping npm in runtime → `docker build --target runtime-test` rc 1 "Unexpected runtime tool: npm". mjv: deleting the `pipe:*)` guard → devel-test rc 1 "not ok 4 entrypoint rejects malformed settings and names unsupported transports". |
| CI (read-only `gh run view --json jobs`) | gazebo merge_group 47958544723: every job **ran** and succeeded (unit, headless-smoke, stream-smoke, stream-visual-e2e, ros-example, docker-build). mujoco 47958552823: same set minus a separate ros-example job (ros_example.sh runs inside stream-visual-e2e). gzv 47952875050: chromium-e2e, mock-browser (e2e-test), runtime-boot, verify-tag-on-main ran. mjv 47954679190: chromium-e2e, runtime-boot, verify-tag-on-main ran; devel-test/runtime-test steps were cache hits, which my uncached builds above re-executed. call-release / publish-image were skipped (non-tag), as expected. |

## 1. gazebo (sim)

| Item | Verdict | Evidence | Notes |
|---|---|---|---|
| 1.1 Stage tree | PASS | Dockerfile:233 sys … 594 gui, 600 headless, 607 stream, 615 devel-test; all built by me and in CI | |
| 1.2 devel CMD | PASS | Dockerfile:587-589 base ENTRYPOINT, `CMD ["bash"]` | |
| 1.3 gui CMD idle | PASS (static) | Dockerfile:594-595 `sleep infinity`; `test_parity_stages.py[gui]` (unit job) | gui not run live (needs X11) |
| 1.4 headless CMD idle | PASS | Dockerfile:600-601; live `docker top` showed only sleep; headless_smoke.sh:25-28 | |
| 1.5 stream CMD idle | PASS | Dockerfile:607-608; live `docker top` + `pgrep -c` = 0; stream_smoke.sh:41-47 | |
| 1.6 devel-test content | PASS | Dockerfile:631-634 pytest/pyyaml/cov, shellcheck+hadolint, `RUN bats /smoke_test/`, CMD sleep infinity; my build 60/60 bats | shellcheck skips `script/run_scene.sh`, `script/ci/*.sh` |
| 1.7 run/exec split | PASS | live flow above; ADR doc/adr/0001-run-exec.md | |
| 1.8 Healthcheck | PASS | `HEALTHCHECK NONE` (test_parity_stages.py:11) | |
| 1.9 Wrapper hooks | PASS | pre/run.sh identity guard + init dirs + bind check; post/run.sh, post/stop.sh; parity_r1.bats (in devel-test); live run/stop | isaac's `check_operator_volumes` warning is not ported (minor) |
| 1.10 `just run scene` | **PARTIAL** | Works live in a repo-root-as-WS checkout, including pty Ctrl-C exit 0. **Fails with exit 127 in a `*_ws/src/gazebo` layout** (live, see §0) | Recipe `script/local/run/justfile.run:5-6` uses relative `script/run_scene.sh`; setup.toml env_8 `PYTHONPATH=…/work/framework`; neither exists when WS_PATH is the `_ws` parent. CI never runs the recipe (headless_smoke calls run_scene.sh directly) |
| 2.1 config/host.yaml | PASS | config/host.yaml.example (`network.public_ip`, `physics_engine`, `stream.{ports.{ws,serve},auth_key,publication_hz}`); gitignored | keys follow PARITY_SIM P0-3 |
| 2.2 host_yaml.sh | PASS | script/host_yaml.sh resolvers, invalid → rc 1; bats "host yaml handles absent files, quoted IP and invalid port" | |
| 2.3 Host settings to workload | PASS | post/run.sh:62-77 cp `/etc/host.yaml` + `/etc/gazebo/stream.env`; gz-up.sh:43-59 env wins; bats ok 25, 29 | live host.yaml path not exercised by me (env path was) |
| 2.4 No-driver quick stream | PASS | `gz-up stream` exec'd live; stream-smoke CI | |
| 2.5 Viewer = pinned image | PASS (hook) / known gap (image) | post/run.sh:79 `${GZ_VIEWER_IMAGE:-ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0}`; no .gitmodules; ADR 0002; live with override | 0.1.0 unpublished: default run fails at `docker pull … denied` (live) |
| 2.6 run -d starts viewer, stop removes | PASS | live (§0); gate post/run.sh:4-15; bats ok 22/23/29 | Parser exits silently on unknown flags such as `--target=stream` (isaac parses it) |
| 2.7 Stream UI picture | N/A-OK | doc/PARITY.md 2.7 | |
| 2.8 Physics engine selection | PARTIAL | host.yaml `physics_engine` / `GZ_PHYSICS_ENGINE` → `--physics-engine` (gz-up.sh:121-129), bats with stub gz | No post-boot verification that the engine loaded (isaac verifies) |
| 2.9 Stream auth/limits | PASS | gz-up.sh:72-103; bats; live auth (right key OK, wrong key rejected) | |
| 3.1 Importable framework | PASS | framework/gz_devkit; `test_engine_free_import`; live import | same `~/work` layout risk as 1.10 |
| 3.2 Driver lifecycle | PASS | driver.py:146-167; `test_lifecycle_exception_and_signal`; live SIGINT exit 0 | |
| 3.3 Default driver | PASS | `DefaultWorldDriver`; live pendulum/camera_bot | |
| 3.4 run_scene entry | PASS | run_scene.py:11-48; `test_load_single_driver_and_prefer_world` | |
| 3.5 Scene YAML | PASS | scene.py; `test_scene_expands_and_resolves`; live `gz model --list` = camera_bot + marker_0/1 | `variant`/`spawn_overrides` unsupported, N/A reason not written |
| 3.6 Sensors from asset; `sensors:` rejected | PASS | sensors.py discovery; scene.py rejects `sensors`; live camera frame | no unit test for `discover()` itself |
| 3.7 Output mode + hub | PASS | output_mode.py (live ValueError text); live (480,640,3) uint8 non-constant frame | depth/imu/lidar decode paths have no test |
| 3.8 ROS via IO plugin | PASS | driver.py:23-35 `load_io_plugin`; ros_bridge.py; headless_smoke `/joint_states --once` (ran locally rc 0) | |
| 3.9 Extra engine args | PASS | gz-up.sh `GZ_SIM_EXTRA_ARGS` | |
| 3.10 Livestream mode env | N/A-OK | stage decides; `GZ_SCENE_STAGE` | |
| 3.11 / 3.12 USD introspection / conversion | N/A-OK | DECISIONS 7; doc/PARITY.md | |
| 4.1 Mounting local models | PASS | setup.gazebo_sample.toml; MODEL_PATH; parity_r1.bats ok 27/28 | |
| 4.2 Bind-source check | PASS | pre/run.sh:33-93 prints `mkdir -p`; bats ok 27 | |
| 4.3 Cache dirs + init script | PASS | init_gazebo_dirs.sh; live: dirs `gz-sim`, `ros` created under WS_PATH | |
| 4.4 Container user | PASS | base host-UID user | |
| 4.5 Permissions doc | PASS | README "Container permissions"; heading test | thinner than isaac |
| 4.6 One instance per checkout | PASS | checkout_identity.sh; live guard refusal + two-clone stop isolation | |
| 4.7 / 4.8 EULA / WebRTC limit | N/A-OK | doc/PARITY.md | |
| 5.1 example/ros2 + camera_bot | PASS | example/ros2 py+cpp, 4 READMEs; CI ros-example (colcon in ros:jazzy); live `[FRAME OK] 640x480` | camera_subscriber.py docstring still mentions Isaac/OmniGraph/Humble |
| 5.2 Standalone smoke | PASS | headless_smoke.sh, stream_smoke.sh | |
| 6.1 Bats smoke | PASS | 60/60 in my devel-test build | |
| 6.2 pytest toolkit | PASS | Dockerfile:631-634; `run.sh -t test -- bash script/ci/unit.sh` → 129 passed (live) | |
| 6.3 Framework unit tests | PARTIAL | test/ci/test_driver.py has 5 framework tests; floor 129 | 112 of 129 are one parametrized rollup test, so the floor overstates coverage |
| 6.4 Integration tests | PASS | headless_smoke.sh (driver-level), ran live | |
| 6.5 Visual e2e | PASS | stream_visual_e2e.sh → record_scene.mjs canvas-change + displacement; CI log | uses a viewer built from source and started by hand, not via the hook |
| 6.6 CI jobs | PASS | main.yaml; ci-rollup needs all 7; every job ran in merge_group | |
| 6.7 Headless smoke | PASS | job + live run | |
| 6.8 Base version monitor | PASS | workflow present | |
| 7.1 i18n READMEs | PASS | 4 READMEs; test_readme_headings.py | |
| 7.2 TEST/CHANGELOG/arch/ADRs | PARTIAL | TEST.md, CHANGELOG, ADR 0001-0003 | no architecture page and no N/A reason (doc/PARITY.md says "architecture above") |
| **P0-1** idle stages + run/exec | PASS | live acceptance met (docker top, pgrep 0, exec, page moves) | |
| **P0-2** viewer lifecycle hooks | PASS (known gap: 0.1.0 unpublished) | live via `GZ_VIEWER_IMAGE`; bats dry-run/stub | |
| **P0-3** host.yaml + resolver | PASS | bats acceptance (absent/bad port/quoted IP; render-launch precedence) | |
| **P1-1** driver framework | PARTIAL | host pytest + live clock/SIGINT pass | `just run scene` breaks in the `_ws` layout and is not CI-tested |
| **P1-2** Scene YAML | PASS | unit + live model list | |
| **P1-3** output hub + IO plugin | PASS | live ValueError; live rgb frame without rclpy; malformed plugin error; `/joint_states --once` in headless_smoke | "no ROS module" assertion checks only `rclpy` |
| **P1-4** camera_bot + ros2 | PASS | headless_smoke.sh:72-84 distance > 0.05 (CI 1.318 m) and `[FRAME OK] 640x480` (live) | drive uses `ros2 topic pub`, not the example cmd_vel_publisher node |
| **P1-5** pytest + unit job | PASS | unit job; 129 passed live | see 6.3 |
| **P2-1** one instance per checkout | PASS | live (§0) | |
| **P2-2** models / bind check / dirs | PASS | bats ok 27/28 | |
| **P2-3** headless + visual gates | PARTIAL | both required by ci-rollup and ran | Frozen-sim failure is demonstrated only by my manual `GZ_RUN=0` run (rc 1); no CI/test asserts it |
| **P3** docs | PASS | Container permissions, ADRs 0001-0003, heading test | |
| PV: sim launches viewer sidecar | PASS | post/run.sh:79-87; live | name token `-viewer` (PARITY_VIEWER said `-gzv`; DECISIONS silent) |
| PV: post-stop rm -f | PASS | live + bats | |
| PV: host.yaml drives viewer, mounted ro | PASS (static) | post/run.sh:26-36,86-87; bats ok 25/29 | |
| PV: hook tested with stub docker | PASS | parity_r1.bats:129-163 | |
| PV: submodule | N/A-OK | none; DECISIONS 1 | |

## 2. mujoco (sim)

| Item | Verdict | Evidence | Notes |
|---|---|---|---|
| 1.1 Stage tree | PASS | Dockerfile:212 … 560/564/568, 575 devel-test; built | |
| 1.2 devel CMD | PASS | Dockerfile:554-555 | |
| 1.3 gui CMD idle | PASS (static) | Dockerfile:560-562; test_container.py | not run live |
| 1.4 headless CMD idle | PASS | live `docker top` sleep only; headless_smoke | |
| 1.5 stream CMD idle | PASS | live `pgrep -c -f mjviz` = 0; stream_smoke.sh:25-26 | |
| 1.6 devel-test content | PASS | pytest in /opt/mujoco-venv, shellcheck+hadolint, bats 52/52 (my build), CMD sleep infinity | |
| 1.7 run/exec split | PASS | live flow; ADR 0001 | |
| 1.8 Healthcheck | N/A-OK | HEALTHCHECK NONE + `/healthz` (live `ok`) | |
| 1.9 Wrapper hooks | PARTIAL | hooks + bats ok 42-52 + checkout_smoke.sh (real run.sh/stop.sh in CI); live | `check_operator_volumes` warning not ported |
| 1.10 `just run scene` | **PARTIAL** | Runs and advances live; in-container SIGINT → exit 0 | **Ctrl-C in the user's terminal orphans the workload** (live pty test; `-T` in justfile.run:6). Not CI-tested |
| 2.1 config/host.yaml | PASS | config/host.yaml.example (stream.ports ws 9010 / serve 5174, rate_hz, auth_key) | |
| 2.2 host_yaml.sh | PASS | host_yaml_spec.bats (absent/bad port/quoted IP/misplaced key) | |
| 2.3 Host settings to workload | PASS | post/run.sh:36-50 → `/etc/mujoco/stream.env`; Config.from_env; checkout_smoke end to end in CI | |
| 2.4 No-driver quick stream | PASS | `mj-up stream` exec'd live; `--print-config` | |
| 2.5 Viewer = pinned image | PASS (hook) / known gap (image) | post/run.sh:28 `${MJ_VIEWER_IMAGE:-ghcr.io/ycpss91255-lab/mujoco_web_viewer:0.1.0}`; ADR 0002; live with override | 0.1.0 unpublished |
| 2.6 run -d starts viewer, stop removes | PASS | live (§0); bats ok 50/52; checkout_smoke | |
| 2.7 / 2.8 Stream UI / physics engine | N/A-OK | doc/PARITY.md 2.7, 2.8 | |
| 2.9 Stream auth/limits | PASS | test_stream.py (4401, latest-wins) | |
| 3.1 Importable framework | PASS | framework/mj_devkit; `test_import_without_engine`; mj-up resolves framework from the install path (layout-safe, unlike gazebo) | |
| 3.2 Driver lifecycle | PASS | driver.py:53-90; `test_setup_error_and_signals`; live SIGINT exit 0 | |
| 3.3 Default driver | PASS | default_driver.py; live | |
| 3.4 run_scene entry | PASS | run_scene.py; `test_custom_driver` | |
| 3.5 Scene YAML (Option A staging) | PASS | scene.py `build_mjcf` into a staging dir; `test_spawn_specs`, `test_staged_assets`; live camera_bot scene | |
| 3.6 Sensors from asset; `sensors:` rejected | **PARTIAL** | `sensors:` rejection tested; cameras discovered | **IMU discovery broken** (live repro, §0); no imu/lidar test |
| 3.7 Output mode + hub | **PARTIAL** | `MJ_OUTPUT_MODE=ros` ValueError tested; rgb works | `imu` kind is dead because of the 3.6 bug |
| 3.8 ROS via IO plugin | PASS | io.py (`MJ_IO_PLUGIN`, `MJ_ROS=1` DeprecationWarning alias); `test_plugin_runs_before_setup`; ros_example.sh `/joint_states --once` (CI) | |
| 3.9 Extra engine args | N/A-OK | in-process engine, no argv | |
| 3.10 Livestream mode env | PASS | `ENV MJ_STREAM=1` in the stream stage; driver serves in-process | `MJ_STREAM` missing from README env table |
| 3.11 / 3.12 | N/A-OK | DECISIONS 7 | |
| 4.1 Mounting local models | PASS | setup.mujoco_sample.toml; MODEL_PATH; checkout_smoke relative model | |
| 4.2 Bind-source check | PARTIAL | check_bind_sources.py + bats + checkout_smoke live refusal | `check_operator_volumes` missing |
| 4.3 Cache dirs | PASS | init_mujoco_dirs.sh (ros/log); engine caches N/A with reason | no chown hint |
| 4.4 / 4.5 user / permissions doc | PASS | README "Container permissions"; test_docs.py | |
| 4.6 One instance per checkout | PASS | checkout_identity.sh + bats + checkout_smoke (two clones, stop isolation) in CI | |
| 4.7 / 4.8 | N/A-OK | doc/PARITY.md | |
| 5.1 example/ros2 + camera_bot | PASS | example/ros2 py+cpp, colcon in ros:jazzy (ros_example.sh); 4 READMEs | |
| 5.2 Standalone smoke | PASS | stream_probe.py (ran live), ros_probe.py, headless_progress.py | |
| 6.1 Bats smoke | PASS | 52/52 | |
| 6.2 pytest toolkit | PASS | 39 passed in the test image (live) | |
| 6.3 Framework unit tests | PASS | test_devkit/scene/output/camera_bot; floor 39 | floor = current count exactly |
| 6.4 Integration tests | PASS | stream/headless/visual smoke, camera render test | |
| 6.5 Visual e2e | PASS | stream_visual_e2e.sh + record_viewer.py canvas diff (CI) | viewer built from source, started by hand |
| 6.6 CI jobs | PASS | ci-rollup needs 6; every job ran | |
| 6.7 Headless smoke | PASS | job + live run | |
| 6.8 Base version monitor | PASS | | |
| 7.1 i18n READMEs | PASS | 4-entry switcher with self-link; test_docs.py heading parity | README only 113 lines (isaac ~370) |
| 7.2 TEST/CHANGELOG/ADRs | PASS | TEST.md, CHANGELOG, ADR 0001-0004; arch page N/A with reason (doc/PARITY.md:57) | |
| **P0-1** | PASS | live acceptance | |
| **P0-2** | PASS (known gap: 0.1.0 unpublished) | live via `MJ_VIEWER_IMAGE`; bats; checkout_smoke | default serve 5174, auth forwarded (bats ok 49/51) |
| **P0-3** | PASS | bats; `mj-up --print-config` test | |
| **P1-1** | PARTIAL | framework PASS | `just run scene` Ctrl-C orphan (live); recipe not CI-tested |
| **P1-2** | PASS | unit + ros_motion_probe hello sha == manifest (CI) | |
| **P1-3** | PARTIAL | all 3 listed acceptance checks pass (`test_camera_output_without_ros` under MUJOCO_GL=egl, plugin, malformed) | IMU bug; no-ROS check is `rclpy` only |
| **P1-4** | PASS | ros_motion_probe > .05 (CI 0.051 m), `640x480 encoding=rgb8` grep; host test_camera_bot | |
| **P1-5** | PASS | unit job in the test image | |
| **P2-1** | PASS | CI checkout_smoke | |
| **P2-2** | PASS | checkout_smoke live refusal/ownership/relative model | |
| **P2-3** | PARTIAL | both jobs required and ran | frozen-sim negatives exist only at the unit level (`test_driver_rejects_frozen_timestep`, `test_headless_progress_requires_advancing_time`), not for the jobs |
| **P3** | PASS (thin) | ADRs, switcher, heading test, Container permissions | README expansion minimal; MJ_STREAM/MJ_OUTPUT_MODE absent from env table |
| PV: sidecar / rm -f / host.yaml ro / stub-docker bats | PASS | post/run.sh:28,65-79; post_run_hook_spec.bats; live | |
| PV: submodule | N/A-OK | | |

## 3. gazebo_web_viewer

| Item | Verdict | Evidence | Notes |
|---|---|---|---|
| Lean runtime vs devel | PASS | Dockerfile:41-57 (npm/npx/corepack removed :52); runtime-test (uncached build ok); npm-kept mutation → rc 1 | |
| Multi-app build stage | PASS | scene-build, example-build | |
| Static serve 5173 | PASS (live) | entrypoint.sh:56; live hook viewer served | default not unit-asserted |
| SERVE_PORT tcp://, unix:/pipe: named | PASS | entrypoint.sh:57-65; entrypoint.bats:74-80 (17/17 in my build) | |
| Boot-time re-render | PASS | entrypoint.bats:37-48 | |
| Invalid config exit 1 | PASS | entrypoint.bats:16-35 | |
| Bundle ignores query | PASS | main.ts DEV gate; mock.mjs `?host=invalid.example` asserts socket URL (e2e-test ok) | |
| serve direct child of init | PASS | serve_parentage.sh in runtime-test ("direct child of PID 9") and runtime-boot (PID 1, my run) | |
| Architectures | PARTIAL | amd64 publish only; README silent | doc |
| Auto-connect full-screen | PASS | live real-sim page reached scene-ready with no click | |
| Transient status hides | PASS | live: hidden at scene-ready; mock.mjs:88 | "Connecting to …" text not asserted in tests (seen live) |
| Connect timeout 20 s | PARTIAL | main.ts:28 | untested |
| Auto-retry backoff | PASS (live) | live 1→2→4→8→16 s, reconnect to scene-ready after restart | backoff not unit-tested |
| Stall detection 5 s / 15 s | PASS | liveness.js; liveness.test.js exact 5000/15000; mock.mjs; live real-sim stalled → ended → reconnect; no false stall on idle shapes.sdf over 30 s | "clears on resume" proven only on the mock (my real-sim freeze killed the stack) |
| Terminal auth error | PASS | index.js:210-222; unit + mock e2e; **live against the real WebsocketServer: auth-rejected, 1 websocket over 30 s** | |
| Model reload | N/A-OK | gzweb | |
| F12 hint | PASS | README + readme.test.mjs | |
| Env surface (GZ_WS_HOST/PORT, SERVE_PORT, auth, VIEWER_HOST_CONFIG) | PASS | entrypoint.bats | |
| MEDIA_PORT / VIEWER_UI_MODE | N/A-OK | | |
| EXAMPLE_PORT 8080 | PASS (live) | example stage boot: :8080 default and :18080 override (my run) | not CI-tested |
| Consumer override `GZ_VIEWER_IMAGE` documented | PASS | README.md:60 + table, 4 languages | |
| setup.toml [environment] | PASS | setup.toml:203-206; runtime-boot (my run, env preserved) | |
| host.yaml public_ip; column-0 / unreadable refused | PASS | read-host-config.mjs; entrypoint.bats:50-60 | unreadable case untested |
| Release workflow (v stripped, no :latest) | PASS (static) | main.yaml:122-173; release_version.sh; workflow.test.mjs | never run on a tag |
| Release blocked w/o real picture | PASS | chromium-e2e (real Harmonic) in ci-rollup | |
| Republish guards | PASS | verify-tag-on-main + check_republish.sh; parity.bats behavioural | |
| Released GHCR image | FAIL (known gap, maintainer) | no tag/release; pull `denied` | item 4 |
| runtime-boot smoke | PASS | runtime_boot_smoke.sh rc 0 locally; job in ci-rollup + publish-image.needs; mutation bats | |
| Multi-instance doc | PASS | README | |
| Co-hosting port | N/A-OK | DECISIONS 2 | |
| Embedded demo + example stage | PARTIAL | examples/embedded-site-demo; example stage boots (live) | the stage's boot path and EXAMPLE_PORT are never run in CI; example bats is grep-only |
| Reusable core | PASS | packages/gz-core + tests | |
| runtime-test stage | PASS | uncached build + npm mutation red | |
| e2e-test stage | PASS | Dockerfile:110-125; uncached build passed scene/auth/example; mock-browser job in ci-rollup | |
| devel-test bats | PASS | 17/17 | thinner than owv (~25 files) |
| kcov gate | PASS (weak) | kcov v43; 100% / 30.3% | ci/ threshold 15% vs 30.3% actual; failing branch untested |
| Example-stage test | PARTIAL | parity.bats greps; mock.mjs panel canvas | |
| README-claims test | PASS | readme.test.mjs via readme_operator_claims.bats | regex misses `${X:-…}` vars |
| Rollup/release-gate test | PASS | workflow.test.mjs (19 combos) | |
| Docs sections ×4 | PASS | 12 headings each; test enforced | no Prerequisites/License; raw docker leads Quick Start |
| ADR | PARTIAL | none (owv has 0001) | |
| §2 item 1 (sim hook) | N/A here; verified in gazebo | | |
| §2 item 2 | N/A-OK (already present) | | |
| §2 item 3 runtime-boot | PASS | as above | |
| §2 item 4 release | FAIL (known gap, maintainer-owned per brief) | | workflow statically ready for v0.1.0 |
| §2 item 5 stall UX | PASS | unit + mock + live real sim | |
| §2 item 6 README | PASS | | |
| §2 item 7 e2e-test | PASS | | |
| §2 item 8 terminal auth | PASS | live real-producer check | |
| §2 item 9 example | PARTIAL | live boot OK, not gated in CI | |
| §2 item 10 bats + kcov | PASS (weak gate) | | |
| §2 item 11 runtime-test hardening | PASS | mutation red | |
| §2 item 12 release hardening | PASS | | |
| §2 item 13 SERVE_PORT messages | PASS | | |

## 4. mujoco_web_viewer

| Item | Verdict | Evidence | Notes |
|---|---|---|---|
| Lean runtime vs devel | PASS | Dockerfile:47-63; runtime-test uncached ok; runtime_hardening.bats | |
| Multi-app build | PASS | scene-build, example-build | |
| Static serve **5174** (DECISIONS 2) | PASS | Dockerfile:61, entrypoint.sh:36, setup.toml:71, host.yaml.example, 4 READMEs, entrypoint.bats:13-16; live hook default | |
| SERVE_PORT unix:/pipe: named | PASS | entrypoint.bats:22-33; my mutation turned devel-test red | |
| Re-render / invalid exit 1 | PASS | entrypoint.bats; runtime.test.mjs | |
| Bundle ignores query | PASS | scene.mjs:81-83 `?host=invalid.invalid` still scene-ready (e2e-test ok) | implicit assertion |
| serve child of init | PASS | serve_parentage.sh via runtime-boot (my run rc 0) | not in the runtime-test stage itself |
| Architectures | PARTIAL | amd64 only, undocumented | |
| Auto-connect | PASS | live real-sim page | |
| Status hides at scene-ready | PASS | live: hidden; scene.mjs:84,102 | |
| Connect timeout 8 s | PARTIAL | index.mjs:119 | untested |
| Auto-retry | PASS | client.test.mjs; live reconnect after workload restart (scene-ready again) | |
| Stall detection | PASS | index.mjs:105-117; client.test.mjs (stalled at 5.6 s, ended + reconnect by 15.8 s); scene.mjs | Playwright waits 6.5 s, not 6. Watchdog armed at hello while model/WASM loads (load > 15 s would loop). Not live-verified by me |
| Terminal auth | PASS (weak) | 4401 → no retry; client.test.mjs:44-56 | no-reconnect not asserted |
| Model reload | PASS | client.test.mjs, scene.mjs | |
| F12 hint | PASS (doc) | | text not asserted |
| Env surface | PASS | entrypoint; README table | |
| MEDIA_PORT / VIEWER_UI_MODE | N/A-OK | | reason not written in docs |
| EXAMPLE_PORT | PASS (static) | entrypoint.sh:33-35; example-test with override | default 8080 path untested |
| Consumer override `MJ_VIEWER_IMAGE` documented | PASS | README:22 ×4 | |
| setup.toml [environment] (item 2) | PASS | env_1..3 = MJ_WS_HOST=127.0.0.1 / MJ_WS_PORT=9010 / SERVE_PORT=5174; runtime_boot.bats mutation | runtime-boot overrides all 3 values, so committed defaults are proven by the TOML test, not by the boot |
| host.yaml / column-0 | PASS | entrypoint.bats:35-44 | |
| Release workflow | PASS (static) | main.yaml; release_version.sh; verify_release.sh | CHANGELOG has duplicate `## Unreleased`, no LICENSE |
| Release blocked w/o real picture | PASS | chromium-e2e runs real `python -m mjviz stream` (in ci-rollup) | pinned to pre-parity mujoco 3cd31bc5, host venv, not the sim image |
| Republish guards | PASS | verify_release.sh + ci.test.mjs fixture | |
| Released GHCR image | FAIL (known gap, maintainer) | 404 / denied | |
| runtime-boot smoke | PASS | rc 0 locally; job in ci-rollup + publish-image.needs; mutation bats | |
| Multi-instance doc | PASS | README:51-53 | |
| Co-hosting port | PASS | 5174 default | |
| Embedded demo + example stage | PASS | example + example-test stages (uncached build: "Chromium rendered nonblank, moving geoms"); example_demo.bats | demo reuses the app's main.js rather than importing mj-core directly |
| Reusable core | PASS | packages/mj-core + tests | |
| runtime-test / e2e-test / devel-test | PASS | uncached builds; e2e-test via extra_stages in ci-rollup | |
| kcov gate | PASS (weak) | 83.7% vs gate 75%; coverage_gate.bats | denominator counts only scripts bats executes (no `--bash-parse-files-in-dir`) |
| README-claims test | PARTIAL | readme_operator_claims.bats | env list hard-coded, not derived from Dockerfile/entrypoint; English link/intro not asserted |
| Docs sections ×4 | PASS | all sections present | thinner than owv; no ADR, no Prerequisites, no shellcheck/hadolint in devel-test |
| §2 item 1 | N/A here; verified in mujoco | | |
| §2 item 2 | PASS | | |
| §2 item 3 | PASS | | |
| §2 item 4 | FAIL (known gap, maintainer-owned) | | |
| §2 item 5 | PASS | | load-time watchdog risk |
| §2 item 6 | PARTIAL | | hard-coded env list |
| §2 item 7 (+ real-mujoco job) | PASS | e2e-test stage + chromium-e2e real producer | pin to pre-parity sim |
| §2 item 8 | N/A-OK (gz only) | | |
| §2 item 9 | PASS | | default 8080 untested |
| §2 item 10 | PASS (weak denominator) | | |
| §2 item 11 | PASS | | |
| §2 item 12 | PASS | | |
| §2 item 13 | PASS | mutation red | |

## 5. Command shapes and docs vs isaac / owv

- **Sims.** These shapes match isaac:
  - `./script/checkout_identity.sh isolate`
  - `just docker build|run -t <stage> [-d]`
  - `just docker exec -t stream gz-up stream` / `mj-up stream`, the analog of `runheadless-host-config.sh`
  - `just run scene <file> [--driver x.py]`
  - `just docker stop`
  - `<ENGINE>_SKIP_STREAM_POST_RUN`, `<ENGINE>_ALLOW_SHARED_IDENTITY`, `<ENGINE>_IO_PLUGIN`, `<ENGINE>_OUTPUT_MODE`

  Deviations:
  - mujoco's recipe adds `-T`, which breaks Ctrl-C.
  - The stage knob is spelled differently in each repo (`GZ_SCENE_STAGE` vs `MJ_SCENE_TARGET`); isaac has none.
  - host.yaml uses `stream.*` (PARITY_SIM P0-3) where isaac has `livestream.*`, as the spec intends.
  - The viewer name token is `-viewer` (gz) / `-mjv` (mj) where isaac uses `-owv`.
  - The gazebo post-run parser ignores `--target=stream`.
  - Neither sim README has isaac's "Stopping a driver script" section. mujoco also lacks "Smoke Tests" and "Python testing toolkit".
  - Viewer names come out as `local-gazebo-a221e413-viewer-gazebo-a221e413` (the project repeats, the same derivation as isaac); cosmetic.
- **Viewers.** Same concepts as owv: runtime image, `serve` on SERVE_PORT, `[environment] env_N`, host.yaml `network.public_ip`, an example stage on 8080, runtime-boot, e2e-test.
  - The env table heading is "Configuration", not "Environment variables".
  - The Quick Start leads with raw `docker build/run` (gz). The `just docker build` / `just docker run -t runtime -d` path is present.
  - Both lack Prerequisites/architecture, License (mj), and an ADR.

## 6. Disagreements with the spec

1. **The P1-1 / 1.10 acceptance does not cover the maintainer's workspace layout.** The spec checks `just run scene` "in an idle headless container", and the gazebo CI/bats satisfy that in a repo-root checkout. But base mounts the `*_ws` parent at `~/work` when one exists, and in the documented layout (`~/gazebo_ws/src/gazebo`) the gazebo recipe exits 127. The spec should require the recipe to work regardless of WS_PATH.
2. **The P2-3 acceptance ("a deliberately frozen sim makes them fail") is untestable as written** unless a negative CI job exists. Both repos instead document it (gz) or unit-test the verdict functions (mj). I treat that as PARTIAL. The spec should say whether a negative CI job is required or unit-level negatives suffice.
3. **PARITY_VIEWER §2 item 1 vs PARITY_SIM P0-2 vs DECISIONS:** container name token (`-gzv`/`-mjv` vs `-viewer`) and host.yaml key root (`websocket.*` vs `stream.*`). DECISIONS is silent. The repos chose gz `-viewer` / mj `-mjv` and `stream.*`. Not counted against them; DECISIONS should pin one.
4. **PARITY_VIEWER item 2** says mj `SERVE_PORT=5173`. DECISIONS #2 (5174) overrides it, and the repo correctly uses 5174.
5. **P1-3 "no ROS module in sys.modules":** both repos assert only `'rclpy' not in sys.modules`. I accepted this as PASS (gz) because a grep shows no ROS imports in the framework, but the spec wording is broader.
6. **Viewer item 4** (release) is assigned to the maintainer by the round brief, yet the acceptance lists it. It is recorded as FAIL (known gap), and it blocks the default sim flow.

## 7. Real gaps, ranked (most important first)

1. **0.1.0 viewer images are not published** (all four repos; DECISIONS 1). The default `just docker run -t stream -d` fails at `docker pull … denied` with the sim container left running (live). Fix:
   - Maintainer cuts `v0.1.0-rc1`, then `v0.1.0` in both viewer repos.
   - Meanwhile, make post-run print an actionable message naming `GZ_VIEWER_IMAGE` / `MJ_VIEWER_IMAGE` on pull failure.
   - After publishing, make stream-visual-e2e use the pinned image through the real hook.
2. **gazebo `just run scene` breaks in a `*_ws/src/gazebo` layout** (exit 127; `PYTHONPATH=~/work/framework` wrong). Fix: resolve paths from the image or the repo's in-container path. Options:
   - COPY `framework/` and `run_scene.sh` into `/opt/gazebo` and make the recipe call an installed `gz-run-scene` (as mujoco's `mj-up scene` does).
   - Or compute the repo's path under `~/work` from WS_PATH vs FILE_PATH and pass `-w`.

   Add a CI step that runs the recipe in a `_ws/src/gazebo` checkout.
3. **mujoco `just run scene` Ctrl-C orphans the workload** (`-T` in `script/local/run/justfile.run:6`). Fix: drop `-T` (or add it only when stdin is not a TTY). Add a pty-driven test that sends `^C` and asserts exit 0 and `pgrep -c -f run_scene` = 0 in the container.
4. **mujoco IMU discovery is broken** (`framework/mj_devkit/output.py:109-120`, numpy.int32 vs enum keys). Fix: key `fields` by `int(...)` and look up `int(kind)`. Add pytest with accelerometer + gyro + framequat (assert an `imu` frame with wxyz orientation) and a rangefinder (lidar shapes). Raise the floor.
5. **No CI test proves the gates fail on a frozen sim (P2-3, both sims).** Fix: add negative CI steps:
   - gz: `! GZ_RUN=0 GZ_HEADLESS_CLOCK_ONLY=1 bash script/ci/headless_smoke.sh`; I verified it fails today.
   - mj: run with a zero-timestep driver and assert `headless_progress.py` / `stream_probe.py` fail.
6. **The `just` recipes are not exercised in CI** (both sims). CI calls run_scene.sh / `mj-up scene` via raw docker exec. Fix: drive `./script/run.sh -t headless -d` + the recipe in headless-smoke.
7. **gazebo_web_viewer example stage is never booted in CI** (item 9). It works live on 8080/18080. Fix: an `example-test` stage like mujoco's, plus a bats case for `EXAMPLE_PORT` precedence.
8. **Viewer test-gate weaknesses:**
   - gzv ci/ coverage gate is 15% vs 30.3% actual, and its failing branch is untested.
   - mjv kcov denominator omits scripts bats never executes.
   - mjv README env test uses a hard-coded list.
   - gzv README regex misses `${X:-}`.

   Fix: raise the thresholds, add `--bash-parse-files-in-dir`, and derive env names from the Dockerfile/entrypoint.
9. **mujoco_web_viewer stall watchdog arms during model load**, and its real-sim CI job is pinned to pre-parity mujoco `3cd31bc5` in a host venv. Fix: arm after `ready`, add a delayed-model test, bump the pin, and add a job using the sim image's `mj-up stream`.
10. **gazebo 2.8:** engine not verified after boot. Fix: check the loaded physics plugin in the gz-up log, or query the world, and fail on mismatch.
11. **gazebo unit floor padded** (112/129 from one parametrized test). Fix: add sensors/transport/ros_bridge unit tests, or use a separate framework floor.
12. **Docs:**
    - Both sims: add "Stopping a driver" and fuller Smoke Tests sections.
    - mujoco README: add `MJ_STREAM`, `MJ_OUTPUT_MODE` and `MODEL_PATH`.
    - gazebo: add an architecture page (or an N/A reason) and fix the camera_subscriber.py Isaac/Humble docstring.
    - Viewers: ADR, Prerequisites/architecture, LICENSE (mj), dedupe the mj CHANGELOG `## Unreleased`.
    - isaac's `check_operator_volumes` warning is missing in both sims.
    - The gazebo post-run parser should accept `--target=stream`.
