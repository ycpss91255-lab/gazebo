# R14 independent verification of the rc2 candidate: gazebo

Independent Claude verification of the rc2 candidate against the Isaac repos themselves (isaac, omniverse_web_viewer, isaac_physics_test). This file holds the part of the verdict about this repo plus the cross-repo summary. Evidence: [`evidence/r14-claude/`](evidence/r14-claude/).

## Gazebo sim (core.cyc-nuc-001, gazebo f7f9055)

Isolated checkout (`./script/checkout_identity.sh isolate`, project `gazebo-274295d6`). The Compose-created stream container and the hook-created viewer cannot take an extra `owner` label without changing the user flow, so they were tracked by the isolated project name. Before stopping I read `script/hooks/post/stop.sh`, `viewer_remove` and the base reclaim step: stop is `compose down` for the project, the viewer is removed by name plus project label, and reclaim only touches networks labelled `base.checkout.path` (0 on this host).

| Step | Command | Result | Evidence |
|---|---|---|---|
| rc2 absent, no override | `docker image inspect …:0.1.0-rc2` fails; `GZ_VIEWER_IMAGE` unset in env, `.env.local`, `setup.local.toml` | PASS | `run-default-rc2.log` |
| build | `just docker build -t stream` | PASS (warm cache) | — |
| run | `env -u GZ_VIEWER_IMAGE just docker run -t stream -d` | PASS, real pull, digest `sha256:705cca7a2d1c27405423b491f6b3734f57d09e4985f7af904f1a3e01d278173d`, label revision 1d594ee (contains the framing fix d525d22) | `run-default-rc2.log`, `rc2-image.json` |
| pendulum | `GZ_WORLD` in `.env.local`, `just docker exec -t stream gz-up stream` | PASS, swing clearly visible. rAF 60.0/s (no gap > 25 ms), WS 58.3 msg/s, distinct canvas 56.8/s, lossless changed 55.2/s, mpdecimate 53.5/s; ffprobe 60/1, 600 frames, 10.00 s | `pendulum-screenshot.png`, `pendulum-r14.mp4`, `pendulum-analysis.json`, `pendulum-timeline.png` |
| warehouse_pushback | `GZ_SCENE_STAGE=stream just run scene example/warehouse_pushback.yaml`, README drive 0.6 m/s, 115 msgs at 20 Hz | PASS: robot y −1.150 → −0.080 m; pallet_0 y 0.500 → 0.640 m; pallets 1/2 +0.100/+0.060 m | `wpush-pose-before.txt`, `wpush-pose-after.txt`, `wpush-crop-t1-t8-t14.png`, `wpush-r14.mp4`, `wpush-timeline.png` |
| camera_bot | `just run scene example/camera_bot.yaml` | PASS, renders; camera topic 9.0 Hz | `camerabot-screenshot.png` |
| viewer pull failure | `GZ_VIEWER_IMAGE=…:0.0.0-does-not-exist just docker run -t stream -d` | FIXED: rc 1, message names the failing and the pinned image, 0 containers left | `rollback-bad-viewer.log` |
| stop | `just docker stop` | PASS, 0 containers by project label, viewer label or name | `stop-final.log` |

Gazebo-specific findings
1. Cross-host `/cmd_vel` leakage (see the safety finding): the robot had been driven before I published anything. `ROS_DOMAIN_ID` unset, discovery range SUBNET, no `GZ_PARTITION`.
2. The warehouse default camera is too far away: the push is a few pixels, below `mpdecimate`'s threshold; gazebo #32 cropped its clip to compensate. Frame the rack and robot in the default view.
3. `Frame.physics_step` is always `None` for sensor frames, and no loop in the repo passes a step (`framework/gz_devkit/transport.py:78`, `output_hub.py:161`). Isaac fills it from `SimulationManager.get_num_physics_steps()` and rejects untimed readers without a step.
4. The pendulum loads only when `GZ_WORLD` is set in `.env.local` before `run`; otherwise `gz-up` loads `empty.sdf`. The README says so but it is easy to miss.
5. Still open from R11: `script/test`/pre-push/scope groups, GUI runtime test, upstream tracking bot, release-tree check, hygiene CI, UID matrix, `base` stage, docs sections (differences from the official image, stopping a driver, cache table), `livestream.ui=ui` limitation note.

![pendulum](evidence/r14-claude/pendulum-screenshot.png)

![pendulum timeline](evidence/r14-claude/pendulum-timeline.png)

