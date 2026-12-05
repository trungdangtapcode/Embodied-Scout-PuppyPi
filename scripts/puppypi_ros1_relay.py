"""ROS 1 transport adapter for the installed Hiwonder PuppyPi driver.

Deploy alongside puppypi_edge_relay.py inside the existing Noetic environment.
This calls the vendor's ROS topics; it does not implement a gait or servo model.
"""

from __future__ import annotations

import argparse
import faulthandler
import json
import math
import signal
import subprocess
import threading
import time

from puppypi_edge_relay import CommissioningBurstExpired, EdgeRelayServer

WONDERPI_NORMAL = "ros1_wonderpi_normal_v1"
AUTOGAIT_TOPIC = "/puppy_control/velocity/autogait"


class Ros1Controller:
    """Validate manual commands, then publish the installed vendor message types."""

    def __init__(self, velocity_type, pose_type, velocity, velocity_move, pose,
                 *, allow_motion=False, max_forward=2.0, max_yaw=0.1,
                 max_burst_s=1.0, clock=time.monotonic, autogait=None):
        valid_burst = autogait is not None if max_burst_s is None else 0 < max_burst_s <= 5
        if not (0 < max_forward <= (16 if autogait is not None else 14)
                and 0 <= max_yaw <= math.radians(30) and valid_burst):
            raise ValueError("Invalid physical commissioning limits")
        self.velocity_type, self.pose_type = velocity_type, pose_type
        self.velocity, self.velocity_move, self.pose = velocity, velocity_move, pose
        self.autogait = autogait
        self.allow_motion = allow_motion
        self.max_forward, self.max_yaw = max_forward, max_yaw
        self.max_burst_s, self.clock = max_burst_s, clock
        self.burst_started = None

    @staticmethod
    def _numbers(fields, expected):
        if not isinstance(fields, dict) or set(fields) != set(expected):
            raise ValueError("Unexpected vendor message fields")
        if any(type(v) not in (int, float) or not math.isfinite(v)
               for v in fields.values()):
            raise ValueError("Nonfinite or nonnumeric vendor message")

    def halt(self):
        self.burst_started = None
        stop_publishers = ((self.autogait,) if self.autogait is not None
                           else (self.velocity, self.velocity_move))
        for publisher in stop_publishers:
            publisher.publish(self.velocity_type(x=0., y=0., yaw_rate=0.))
        print(json.dumps({"event": "zero_published", "monotonic": self.clock()}), flush=True)

    def apply(self, payload):
        velocity = payload["velocity_fields"]
        self._numbers(velocity, {"x", "y", "yaw_rate"})
        topic = payload["velocity_topic"]
        valid_topics = {AUTOGAIT_TOPIC} if self.autogait is not None else {
            "/puppy_control/velocity", "/puppy_control/velocity_move"
        }
        if topic not in valid_topics:
            raise ValueError("Unsupported velocity topic")
        if not any(velocity.values()):
            if self.autogait is not None and self.autogait.get_num_connections() < 1:
                raise ValueError("Installed autogait controller is not connected")
            self.halt()
            return
        if not self.allow_motion:
            raise ValueError("Physical motion disabled")
        if (abs(velocity["x"]) > self.max_forward or velocity["y"] != 0
                or abs(velocity["yaw_rate"]) > self.max_yaw):
            raise ValueError("Command exceeds physical commissioning limits")
        if payload.get("gait_fields") is not None:
            raise ValueError("Commissioning preserves the existing vendor gait")
        if self.autogait is not None:
            if self.autogait.get_num_connections() < 1:
                raise ValueError("Installed autogait controller is not connected")
            now = self._admit_motion()
            self.autogait.publish(self.velocity_type(**velocity))
            print(json.dumps({"event": "command_published", "monotonic": now,
                              "topic": topic, "velocity": velocity}), flush=True)
            return
        pose = dict(payload["pose_fields"])
        self._numbers(pose, {"roll", "pitch", "yaw", "height", "x_shift",
                             "stance_x", "stance_y", "run_time"})
        if (payload["pose_topic"] != "/puppy_control/pose"
                or abs(pose["roll"]) > math.radians(31)
                or abs(pose["pitch"]) > math.radians(31) or pose["yaw"] != 0
                or not -15 <= pose["height"] <= -5
                or abs(pose["x_shift"]) > 10
                or abs(pose["stance_x"]) > 5 or abs(pose["stance_y"]) > 5):
            raise ValueError("Pose rejected by the verified vendor contract")
        selected = self.velocity_move if topic.endswith("velocity_move") else self.velocity
        if selected.get_num_connections() < 1 or self.pose.get_num_connections() < 1:
            raise ValueError("Installed vendor controller is not connected")
        now = self._admit_motion()
        # The actual ROS 1 PoseFun calls move_stop whenever run_time != 0.
        # Continuous manual control must use its original run_time=0 mode.
        pose["run_time"] = 0
        self.pose.publish(self.pose_type(**pose))
        selected.publish(self.velocity_type(**velocity))
        print(json.dumps({"event": "command_published", "monotonic": now,
                          "velocity": velocity, "pose_run_time": 0}), flush=True)

    def _admit_motion(self):
        now = self.clock()
        if self.max_burst_s is None:
            return now
        if self.burst_started is None:
            self.burst_started = now
        if now - self.burst_started >= self.max_burst_s:
            raise CommissioningBurstExpired("Commissioning burst expired; release and rearm")
        return now


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--image-topic", default="/usb_cam/image_raw")
    parser.add_argument("--allow-motion", action="store_true")
    parser.add_argument("--robot-id", help="Stable deployed kit identity for Fleet")
    parser.add_argument("--wonderpi-normal", action="store_true",
                        help="Select the Hiwonder autogait interface; with motion enabled, stand at startup")
    parser.add_argument("--max-forward-cm-s", type=float)
    parser.add_argument("--max-yaw-rad-s", type=float)
    policy = parser.add_mutually_exclusive_group()
    policy.add_argument("--max-burst-s", type=float, default=1.)
    policy.add_argument("--continuous-drive", action="store_true",
                        help="Enable hold-to-drive on the loopback WonderPi Normal relay")
    parser.add_argument("--jpeg-quality", type=int, default=70)
    args = parser.parse_args()
    if args.robot_id is not None:
        import re

        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", args.robot_id):
            parser.error("Invalid Fleet robot ID")
    if args.continuous_drive and (not args.wonderpi_normal or args.host != "127.0.0.1"):
        parser.error("--continuous-drive requires --wonderpi-normal and a loopback relay")
    if args.max_forward_cm_s is None:
        args.max_forward_cm_s = 16.0 if args.wonderpi_normal else 2.0
    if args.max_yaw_rad_s is None:
        args.max_yaw_rad_s = 0.52 if args.wonderpi_normal else 0.1
    if not 1 <= args.jpeg_quality <= 100:
        parser.error("JPEG quality must be between 1 and 100")

    import cv2
    cv2.setNumThreads(1)
    # An owned-process diagnostic signal dumps real thread stacks without motion.
    faulthandler.register(signal.SIGUSR1, all_threads=True)

    import rospy
    from cv_bridge import CvBridge
    from puppy_control.msg import Pose, Velocity
    from sensor_msgs.msg import Image

    rospy.init_node("scout_ros1_edge_relay", disable_signals=False)
    bridge = CvBridge()
    lock = threading.Lock()
    latest = {"image": None, "sequence": 0, "source_age": None, "receipt": 0.}
    if args.wonderpi_normal:
        autogait = rospy.Publisher(AUTOGAIT_TOPIC, Velocity, queue_size=1)
        velocity = velocity_move = pose = None
    else:
        autogait = None
        velocity = rospy.Publisher("/puppy_control/velocity", Velocity, queue_size=1)
        velocity_move = rospy.Publisher("/puppy_control/velocity_move", Velocity, queue_size=1)
        pose = rospy.Publisher("/puppy_control/pose", Pose, queue_size=1)
    max_burst_s = None if args.continuous_drive else args.max_burst_s
    controller = Ros1Controller(Velocity, Pose, velocity, velocity_move, pose,
        allow_motion=args.allow_motion, max_forward=args.max_forward_cm_s,
        max_yaw=args.max_yaw_rad_s, max_burst_s=max_burst_s, autogait=autogait)
    if args.wonderpi_normal and args.allow_motion:
        import rosgraph

        subscribers = dict(rosgraph.Master(rospy.get_name()).getSystemState()[1])
        if "/puppy_control" not in subscribers.get(AUTOGAIT_TOPIC, ()):
            raise RuntimeError("The installed /puppy_control node does not subscribe to autogait")
        # The original service moves the robot into Stand. Complete it before
        # opening the motion listener, outside the per-command ACK deadline.
        subprocess.run(["rosservice", "call", "/puppy_control/go_home"],
                       check=True, timeout=5)
        until = time.monotonic() + 2
        while autogait.get_num_connections() < 1:
            if rospy.is_shutdown() or time.monotonic() >= until:
                raise RuntimeError("Installed autogait controller is not connected")
            time.sleep(.05)

    def receive(message):
        image = bridge.imgmsg_to_cv2(message, desired_encoding="bgr8")
        stamp = message.header.stamp.to_sec()
        age = rospy.Time.now().to_sec() - stamp
        with lock:
            latest.update(image=image, sequence=latest["sequence"] + 1,
                source_age=age if stamp > 0 and 0 <= age < 86400 else None,
                receipt=time.monotonic())

    def bundle():
        with lock:
            age = latest["source_age"]
            return (None if latest["image"] is None else latest["image"].copy(), {
                "sequence": latest["sequence"], "freshness_verified": age is not None,
                "age_s": None if age is None else age + time.monotonic() - latest["receipt"],
                "timestamp_basis": "ros_header_age_and_relay_monotonic",
                "ros_version": 1, "driver": "installed_hiwonder_puppy_control",
                "control_profile": WONDERPI_NORMAL if args.wonderpi_normal else "ros1_commissioning_v1",
                "motion_enabled": args.allow_motion,
                "max_forward_cm_s": args.max_forward_cm_s,
                "max_yaw_rad_s": args.max_yaw_rad_s,
                "max_burst_s": max_burst_s,
                "continuous_drive": args.continuous_drive,
                "opencv_threads": cv2.getNumThreads(),
            })

    subscriber = rospy.Subscriber(args.image_topic, Image, receive,
                                  queue_size=1, buff_size=4 * 1024 * 1024)
    server = EdgeRelayServer(lambda: bundle()[0], controller.apply, controller.halt,
        host=args.host, port=args.port, jpeg_quality=args.jpeg_quality,
        get_frame_bundle_fn=bundle, keep_idle_connections=True,
        retire_expired_motion=args.continuous_drive, robot_id=args.robot_id)
    server.start()
    print(json.dumps({"event": "relay_started", "port": server.bound_port,
                      "robot_id": args.robot_id,
                      "ros_version": 1, "motion_enabled": args.allow_motion,
                      "control_profile": WONDERPI_NORMAL if args.wonderpi_normal else "ros1_commissioning_v1",
                      "continuous_drive": args.continuous_drive,
                      "watchdog_s": server.watchdog_timeout_s}), flush=True)
    try:
        rospy.spin()
    finally:
        # Independent zero publications precede transport shutdown.
        controller.halt()
        server.stop()
        subscriber.unregister()


if __name__ == "__main__":
    main()
