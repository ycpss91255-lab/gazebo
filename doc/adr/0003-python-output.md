# 0003 · Gazebo driver and Python output

The Jazzy vendor stream image has no `gz.sim8` or `gz.transport13` Python
module. The driver launches `gz-up` as a child in its own process group.
The Gazebo CLI provides world readiness and control services. Per-topic
CLI subscriptions deliver protobuf JSON through pipes. The reader keeps
the latest packet and converts it to NumPy only when the driver requests
that kind, avoiding runtime C++ build dependencies.

`GZ_OUTPUT_MODE` supports `python`. Set `GZ_IO_PLUGIN` to wire external IO
before unpause. The reference plugin starts `ros_gz_bridge` using discovered
sensor topics and command endpoints. For Gazebo-only callbacks, ROS stays
out of the Python process. If the plugin is absent, an explicit
`GZ_BRIDGE_CONFIG` supplies the bridge configuration.