![warehouse push t=1, 8, 14 s](evidence/r14-claude/wpush-crop-t1-t8-t14.png)

![warehouse timeline](evidence/r14-claude/wpush-timeline.png)

![camera_bot](evidence/r14-claude/camerabot-screenshot.png)

Videos: [`pendulum-r14.mp4`](evidence/r14-claude/pendulum-r14.mp4), [`wpush-r14.mp4`](evidence/r14-claude/wpush-r14.mp4), [`warehouse-r14.mp4`](evidence/r14-claude/warehouse-r14.mp4). Per-bin analysis of the PR clips: [`pr30-warehouse-clip-bins.json`](evidence/r14-claude/pr30-warehouse-clip-bins.json), [`pr32-warehouse-clip-bins.json`](evidence/r14-claude/pr32-warehouse-clip-bins.json), [`pr32-pendulum-clip-bins.json`](evidence/r14-claude/pr32-pendulum-clip-bins.json). Probe: [`probe.mjs`](evidence/r14-claude/probe.mjs), [`analyze.py`](evidence/r14-claude/analyze.py), [`clipbins.py`](evidence/r14-claude/clipbins.py).

## Cross-repo summary (R14, Claude verifier)

Reference: `isaac` @ fd987ab, `omniverse_web_viewer` @ 364b39a, `isaac_physics_test` @ 9c08bed (main, includes the shared difference record).
Targets (main at the time of the check): gazebo @ f7f9055, mujoco @ 334778f, gazebo_web_viewer @ 1d594ee (= tag `v0.1.0-rc2`), mujoco_web_viewer @ 2d1aee5 (= tag `v0.1.0-rc2`), gazebo_physics_test @ f2b1f7c, mujoco_physics_test @ 8ccfb92.
Hosts: core.cyc-nuc-001 (Gazebo), core.cyc-nuc-002 (MuJoCo). Browser: Playwright Chromium, headed on Xvfb, hardware WebGL through `/dev/dri` (plus a SwiftShader lane on MuJoCo). PRESENT/FIXED means I ran it on a NUC unless marked "source read". False PASS is treated as worse than false FAIL.

| Area | gazebo | mujoco | Verdict |
|---|---|---|---|
| Default flow, no viewer override (rc2 removed first, real pull) | PASS: digest `sha256:705cca7a…` (label rev 1d594ee) | PASS: digest `sha256:46232ddd…` (label rev 2d1aee5) | `just docker run -t stream -d`, up, browser motion, warehouse_pushback driven by `/cmd_vel`, `just docker stop` leaves nothing |
| Viewer pull failure | FIXED: rc 1, both images named, no container left | FIXED: rc 1, stream stopped (Exited 143); the stopped container stays until `just docker stop` | |
| Pendulum framing | FIXED: swing clearly visible | FIXED | |
| warehouse_pushback driven by `/cmd_vel` | FIXED: robot y −1.150 → −0.080 m, pallet_0 +0.140 m | FIXED: robot 2.847 m, floor pallet x 1.45 → 3.425 m; requires `MJ_IO_PLUGIN=mjviz.ros:setup_ros`, documented only in `example/README.md` | |
| Physics re-run (A-212, B-218, D1, load, planar `/cmd_vel`, C-221 artic) | PASS, measurement blocks bit-identical to committed | PASS, identical apart from timestamps | B-218 carried/failed brackets sit below √(2μgL) = 2.078 / 3.285 m/s: Gazebo [1.974, 2.026] and [3.039, 3.121] (2.5–7.5 % low), MuJoCo [1.922, 1.974] and [3.039, 3.121] (5–7.5 % low); both pass only on the 10 % tolerance |
| `record_demo` 60 fps | FIXED: 60/1, every frame distinct | FIXED; REPRODUCE §3 `--video` commands fail without `imageio_ffmpeg` in the image | |
| Low distinct-fps clips | static/slow scene + mpdecimate threshold, **not dropped frames** | same, with hardware WebGL; **SwiftShader does drop frames** (31–42 rAF/s vs 58 states/s) | see "Low distinct-frame clips" below |
| SIM_DIFFERENCES.md | byte-identical in all three repos (sha256 `e61300ee…`), 101 pinned links resolve | | **incomplete/inaccurate**: D1 rows mis-aligned, MuJoCo planar `/cmd_vel` missing, uncovered Isaac items absent, sync check not enforced |
| Process (36 PRs since R11) | all linked to an issue, noreply author/committer, 0 added code comments | same | mujoco_physics_test #64 (C-221 artic) has no result video |

