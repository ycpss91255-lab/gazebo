# Gazebo I/O plugin API v1

`just run scene` calls the configured Python function once after the world is
ready and before unpausing or calling driver setup. This includes custom
drivers. Starting a container alone does not call the hook.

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

4. Mount the same host output directory read-only in the sidecar. The
   plugin owns file names, formats, readiness signaling and stale-file cleanup.
   It can write bridge YAML and a joint map without starting ROS in the driver.

`GZ_IO_PLUGIN` accepts `module:function`, including dotted module names.
An empty or unset value disables the hook and leaves the existing
`GZ_BRIDGE_CONFIG` fallback available. Optional `GZ_IO_PLUGIN_PATH` lists
trusted container directories separated by colons. The driver prepends
them to Python's import path in listed order before import. An invalid
entry, import failure, missing callable, directory creation failure, plugin
exception or invalid return stops the run with a nonzero status.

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
| `io_dir` | pathlib.Path | Created before the call. Defaults to `directory / "io"`. Set `GZ_IO_DIR` to a mounted directory to retain files. |
| `env` | dict[str, str] | Driver environment with resolved resource paths. Supplied `GZ_PARTITION`, `GZ_IP`, `ROS_DOMAIN_ID` and `ROS_AUTOMATIC_DISCOVERY_RANGE` values pass through unchanged. |
| `sensors` | list[Sensor] | Frozen records discovered from inline models and resolvable includes. |

## Sensor fields

`name` is the sensor name, model name for joint states and drive commands,
joint name for joint commands, or `clock`. `topic` is the absolute Gazebo
topic. `message` omits the `gz.msgs.` prefix. `frame` uses the declared
`gz_frame_id`, then `frame_id`, then sensor name. `rate` is the SDF
update rate in Hz as a float (0 for no limit). Camera info inherits both
fields. Both are `None` for non-sensor endpoints. `mode` is `None` except
on joint commands.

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

The last three kinds follow all original entries. Ignore unknown kinds.
Camera info uses `camera/camera_info_topic` or replaces the image topic's
last component with `camera_info`.

Under `/model/M/joint/J/`, JointPositionController uses `I/cmd_pos`
(mode `position`, joint index I defaults to 0), JointController uses
`cmd_vel` (`velocity`, including force PID), and ApplyJointForce uses
`cmd_force` (`effort`). The first two honor `topic`, then model-relative
`sub_topic`. Multiple joints share the first joint's topic. With
`use_actuator_msg` enabled and `actuator_number` present, they use
Actuators and default to `/actuators`. Read actuator indices from the SDF.
