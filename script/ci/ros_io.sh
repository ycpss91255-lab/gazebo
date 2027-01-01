source script/network_identity.sh
gazebo_check_io_selection || return 2
if [[ -n ${GZ_BRIDGE_IMAGE:-} || -n ${GZ_ROS_EXAMPLE_IMAGE:-} ]]; then
  echo 'Legacy ROS image overrides are retired. Use the pinned gazebo_ros_io images.' >&2
  return 2
fi
ROS_LAYER_IMAGE=ghcr.io/ycpss91255-lab/gazebo_ros_io:v0.1.0-rc3@sha256:b339868f6cb2c46bd73acd16f133d98efbd31e1ddfbf29b6221c507d0b34403c
ROS_SIDECAR_IMAGE=ghcr.io/ycpss91255-lab/gazebo_ros_io-sidecar:v0.1.0-rc3@sha256:8c18e77fa467f5ed3f830093012e983a498dde2358421dfdc0114e4660b58d35
