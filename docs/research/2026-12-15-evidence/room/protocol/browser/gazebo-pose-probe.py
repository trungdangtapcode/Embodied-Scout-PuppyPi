"""Collect bounded, read-only Gazebo pose samples inside the test container."""

from collections import deque
import json
from pathlib import Path
import select
import sys
from threading import Lock
import time

from control_msgs.msg import JointControllerState
from gazebo_msgs.msg import LinkStates, ModelStates
import rospy
from sensor_msgs.msg import JointState

from puppypi_sim.motion_observer import MotionObserver


class ControllerStateProbe:
    def __init__(self):
        self.lock = Lock()
        self.pending = deque(maxlen=512)
        self.discarded = 0
        layout = rospy.get_param("/puppy")
        self.subscriptions = [
            rospy.Subscriber(f"/puppy/{name}/state", JointControllerState, self.observe,
                             callback_args=config["joint"], queue_size=10)
            for name, config in layout.items()
            if isinstance(config, dict) and config.get("type") == "effort_controllers/JointPositionController"
        ]
        if len(self.subscriptions) != 8:
            raise RuntimeError("Expected the eight Gazebo effort position controllers")

    def observe(self, message, joint):
        record = {"joint": joint, "received_unix_ns": time.time_ns(),
                  "sim_stamp_ns": message.header.stamp.to_nsec(), "target_rad": message.set_point,
                  "position_rad": message.process_value, "velocity_rad_s": message.process_value_dot,
                  "effort_request_nm": message.command}
        with self.lock:
            if len(self.pending) == self.pending.maxlen:
                self.discarded += 1
            self.pending.append(record)

    def drain(self):
        with self.lock:
            return {"states": [self.pending.popleft() for _ in range(len(self.pending))],
                    "discarded": self.discarded}


class FootKinematicsProbe:
    def __init__(self, model):
        self.links = {f"{model}::{leg}_link2" for leg in ("rf", "lf", "rb", "lb")}
        self.lock = Lock()
        self.pending = deque(maxlen=16)
        self.discarded = 0
        self.last_bucket = None
        self.subscription = rospy.Subscriber("/gazebo/link_states", LinkStates, self.observe, queue_size=1)

    def observe(self, message):
        bucket = time.monotonic_ns() // 10_000_000
        if bucket == self.last_bucket:
            return
        self.last_bucket = bucket
        stamp = time.time_ns()
        links = {
            name: {"origin_world_m": vector(pose.position),
                   "linear_world_m_s": vector(twist.linear),
                   "angular_world_rad_s": vector(twist.angular)}
            for name, pose, twist in zip(message.name, message.pose, message.twist)
            if name in self.links
        }
        if links.keys() != self.links:
            return
        record = {"received_unix_ns": stamp, "links": links}
        with self.lock:
            if len(self.pending) == self.pending.maxlen:
                self.discarded += 1
            self.pending.append(record)

    def drain(self):
        with self.lock:
            return {"states": [self.pending.popleft() for _ in range(len(self.pending))],
                    "discarded": self.discarded}


def vector(value):
    return [value.x, value.y, value.z]


def main():
    profile = json.loads(Path("/session/profile.json").read_text())
    rospy.init_node("scout_acceptance_pose", anonymous=True)
    observer = MotionObserver(profile["diagnostic_model_name"])
    joints = None
    controllers = ControllerStateProbe() if "--controllers" in sys.argv[1:] else None
    feet = FootKinematicsProbe(profile["diagnostic_model_name"]) if "--foot-kinematics" in sys.argv[1:] else None

    def observe_joints(message):
        nonlocal joints
        joints = {
            "received_unix_ns": time.time_ns(),
            "sim_stamp_ns": message.header.stamp.to_nsec(),
            "positions_rad": dict(zip(message.name, message.position)),
        }

    subscriptions = [
        rospy.Subscriber("/gazebo/model_states", ModelStates, observer.update, queue_size=1),
        rospy.Subscriber("/puppy/joint_states", JointState, observe_joints, queue_size=1),
    ]
    if controllers:
        subscriptions.extend(controllers.subscriptions)
    if feet:
        subscriptions.append(feet.subscription)
    deadline = time.monotonic() + 120
    latest = None
    try:
        while time.monotonic() < deadline and not rospy.is_shutdown():
            if select.select([sys.stdin], [], [], 0.02)[0]:
                break
            sample = observer.snapshot()
            if sample and sample["received_unix_ns"] != latest:
                latest = sample["received_unix_ns"]
                sample["joint_feedback"] = joints
                if controllers:
                    sample["controller_feedback"] = controllers.drain()
                if feet:
                    sample["foot_kinematics"] = feet.drain()
                print(json.dumps(sample), flush=True)
    finally:
        for subscription in subscriptions:
            subscription.unregister()


if __name__ == "__main__":
    main()
