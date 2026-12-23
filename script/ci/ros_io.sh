source script/network_identity.sh
gazebo_check_io_selection || return 2
if [[ -n ${GZ_BRIDGE_IMAGE:-} || -n ${GZ_ROS_EXAMPLE_IMAGE:-} ]]; then
  echo 'Legacy ROS image overrides are retired. Use the pinned gazebo_ros_io images.' >&2
  return 2
fi
ROS_LAYER_IMAGE=ghcr.io/ycpss91255-lab/gazebo_ros_io:v0.1.0-rc1@sha256:a0a5e36c074a128cd6145fa410973126f6805439763f45e3eac75a3c12a768ab
ROS_SIDECAR_IMAGE=ghcr.io/ycpss91255-lab/gazebo_ros_io-sidecar:v0.1.0-rc1@sha256:8254f7d28dece31a955b9b51e5d6c866b2de1a4e285ff11900624a49c4557d85
