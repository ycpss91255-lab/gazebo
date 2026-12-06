# shellcheck shell=bash
# Source ROS 2 (and with it the vendored Gazebo Harmonic `gz` CLI + libs)
# for every interactive shell.
if [[ -n "${ROS_DISTRO:-}" && -r "/opt/ros/${ROS_DISTRO}/setup.bash" ]]; then
  # shellcheck disable=SC1090
  source "/opt/ros/${ROS_DISTRO}/setup.bash"
fi
if [[ -r "${HOME}/work/install/setup.bash" ]]; then
  # shellcheck disable=SC1091
  source "${HOME}/work/install/setup.bash"
fi