### Low distinct-frame clips: verdict with source-level evidence

Method (both engines): a Playwright init script runs before page scripts, forces `preserveDrawingBuffer`, hashes a downsampled canvas readback inside every `requestAnimationFrame` callback and logs rAF timestamps; it wraps `WebSocket` and counts messages whose pose/qpos payload changed (Gazebo: protobuf header removed before hashing). In parallel x11grab records lossless 60 fps; exact per-frame `framemd5` and `mpdecimate` are binned per window.

Gazebo warehouse_pushback, README drive (live, rc2):

| Window | rAF/s | WS msgs/s | pose changes/s | distinct canvas/s | lossless changed/s | mpdecimate/s |
|---|---:|---:|---:|---:|---:|---:|
| idle before command | 60 | 54 | 0 | 0 | 0 | 0–2 |
| driving | 54–62 | 44–56 | 40–54 | 34–52 | 40–54 | 28–46 |
| pushing pallets | 60 | 48–58 | 44–56 | 0–8 (half-res) | 24–46 | 0 |
| idle after zero Twist | 60 | ~54 | 0 | 0 | 0 | 0 |
| whole clip | 59.6 | 53.4 | 24.1 | 8.9 | 19.1 | 6.1 |

MuJoCo warehouse_pushback, hardware WebGL:

| Window | rAF/s | WS msgs/s | distinct canvas/s | lossless distinct/s | mpdecimate/s |
|---|---:|---:|---:|---:|---:|
| idle start | 59.9 | 58.3 | 0.0 | 0.7 | 0.4 |
| driving | 60.0 | 58.4 | 58.0 | 58.2 | 43.8 |
| idle end | 59.9 | 58.5 | 0.4 | 0.0 | 0.0 |
| whole clip | 59.9 | 58.4 | 18.0 | 18.0 | 13.5 |

