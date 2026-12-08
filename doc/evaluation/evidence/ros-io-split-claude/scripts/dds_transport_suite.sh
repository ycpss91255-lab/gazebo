#!/usr/bin/env bash
# Usage: dds_transport_suite.sh <ros-image> <profile-xml>
# Two ROS 2 Jazzy containers on --network host WITHOUT --ipc host: one
# publishes std_msgs/String at 10 Hz, the other echoes for 10 s. Run once
# with the default Fast DDS transports (UDP + SHM) and once with
# isaac_ros_io's seed/config/fastdds.xml (UDPv4 only, builtin transports
# off) via FASTRTPS_DEFAULT_PROFILES_FILE. Counts messages received.
set -uo pipefail
image=$1 xml=$2
for round in 1 2; do for mode in default udpv4-profile shm-ipc-host; do
  dom=$((RANDOM % 100 + 1)) pub="r19-claude-dds-pub-$$" env=() ipc=()
  if [[ $mode == udpv4-profile ]]; then env=(-e FASTRTPS_DEFAULT_PROFILES_FILE=/fastdds.xml); fi
  if [[ $mode == shm-ipc-host ]]; then ipc=(--ipc host); fi
  docker run -d --rm --network host "${ipc[@]}" --label owner=claude-r19-eval --name "$pub" \
    -e "ROS_DOMAIN_ID=$dom" "${env[@]}" -v "$xml:/fastdds.xml:ro" "$image" \
    bash -c 'source /opt/ros/jazzy/setup.bash; exec ros2 topic pub -r 10 /r19 std_msgs/msg/String "{data: hi}"' >/dev/null
  sleep 4
  n=$(docker run --rm --network host "${ipc[@]}" --label owner=claude-r19-eval \
    -e "ROS_DOMAIN_ID=$dom" "${env[@]}" -v "$xml:/fastdds.xml:ro" "$image" \
    bash -c 'source /opt/ros/jazzy/setup.bash; ros2 topic list --no-daemon --spin-time 3 | grep -c "^/r19$" | sed "s/^/discovered=/";
             timeout 10 ros2 topic echo /r19 std_msgs/msg/String --field data 2>/dev/null | grep -c "^hi$" | sed "s/^/received=/"')
  docker rm -f "$pub" >/dev/null 2>&1
  echo "round=$round mode=$mode ipc_host=$(( ${#ipc[@]} > 0 )) $(echo $n | tr '\n' ' ')"
done; done
