# 0003 · Gazebo driver and Python output

The driver does not depend on the `gz.sim8` or `gz.transport13` Python
modules, which the original Jazzy vendor image lacked. The driver launches `gz-up` as a child in its own process group.
The Gazebo CLI provides world readiness and control services. Per-topic
CLI subscriptions deliver protobuf JSON through pipes. The reader keeps
the latest packet and converts it to NumPy only when the driver requests
that kind, avoiding runtime C++ build dependencies.

`GZ_OUTPUT_MODE` supports `python`. Set `GZ_IO_PLUGIN` to wire external IO
before unpause. The reference plugin publishes a `ros_gz_bridge`
configuration for discovered sensor topics and command endpoints through
the I/O directory, and a separate Jazzy sidecar runs the bridge. ROS stays
out of the simulator image and the Python process. The retired
`GZ_BRIDGE_CONFIG` setting stops the run with an error.

The Harmonic `gz-launch 7` WebSocket server builds its text schema using
message descriptors. The file-level `PixelFormatType` enum lives outside
the Image message, and a viewer loading a CameraSensor references it when
it decodes the scene. The image builds a small compatibility library against
its own Protobuf headers. Only `gz launch` preloads it, and it appends the
official enum descriptor to the Image message schema. The binary protocol
and Gazebo Transport subscriptions use the original message descriptors.