- **warehouse_pushback, Gazebo 11.0 and MuJoCo 17.3 distinct/s: static scene, not dropped frames.** The published clips binned per 0.5–1 s show 0 before the command, 34–60 while driving and 0 after the stop (gazebo #32: 0 for 2 s, 12/60/56/56/34, then 0 for 5.5 s; mujoco #33 per second 1, 0, 18, 36, 36, 37, 18). In the live runs the canvas changes at the source state rate whenever the state changes. In Gazebo the pallet push itself is a few pixels at the default camera distance, so `mpdecimate` drops it (0/s) while exact hashes still change 24–46/s.
- **Viewer release-gate clips (gazebo_web_viewer #14 40.7/s, mujoco_web_viewer #12 16.2/s): mpdecimate threshold artifact on a small or decaying pendulum swing.** Live with the same rc2 images: Gazebo 56.8 distinct canvas renders/s (WS 58.3/s, rAF 60.0/s, lossless 55.2/s); MuJoCo canvas changes 57–58/s throughout while the mean per-pixel change falls from 0.214 to 0.027 and mpdecimate falls from 45.4 to 11.4/s. All 360 frames of the mujoco #12 clip are exactly distinct.
- The renderer ceiling is the WebSocket state rate (about 54–58/s), not 60.
- **Dropped frames do occur with software WebGL**: MuJoCo with SwiftShader managed 42 rAF/s without the probe (31–36 with it) against 58 states/s. The mujoco #33 evidence was recorded on llvmpipe.
- Physics law clips: every frame is distinct because the on-screen telemetry text changes every frame, so the distinct-frame metric cannot detect a frozen scene there. Measure on a crop without the HUD.

### SIM_DIFFERENCES.md (shared record) state

- Merged in all three repos (gazebo_physics_test #69–#71, mujoco_physics_test #69–#71, isaac_physics_test #43–#45); byte-identical (sha256 `e61300eeef218fc3bd5a86b9794550424b4a6231b6dbe66706d8b3a82c3d31e2`); README and COMPARISON link the three copies; all 101 pinned evidence links resolve; `tools/check_sim_differences.py` passes in all three.
- **Not enforced:** the peer comparison step runs with `continue-on-error: true`, and the `sim-differences-sync` job is not in `ci-rollup` `needs` in any of the three repos. A diverging copy merges green.
- **D1 rows compare different cases.** Rows are matched by index, but Gazebo's `D1.json` interleaves noFF/FF per stiffness while MuJoCo lists the four noFF cases first. `control_lag_1` therefore puts Gazebo 10 kN/m FF (1.4e−12, law "< 0.08") next to MuJoCo 100 kN/m noFF (2.53) and Isaac 100 kN/m (2.40). Rows `control_lag_1..6`, `backoff_1..6` and `cube_travel_1..6` are not cross-engine comparisons. Fix: key rows by (stiffness, lane).
- **MuJoCo planar `/cmd_vel` is missing.** The record pins MuJoCo c973e30, before mujoco_physics_test #65 merged the ROS lane inside `exp_planar_drive.py`. The `planar-cmd-vel` row shows MuJoCo N/A, and no MuJoCo result file exists for it to cite.
- **Isaac items with no counterpart are not recorded at all**: `verify_decomp_pocket`, `verify_real_pallet_insertion`, `verify_pallet_entry_map`, `verify_real_asset_collision`, `verify_collision_import`, `verify_import_fidelity`, `verify_urdf_mesh_collision_path`, `velocity_test.py` (Model B wheel), `exp_modela_usd_stability.py`, the OpenBase `cmd_vel_planar_*` scripts as a dynamic-contact lane, and warehouse_pushback. Each needs a row saying "no counterpart" with the reason.

**Re-read after the check (current main, gazebo_physics_test cea6e90, mujoco_physics_test a5496fa, isaac_physics_test 64f540e):** the record was updated while this verification ran (R15B/R16 PRs). The three copies are again byte-identical (sha256 `78710a2711e26beede43737d8f944bf86d17eb7c03fbf01c9c0cadc9350789a3`); `sim-differences-sync` is now in `ci-rollup` `needs` in all three repos (enforced); the `planar-cmd-vel` row now carries MuJoCo PASS from a MuJoCo ROS trace (e2b94c3). Still open on current main: the D1 rows remain index-matched (`control_lag_1` still compares Gazebo FF 1.4e−12 with MuJoCo/Isaac noFF), and the uncovered Isaac items above still have no rows.

### Safety finding: default ROS/Gazebo isolation

On both NUCs, `/cmd_vel` traffic crossed between unrelated stacks on the shared subnet. On core.cyc-nuc-001 the warehouse robot had already been driven (y = −0.086 m, pallet_0 at 0.634 m) before I published anything; on core.cyc-nuc-002 a foreign `ros_gz_bridge` subscriber appeared on `/cmd_vel`, so my first 6 s publish on domain 0 probably reached another machine's Gazebo robot. Source: both sims run the container on the host network (`setup.toml` `[network] mode = "host"`, gazebo line 133, mujoco line 35), and no file in either repo sets a default `ROS_DOMAIN_ID`, `ROS_AUTOMATIC_DISCOVERY_RANGE` or `GZ_PARTITION` (in the running stream containers they were unset/0, SUBNET and unset). gazebo `README.md:51` asks for a distinct partition and domain only for multiple instances; the mujoco ROS example uses a fixed `ROS_DOMAIN_ID=37`. `checkout_identity.sh isolate` only isolates image and project names. Any warehouse evidence recorded on this shared network around the same time (including other verifiers' runs) may have been driven by a foreign publisher and should be cross-checked. After setting a private domain and partition no foreign motion appeared. Fix: have `isolate` write a unique `ROS_DOMAIN_ID`/`GZ_PARTITION` (or `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`) into `.env.local`, and say so in the quick start and in the example drive commands.

### R11 gaps, re-checked

| # | R11 gap | Status | Evidence |
|---|---|---|---|
| 1 | Default viewer pin not published | FIXED (rc2; final `v0.1.0` still not cut) | default-flow runs |
| 2 | Failed viewer pull leaves the sim running | FIXED | rollback logs |
| 3 | GPU/WebGL and host `curl` undocumented | FIXED (gazebo README 88–90, mujoco README 10–12) | source read |
| 4 | Pendulum motion barely visible | FIXED | pendulum clips |
| 5 | Warehouse robot not drivable / 24 fps clips | FIXED (MuJoCo needs the IO-plugin line) | warehouse clips |
| 6 | `record_demo` and #45/#47 clips not 60 fps | FIXED | physics video table |
| 7 | MuJoCo experiment ImportError | FIXED; REPRODUCE §3 `--video` still fails (`imageio_ffmpeg`) | mujoco physics logs |
| 8 | Planar chassis without ROS `/cmd_vel` | PARTIAL: Gazebo body hangs 25 mm above the ground with gravity off (no contact); MuJoCo publishes and subscribes in one process on a P-P-R chain with floor collision off. Isaac drops OpenBase onto the ground and is driven by an external 10 Hz publisher | source read + re-run |
| 9 | C-221 artic never run | FIXED (Gazebo informational, MuJoCo PASS, Isaac ERROR) | re-run |
| 10 | Frame lacks `physics_step`/`stamp_estimated` | MuJoCo FIXED; Gazebo PARTIAL: fields exist, but sensor frames always carry `physics_step=None`, no in-repo loop passes a step, and untimed readers without a step are accepted (Isaac raises, `output_hub.py:142-143`) | source read |
| 11 | Viewer release not gated on a real producer | FIXED: gazebo `chromium-e2e --require-live-picture` with real `gz sim` producer gates `publish-image`; mujoco builds a real stream image, but pinned to mujoco 065da2a (parity-r2), not current main | source read |
| 12 | `script/test`, pre-push, scope groups, GUI runtime test, upstream tracking bot, release-tree check, UID matrix, linters, CONTRIBUTING/PR template/dependabot | STILL OPEN (out of R12 scope) | source read |
| 13 | Docs: differences from official image, stopping a driver, cache table, physics ADRs/CONTEXT | STILL OPEN | source read |
| 14 | Docker `base` UID-probe stage | STILL OPEN | Dockerfile |
| 15 | Viewer tag-shape check, changed-scope selection, release-blocked report | STILL OPEN | workflows |
| 16 | Viewer status-transition e2e | PRESENT (gazebo `mock.mjs` stalled→ended, mujoco `scene.mjs` stalled) | source read |
| 17 | mujoco_web_viewer arm64 runtime | PRESENT, and already present at R11 (f16d2ce): the R11 Claude claim was a false FAIL | workflow |
| 18 | Collision approximation / fork insertion experiments | STILL OPEN (asset layer, out of scope) | — |
| 19 | A-212/D1 time series in result JSON; load `payload_gap` metric; experiments in CI; mujoco integration tests; Model B wheel | STILL OPEN | result JSON, ci.yaml |
| 20 | Codex: Isaac B-218 pitch, aligned D1 traces, timed planar trajectory | STILL OPEN (no new Isaac runs) | isaac_physics_test |
| 21 | Process: PRs without issue, non-60 fps screen PRs | FIXED for all PRs since R11, except mujoco_physics_test #64 without video | PR audit |
| 22 | Codex: host override, two isolated instances and stop in the published-image integration job | STILL OPEN: `stream_visual_e2e.sh` runs one instance with the pinned image | source read |
| 23 | Codex: per-example canvas/state checks in CI (camera_bot, warehouse actuation) | STILL OPEN: CI visual e2e uses the pendulum only; warehouse actuation checked only in PR evidence and here | source read |
| 24 | Codex: D1-viz media paired with simulation timestamps | PARTIAL: law clips now render one frame per 1/60 s of simulated time with an on-screen sim-time HUD; no separate timestamp track | physics clips |
| 25 | Claude: MuJoCo D1 back-off at k = 1e7 noise-dominated | STILL OPEN: contact back-off 0.000607 mm vs predicted 0.000499 mm (+22 %), passes via the absolute allowance | MuJoCo `D1.json` |
| 26 | Claude: PR #52 cites Harmonic "8.15.0" | not a repo defect; repo docs and results say gz-sim 8.11.0 (re-run: 8.11.0 / gz-physics 7.6.0) | result JSON |
| 27 | Claude: MuJoCo viewer checker floor texture and one 404 per page load | STILL OPEN: no viewer code change since R11 except the release gate (no builtin-texture support in `apps/`/`packages/`); not re-checked visually | git log, source read |

No gap was found REGRESSED.

Ranked open items (fix first at the top)
1. Default ROS/Gazebo isolation (cross-host `/cmd_vel` leakage) in both sims.
2. SIM_DIFFERENCES: re-key D1 rows, add the MuJoCo planar `/cmd_vel` result, add "no counterpart" rows, make the sync job required.
3. Planar `/cmd_vel` lanes in contact with the ground and driven by an external publisher, like Isaac.
4. Gazebo `Frame.physics_step` filled from the simulation iteration.
5. MuJoCo: document `MJ_IO_PLUGIN=mjviz.ros:setup_ros` in the top-level README; ship `imageio_ffmpeg` (or document the venv) for REPRODUCE §3.
6. Gazebo warehouse_pushback default camera framing (the push is a few pixels).
7. mujoco_web_viewer real-producer gate pinned to an old simulator commit.
8. The CI/hygiene/docs parity items (#12–#15, #19).
