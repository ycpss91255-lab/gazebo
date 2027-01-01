# Independent Gazebo verification

Gazebo owns the simulator and streaming protocol. The browser viewer runs as a separate sidecar. Each verdict describes the revisions audited at the time. Later rounds record fixes and follow-up findings.

| Round | Verifier | Date | Items | Verdict summary | Verdict |
|---|---|---|---|---|---|
| Initial parity | Claude | 2026-12-08 | Runtime stages, wrapper and hooks, scene driver, sensors, ROS, CI, docs | Live stream and camera passed. Nested workspace scene recipe failed, with gaps in engine validation, CI and docs. | [Verdict](parity_claude.md) |
| Initial parity | Codex | 2026-12-08 | Runtime stages, sidecar, scene and sensor contracts, isolation, ROS and CI | Live and smoke flows passed. Engine validation, visibility, sensor coverage and viewer release gaps remained. | [Verdict](parity_codex.md) |
| R3 parity re-verification | Codex | 2026-12-08 | Nested workspace, engine validation, native sensors, auth and limits, frozen gates, docs | Recipe, engine, visibility and CI fixes verified. Planar lidar crashed and the WebSocket limit admitted one fewer client. | [Verdict](reverify_parity_codex.md) |
| R4 parity re-verification | Claude | 2026-12-08 | Planar lidar, connection limit, wrapper syntax, pull guidance, volume warnings, architecture guide | Six fixes verified. Tilted single-row lidar and idle-socket eviction surfaced. | [Verdict](reverify_r4_parity_claude.md) |
| R5 simulator re-verification | Codex | 2026-12-08 | Tilted lidar, eviction documentation and regression test, license, camera docs, wrapper and smoke flows | Targeted Gazebo fixes verified. Viewer 0.1.0 release remained open. | [Verdict](reverify_r5_sim_codex.md) |
| Cross-host isolation (#60, #109) | Codex | 2027-01-01 | ROS 2 and Gazebo Transport on cyc-nuc-001 and cyc-nuc-003 with the rc2 sidecar | Three consecutive pairs passed with containerized setup helpers. Defaults blocked peer discovery and payloads in both directions. Opt-in enabled both. | [Verification](cross-host-isolation.md) |

The three re-verification dates come from the handoff files' timestamps. Retained browser frames and selected logs are linked from the verdicts. Logs have local paths and sensitive strings redacted.
