# Gazebo I/O plugin API v1

The scene driver calls the configured Python function once per run for
one world and one model. It runs after the world is ready, before unpausing
or calling driver setup. This includes custom drivers. Starting an idle
development container alone does not call the hook.

## Mount a layer and share its output

1. Create `gz-sim/io` in the checkout with `mkdir -p gz-sim/io`. Give each
   concurrent run its own writable host directory.
2. Merge [config/io.setup.toml](../config/io.setup.toml) into
   `setup.local.toml` at the repository root. For a new file, use
   `cp config/io.setup.toml setup.local.toml`. The headless stage inherits
   the normal mounts and adds `./gz-sim/io:/run/gz-io` and
   `GZ_IO_DIR=/run/gz-io`. Use `["stage:stream"]` for a stream scene.
3. For example, if `/srv/layer/my_io.py` defines `attach`, add
   `"volumes.mount_2" = "/srv/layer:/opt/layer:ro"` under the same stage.
   Choose unused indices when merging existing settings. Set these lines
   in `.env.local` and run `just docker setup apply`, then recreate the stage.

   ```dotenv
   GZ_IO_PLUGIN=my_io:attach
   GZ_IO_PLUGIN_PATH=/opt/layer
   ```

4. Mount the same host output directory read-only in the sidecar. Use the same
   numeric user ID in both containers so the sidecar can read private files.

`GZ_IO_PLUGIN` accepts `module:function`, including dotted module names.
An empty or unset value disables the hook. Optional `GZ_IO_PLUGIN_PATH` lists
trusted container directories separated by colons. The driver prepends
them to Python's import path in listed order before import. An invalid
entry, import failure, missing callable, directory creation failure, plugin
exception or invalid return stops the run with a nonzero status.

## Build a thin layer

For a release tag, copy the full `ghcr.io/<owner>/gazebo-sim@sha256:…`
reference from the release notes (`gh release view TAG --json body --jq .body`)
or the Main CI/CD run summary (`release-sim` output `sim_image`).
Pass it as `--build-arg SIM_IMAGE=...` when building this Dockerfile.

```dockerfile
ARG SIM_IMAGE
FROM ${SIM_IMAGE}
COPY my_io.py /opt/layer/
ENV GZ_IO_PLUGIN_PATH=/opt/layer GZ_IO_PLUGIN=my_io:attach
```

The release uses the repository [Dockerfile](../Dockerfile) headless target.
Publication requires the ROS-free base from #77. Keep the plugin free of ROS
imports and run ROS in the sidecar. Mount the matching release checkout at
`/repo` and run `bash /repo/script/run_scene.sh /repo/example/worlds/pendulum.sdf`
inside the container. The default headless command waits for a scene.

Set all four required network identity variables in the sim container, even
for a plugin that uses no ROS. Use a unique partition and a domain ID from
0 through 232. For example, for an isolated `LOCALHOST` run use

```dotenv
GZ_PARTITION=pendulum_run
GZ_IP=127.0.0.1
ROS_DOMAIN_ID=78
ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
```

## Call and cleanup

`attach(world_name, model_name, config)` receives the SDF world name and
the first joint-state publisher's model name, falling back to the first
include's name, first inline model name or `None`. Return `None` or a
zero-argument callable. The driver runs cleanup on exit before stopping
the simulator and deleting the run directory.

| Config key | Type | Meaning |
| --- | --- | --- |
| `api_version` | int | 1. Check before consuming the contract. |
| `world_path` | pathlib.Path | Input SDF or generated SDF for a YAML scene. |
| `directory` | pathlib.Path | Temporary run directory. |
| `io_dir` | pathlib.Path | Created before the call. Defaults to `directory / "io"`. Set `GZ_IO_DIR` to a mounted directory to share files during the run. |
| `env` | dict[str, str] | Driver environment with resolved resource paths. Supplied `GZ_PARTITION`, `GZ_IP`, `ROS_DOMAIN_ID` and `ROS_AUTOMATIC_DISCOVERY_RANGE` values pass through unchanged. |
| `sensors` | list[Sensor] | Frozen records discovered from inline models and resolvable includes. |
| `write_io_file` | callable | `(name: str, text: str) -> None` publishes one UTF-8 file. |
| `mark_ready` | callable | `() -> None` publishes the final marker. |

## Publish a complete set

```python
def attach(world_name, model_name, config):
    write = config['write_io_file']
    write('bridge.yaml', '[]')
    write('joints.yaml', '{}')
    config['mark_ready']()
```

Use a dedicated directory per active run. The driver removes an old
`ready` before calling the plugin. Write each file with a single filename
(no paths, `.`, `..` or reserved `ready`). Each helper writes a temporary
file in that directory, closes it and atomically replaces the destination.
Call `mark_ready()` once, last, during attachment. Later writes fail.
The marker is JSON with `api_version` (1) and `run_id` (the unique
`directory.name` string). Plugins with no sidecar can omit both helpers.

The sidecar should wait for its run's marker, read only expected files,
then recheck the marker and run ID. Discard the set if any file disappears
or the marker changes. On exit, including plugin failure, the driver removes
the marker before plugin cleanup and deletes helper-written files even if
cleanup raises. Direct writes bypass this tracking. After a hard kill,
discard old output before starting a sidecar for another run.

## Versioning

Adding a sensor `kind` or an optional `config` key leaves `api_version` at 1.
Plugins must warn and skip each unknown kind, then continue processing the
remaining entries. Even a familiar message type can have a new meaning.

Only incompatible changes require an `api_version` bump. Examples include
removing or renaming a `config` key or `Sensor` field, changing a field's
type or meaning, or redefining an existing kind. Changing the once-per-run
call, cleanup order or contents of the `ready` marker also requires a bump.

