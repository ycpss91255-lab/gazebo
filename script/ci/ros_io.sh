source script/network_identity.sh
gazebo_check_io_selection || return 2
if [[ -n ${GZ_BRIDGE_IMAGE:-} || -n ${GZ_ROS_EXAMPLE_IMAGE:-} ]]; then
  echo 'Legacy ROS image overrides are retired. Use the pinned gazebo_ros_io images.' >&2
  return 2
fi
ROS_LAYER_IMAGE=ghcr.io/ycpss91255-lab/gazebo_ros_io:v0.1.0-rc2@sha256:8b0216da55c3bd8966ba2e3c76660303b4ec7928a30004a5c12c4c79564dffb2
ROS_SIDECAR_IMAGE=ghcr.io/ycpss91255-lab/gazebo_ros_io-sidecar:v0.1.0-rc2@sha256:862ef93eab1828bdb4c2986dc7725366b1477e5924071ed429e9aa0ce0e1e0a4
