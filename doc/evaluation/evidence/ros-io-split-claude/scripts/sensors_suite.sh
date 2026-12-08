#!/usr/bin/env bash
# Usage: sensors_suite.sh <sim-image> <bridge-image>
# ROS-free sim runs sensors.sdf (planar_lidar.sdf + an IMU box on a ground
# plane); ros_gz_bridge in a separate Jazzy container bridges LaserScan,
# PointCloud2, IMU and /clock. Reports content and rates seen on the ROS side.
set -uo pipefail
sim_image=$1 bridge_image=$2
part="r19-claude-sensors-$$" dom=$((RANDOM % 100 + 1))
work="$HOME/r19-eval-claude/sensors-$$"; mkdir -p "$work"
cp "$HOME/r19-eval-claude/sensors.sdf" "$work/world.sdf"
cat > "$work/bridge.yaml" <<'YAML'
- {ros_topic_name: /scan, gz_topic_name: /planar_lidar/scan, ros_type_name: sensor_msgs/msg/LaserScan, gz_type_name: gz.msgs.LaserScan, direction: GZ_TO_ROS}
- {ros_topic_name: /points, gz_topic_name: /planar_lidar/scan/points, ros_type_name: sensor_msgs/msg/PointCloud2, gz_type_name: gz.msgs.PointCloudPacked, direction: GZ_TO_ROS}
- {ros_topic_name: /imu, gz_topic_name: /imu_box/imu, ros_type_name: sensor_msgs/msg/Imu, gz_type_name: gz.msgs.IMU, direction: GZ_TO_ROS}
- {ros_topic_name: /clock, gz_topic_name: /clock, ros_type_name: rosgraph_msgs/msg/Clock, gz_type_name: gz.msgs.Clock, direction: GZ_TO_ROS}
YAML
sim="$part-sim" bridge="$part-bridge"
trap 'docker rm -f "$sim" "$bridge" >/dev/null 2>&1; rm -rf "$work"' EXIT
docker run -d --init --network host --label owner=claude-r19-eval --name "$sim" -e "GZ_PARTITION=$part" \
  -e GZ_WORLD=/w/world.sdf -e GZ_RUN=1 -e GZ_SIM_EXTRA_ARGS=--headless-rendering -v "$work:/w:ro" "$sim_image" gz-up headless >/dev/null
docker run -d --init --network host --ipc host --label owner=claude-r19-eval --name "$bridge" \
  -e "GZ_PARTITION=$part" -e "ROS_DOMAIN_ID=$dom" -v "$work:/w:ro" "$bridge_image" \
  bash -c 'source /opt/ros/jazzy/setup.bash; exec ros2 run ros_gz_bridge parameter_bridge --ros-args -p config_file:=/w/bridge.yaml' >/dev/null
r() { docker run --rm --network host --ipc host --label owner=claude-r19-eval -e "GZ_PARTITION=$part" -e "ROS_DOMAIN_ID=$dom" \
  "$bridge_image" bash -c "source /opt/ros/jazzy/setup.bash; $1"; }
sleep 8
echo "== gz topics:"; docker exec "$sim" gz topic -l | grep -E 'scan|imu|clock' | sort
echo "== /scan (wall face at x=1.9 m, beam 16 of 32 is straight ahead)"
r 'timeout 20 ros2 topic echo /scan sensor_msgs/msg/LaserScan --once' | python3 -c '
import sys, yaml
m = yaml.safe_load(sys.stdin.read().split("---")[0])
print("frame_id", m["header"]["frame_id"], "n", len(m["ranges"]), "center ranges", m["ranges"][15], m["ranges"][16])'
echo "== /points"; r 'timeout 20 ros2 topic echo /points sensor_msgs/msg/PointCloud2 --once --no-arr' | grep -E 'frame_id|height|width|point_step|name:' | head -8
echo "== /imu (box at rest on the ground)"
r 'timeout 20 ros2 topic echo /imu sensor_msgs/msg/Imu --once --field linear_acceleration'
for t in /scan /imu /clock; do
  echo "== rate $t (wall time; set by the sim: scan 10 Hz, imu 100 Hz)"
  r "PYTHONUNBUFFERED=1 timeout 12 ros2 topic hz $t --window 2000" 2>&1 | grep 'average rate' | tail -1
done
for t in /scan:sensor_msgs/msg/LaserScan /imu:sensor_msgs/msg/Imu; do
  echo "== header-stamp rate ${t%%:*} (sim time, 8 s window)"
  r "timeout 8 ros2 topic echo ${t%%:*} ${t#*:} --field header.stamp" 2>/dev/null | python3 "$HOME/r19-eval-claude/stamp_rate.py"
done
echo "== real-time factor"; docker exec "$sim" bash -c 'gz topic -e -t /stats -n 1' | grep -E 'real_time_factor'