PosePublisher topic discovery preserves the `tf` contract and `api_version` 1.

## Sensor fields

`name` is the sensor name, model name for joint states and drive commands,
joint name for joint commands, or `clock`. `topic` is the absolute Gazebo
topic. `message` omits the `gz.msgs.` prefix. `frame` uses the declared
`gz_frame_id`, then `frame_id`, then sensor name. `rate` is the SDF
update rate in Hz as a float (0 for no limit). Camera info inherits both
fields. Both are `None` for non-sensor endpoints. `mode` is `None` except
on joint commands.

API v1 currently emits these kinds.

| kind | message | Direction |
| --- | --- | --- |
| `rgb`, `depth` | Image | From Gazebo |
| `lidar_2d`, `lidar_3d` | LaserScan | From Gazebo, two views of one topic |
| `imu` | IMU | From Gazebo |
| `joint_state` | Model | From Gazebo |
| `cmd_vel` | Twist | To Gazebo |
| `camera_info` | CameraInfo | From Gazebo, one per RGB or depth camera |
| `joint_command` | Double or Actuators | To Gazebo |
| `clock` | Clock | From Gazebo on `/clock` |
| `tf` | Pose or Pose_V | From Gazebo, named for the model |

The last four kinds follow all original entries.
Camera info uses `camera/camera_info_topic` or replaces the image topic's
last component with `camera_info`.

DiffDrive publishes Pose_V on `tf_topic` (default `/model/M/tf`).

The shipped image uses [gz-sim 8.16.0](https://github.com/gazebosim/gz-sim/blob/gz-sim8_8.16.0/src/systems/pose_publisher/PosePublisher.cc#L259-L282).
PosePublisher uses a valid `<topic>` verbatim. Omitting it selects the model
scope without the world prefix followed by `/pose`, for example `/model/M/pose`.
The `publish_*_pose` flags select which poses to send. `use_pose_vector_msg`
selects Pose_V instead of Pose.

With `static_publisher` enabled, Gazebo appends `_static` before
[Gazebo Transport](https://github.com/gazebosim/gz-transport/blob/gz-transport13_13.7.1/src/TopicUtils.cc)
adds a leading slash and removes a trailing slash. Thus `links/` gives
`/links` and `/links/_static`. Transport rejects empty names, `/`, names
longer than 65,535 bytes and names containing a space, `~`, `//`, `@` or `:=`.
Gazebo logs an error and uses the default for an invalid topic. Discovery
raises `ValueError` naming the model and topic so the mistake is visible.

Historically, [gz-sim 8.11.0](https://github.com/gazebosim/gz-sim/blob/gz-sim8_8.11.0/src/systems/pose_publisher/PosePublisher.cc#L257-L264)
ignored `<topic>` and always used the scoped default.

In a server-only 8.16.0 world with model `bot`, `gz topic -l` listed these
pose topics and `gz topic -e -n 1 -t TOPIC` received poses on each.

| `<topic>` | `static_publisher=false` | `static_publisher=true` |
| --- | --- | --- |
| omitted | `/model/bot/pose` | `/model/bot/pose`, `/model/bot/pose_static` |
| `links` | `/links` | `/links`, `/links_static` |
| `bad//links` (invalid) | `/model/bot/pose` | `/model/bot/pose`, `/model/bot/pose_static` |

Under `/model/M/joint/J/`, JointPositionController uses `I/cmd_pos`
(mode `position`, joint index I defaults to 0), JointController uses
`cmd_vel` (`velocity`, including force PID), and ApplyJointForce uses
`cmd_force` (`effort`). The first two honor `topic`, then model-relative
`sub_topic`. Multiple joints share the first joint's topic. With
`use_actuator_msg` enabled and `actuator_number` present, they use
Actuators and default to `/actuators`. Read actuator indices from the SDF.

## ROS example with [gazebo_ros_io v0.1.0-rc3](https://github.com/ycpss91255-lab/gazebo_ros_io/releases/tag/v0.1.0-rc3)

From the repository root on Linux, load the pins, pull the layer and sidecar with Docker, then run the example.

```bash
source script/ci/ros_io.sh
docker pull "$ROS_LAYER_IMAGE"
docker pull "$ROS_SIDECAR_IMAGE"
bash script/ci/ros_example.sh
```

The layer loads `gz_ros_io:plugin` before unpause. The sidecar reads the session manifest and generated mappings, including `/clock` and `/camera/image`. The runner tests both Jazzy packages with colcon, checks `/joint_states` and a 640×480 frame, and requires `/cmd_vel` to move the robot more than 0.05 m.

For your own scene, mount the checkout at `/repo:ro` in the layer and run
`bash /repo/script/run_scene.sh /repo/example/camera_bot.yaml`. The image
sets `GZ_IO_PLUGIN_PATH=/opt/gz-io` and `GZ_IO_PLUGIN=gz_ros_io:plugin`.
By default (`LOCALHOST`), the simulator uses `--network bridge` with no published ports, so it can still download Fuel assets. The sidecar and ROS clients share its network with `--network container:<sim>` or `docker exec`. The sidecar restricts Fast DDS to loopback. Set `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` to use host networking for all three.
Use the loopback default for `GZ_IP`, a unique `GZ_PARTITION`,
the same discovery range and a free `ROS_DOMAIN_ID`
from 1 through 232 for both containers.

Share a fresh `GZ_IO_SESSION` UUID and `GZ_IO_DIR=/io`. Bind the same
empty directory writable in the layer and read-only in the sidecar,
with the same numeric user. Start the sidecar with `--ipc=none` and
no command. It waits for `ready`, verifies the session and run ID in
`run.json`, then reads `bridge.yaml` and `joints.json`. Do not set
`GZ_BRIDGE_CONFIG` in the simulator.
