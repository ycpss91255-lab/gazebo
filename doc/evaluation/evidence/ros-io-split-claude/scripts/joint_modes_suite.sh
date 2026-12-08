#!/usr/bin/env bash
# Usage: joint_modes_suite.sh <sim-image> <bridge-image>
# isaac drive modes through stock pieces only: ROS std_msgs/Float64 ->
# ros_gz_bridge -> gz.msgs.Double -> one Gazebo controller system per mode on
# the pendulum hinge (gravity off so the hinge is at rest until commanded).
set -uo pipefail
sim_image=$1 bridge_image=$2
for spec in position:/pendulum/hinge/cmd:0.5 velocity:/pendulum/hinge/cmd:1.0 \
            velocity_force:/pendulum/hinge/cmd:1.0 effort:/model/pendulum/joint/hinge/cmd_force:2.0; do
  IFS=: read -r mode topic value <<<"$spec"
  part="r19-claude-mode-$mode-$$" dom=$((RANDOM % 100 + 1))
  work="$HOME/r19-eval-claude/mode-$mode-$$"; mkdir -p "$work"
  cp "$HOME/r19-eval-claude/pendulum_$mode.sdf" "$work/world.sdf"
  cat > "$work/bridge.yaml" <<YAML
- {ros_topic_name: /hinge_cmd, gz_topic_name: $topic, ros_type_name: std_msgs/msg/Float64, gz_type_name: gz.msgs.Double, direction: ROS_TO_GZ}
- {ros_topic_name: /joint_states, gz_topic_name: /world/pendulum/model/pendulum/joint_state, ros_type_name: sensor_msgs/msg/JointState, gz_type_name: gz.msgs.Model, direction: GZ_TO_ROS}
YAML
  sim="$part-sim" bridge="$part-bridge"
  docker run -d --init --network host --label owner=claude-r19-eval --name "$sim" -e "GZ_PARTITION=$part" \
    -e GZ_WORLD=/w/world.sdf -e GZ_RUN=1 -v "$work:/w:ro" "$sim_image" gz-up headless >/dev/null
  docker run -d --init --network host --ipc host --label owner=claude-r19-eval --name "$bridge" \
    -e "GZ_PARTITION=$part" -e "ROS_DOMAIN_ID=$dom" -v "$work:/w:ro" "$bridge_image" \
    bash -c 'source /opt/ros/jazzy/setup.bash; exec ros2 run ros_gz_bridge parameter_bridge --ros-args -p config_file:=/w/bridge.yaml' >/dev/null
  r() { docker run --rm --network host --ipc host --label owner=claude-r19-eval -e "GZ_PARTITION=$part" -e "ROS_DOMAIN_ID=$dom" \
    "$bridge_image" bash -c "source /opt/ros/jazzy/setup.bash; $1"; }
  sleep 6
  st() { r 'timeout 20 ros2 topic echo /joint_states sensor_msgs/msg/JointState --once' | python3 -c '
import sys, yaml
m = yaml.safe_load(sys.stdin.read().split("---")[0]); i = m["name"].index("hinge")
print("pos=%+.4f rad vel=%+.4f rad/s" % (m["position"][i], m["velocity"][i]))'; }
  echo "== $mode ($topic <- $value): before $(st)"
  r "timeout 6 ros2 topic pub /hinge_cmd std_msgs/msg/Float64 '{data: $value}' -r 10 --times 30 >/dev/null"
  echo "== $mode ($topic <- $value): after 3 s of commands $(st)"
  docker rm -f "$sim" "$bridge" >/dev/null 2>&1; rm -rf "$work"
done
