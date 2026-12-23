#!/usr/bin/env bash
gazebo_check_io_selection() {
  if [[ -n "${GZ_BRIDGE_CONFIG:-}" || "${GZ_IO_PLUGIN:-}" == gz_devkit.ros_bridge:setup ]]; then
    echo 'GZ_BRIDGE_CONFIG and the bundled GZ_IO_PLUGIN are retired. Use gazebo_ros_io with its sidecar.' >&2
    return 2
  fi
}

gazebo_require_network_identity() {
  gazebo_check_io_selection || return 2
  if [[ ! "${ROS_DOMAIN_ID:-}" =~ ^(0|[1-9][0-9]{0,2})$ ]] || (( ROS_DOMAIN_ID > 232 )); then
    printf '[gazebo] ERROR: set ROS_DOMAIN_ID (0–232) in .env.local and recreate the container.\n' >&2
    return 1
  fi
  local partition="${GZ_PARTITION:-}"
  if [[ -z "${partition}" || "${partition}" == / || "${partition}" == *[[:space:]~@]* ||
        "${partition}" == *//* || "${partition}" == *:=* || ${#partition} -gt 65535 ]]; then
    printf '[gazebo] ERROR: set a valid GZ_PARTITION in .env.local and recreate the container.\n' >&2
    return 1
  fi
  case "${ROS_AUTOMATIC_DISCOVERY_RANGE:-}" in
    LOCALHOST|SUBNET|OFF|SYSTEM_DEFAULT) ;;
    *)
      printf '[gazebo] ERROR: set ROS_AUTOMATIC_DISCOVERY_RANGE in .env.local and recreate the container.\n' >&2
      return 1
      ;;
  esac
}
