# Changelog

## [Unreleased]

### Added

- Python scene drivers, SDF scene assembly, and native sensor callbacks.
- camera_bot and bidirectional Jazzy example packages.
- Required headless, visual stream, and Jazzy example CI gates.

- ROS 2 Jazzy and Gazebo Harmonic development, GUI, headless, and WebSocket
  stream stages.
- Pendulum world, clock bridge configuration, and a stream smoke test that
  verifies scene discovery, live link motion, and URDF mesh delivery.
- Stable Compose paths for repository models and examples alongside the ROS workspace.
- Merge-queue CI with commit attribution, a required `ci-rollup` check, and
  release gating.
- Four-language setup guides and repository ruleset configuration.
- Local PR demo recording with verified live pendulum motion, an MP4 to
  attach to the PR, and a GIF fallback.
- Documented the unified asset conversion layer and the simulator/viewer boundary.

### Changed

- Documented how Harmonic counts idle WebSocket clients and closes the sender when over the limit.

- GUI, headless and stream stages idle until a workload is launched with
  `just docker exec`.
- Detached stream startup launches the pinned Gazebo viewer and passes
  per-host configuration to both containers. Project stop removes its viewer.
- Isolated checkout names, persistent caches, and a read-only model mount
  sample support running multiple Gazebo checkouts on one host.
- CI requires the Python unit suite and exercises the run-then-exec stream flow.

### Fixed

- Tilted single-row GPU lidar uses its reported elevation when projecting 3D points.
- Native planar GPU lidar produces finite 3D points on the sensor’s XY plane.
- The stream launcher compensates for Harmonic’s WebSocket connection count.
- Detached stream startup accepts `--target=stream` and reports how to override
  an unavailable viewer image.
- Pre-run checks warn when an operator volume list drops repository mounts.

- Scene launches from checkouts at `<workspace>/src/gazebo`.
- Startup fails when Gazebo cannot confirm the requested physics library.
- Scene YAML honors `spawn_overrides.visible` and rejects unknown override keys.
- Python 2D lidar frames use the sensor limits for infinite native ranges.
- CI exercises both scene checkout layouts and requires motion checks to reject
  a paused simulation. The Python test floor also counts distinct functions.
