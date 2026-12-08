import math
import time

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import CameraInfo, Image, Imu, JointState, LaserScan, PointCloud2
from tf2_msgs.msg import TFMessage


def stamp(msg):
    return msg.sec * 10**9 + msg.nanosec


rclpy.init()
node = rclpy.create_node("r19_bridge_probe")
observed = {}
summaries = {
    "/clock": (Clock, lambda m: stamp(m.clock)),
    "/joint_states": (JointState, lambda m: (list(m.name), stamp(m.header.stamp))),
    "/camera": (Image, lambda m: (m.width, m.height, m.encoding, len(m.data))),
    "/camera_info": (CameraInfo, lambda m: (m.width, m.height, m.k[0])),
    "/scan": (LaserScan, lambda m: len(m.ranges)),
    "/points": (PointCloud2, lambda m: (m.width, m.height, len(m.data))),
    "/imu": (Imu, lambda m: round(m.linear_acceleration.z, 3)),
    "/odom": (Odometry, lambda m: (m.pose.pose.position.x, m.pose.pose.position.y)),
    "/tf": (TFMessage, lambda m: [(x.header.frame_id, x.child_frame_id) for x in m.transforms]),
}
subscriptions = [
    node.create_subscription(kind, topic, lambda msg, t=topic, f=summary: observed.update({t: f(msg)}),
                             qos_profile_sensor_data)
    for topic, (kind, summary) in summaries.items()
]
velocity = node.create_publisher(Twist, "/cmd_vel", 10)
joint = node.create_publisher(JointState, "/joint_command", 10)
cmd = Twist()
cmd.linear.x = 0.3
target = JointState(name=["left_wheel_joint"], velocity=[5.0])
target.header.frame_id = "r19_velocity_only"
start_pose = None
deadline = time.monotonic() + 28
while time.monotonic() < deadline:
    if "/odom" in observed and velocity.get_subscription_count():
        if start_pose is None:
            start_pose = observed["/odom"]
        velocity.publish(cmd)
    if joint.get_subscription_count():
        joint.publish(target)
    rclpy.spin_once(node, timeout_sec=0.1)
    if observed.keys() == summaries.keys() and start_pose is not None:
        if math.dist(start_pose, observed["/odom"]) > 0.05:
            break
for topic in summaries:
    print(f"{topic}: {observed.get(topic, 'TIMEOUT')}", flush=True)
assert observed.keys() == summaries.keys()
assert observed["/clock"] > 0 and observed["/joint_states"][1] > 0
assert len(observed["/joint_states"][0]) == 2
assert observed["/camera"][:2] == observed["/camera_info"][:2] == (640, 480)
assert observed["/scan"] == 360 and observed["/points"][2] > 0 and observed["/tf"]
assert start_pose is not None
distance = math.dist(start_pose, observed["/odom"])
print(f"Warehouse robot odometry displacement after ROS Twist: {distance:.3f} m")
assert distance > 0.05
node.destroy_node()
rclpy.shutdown()
