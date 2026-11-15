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
import threading
import time

from puppypi_edge_relay import EdgeRelayServer


class Ros1Controller:
    """Validate manual commands, then publish the installed vendor message types."""

    def __init__(self, velocity_type, pose_type, velocity, velocity_move, pose,
                 *, allow_motion=False, max_forward=2.0, max_yaw=0.1,
                 max_burst_s=1.0, clock=time.monotonic):
        if not (0 < max_forward <= 14 and 0 <= max_yaw <= math.radians(30)
                and 0 < max_burst_s <= 5):
            raise ValueError("Invalid physical commissioning limits")
        self.velocity_type, self.pose_type = velocity_type, pose_type
        self.velocity, self.velocity_move, self.pose = velocity, velocity_move, pose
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
        self.velocity.publish(self.velocity_type(x=0., y=0., yaw_rate=0.))
        self.velocity_move.publish(self.velocity_type(x=0., y=0., yaw_rate=0.))
        print(json.dumps({"event": "zero_published", "monotonic": self.clock()}), flush=True)

    def apply(self, payload):
        velocity = payload["velocity_fields"]
        self._numbers(velocity, {"x", "y", "yaw_rate"})
        if payload["velocity_topic"] not in {
            "/puppy_control/velocity", "/puppy_control/velocity_move"
        }:
            raise ValueError("Unsupported velocity topic")
        if not any(velocity.values()):
            self.halt()
            return
        if not self.allow_motion:
            raise ValueError("Physical motion disabled")
        if (abs(velocity["x"]) > self.max_forward or velocity["y"] != 0
                or abs(velocity["yaw_rate"]) > self.max_yaw):
            raise ValueError("Command exceeds physical commissioning limits")
        if payload.get("gait_fields") is not None:
            raise ValueError("Commissioning preserves the existing vendor gait")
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
        selected = self.velocity_move if payload["velocity_topic"].endswith("velocity_move") else self.velocity
        if selected.get_num_connections() < 1 or self.pose.get_num_connections() < 1:
            raise ValueError("Installed vendor controller is not connected")
        now = self.clock()
        if self.burst_started is None:
            self.burst_started = now
        if now - self.burst_started >= self.max_burst_s:
            raise ValueError("Commissioning burst expired; release and rearm")
        # The actual ROS 1 PoseFun calls move_stop whenever run_time != 0.
        # Continuous manual control must use its original run_time=0 mode.
        pose["run_time"] = 0
        self.pose.publish(self.pose_type(**pose))
        selected.publish(self.velocity_type(**velocity))
        print(json.dumps({"event": "command_published", "monotonic": now,
                          "velocity": velocity, "pose_run_time": 0}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--image-topic", default="/usb_cam/image_raw")
    parser.add_argument("--allow-motion", action="store_true")
    parser.add_argument("--max-forward-cm-s", type=float, default=2.)
    parser.add_argument("--max-yaw-rad-s", type=float, default=.1)
    parser.add_argument("--max-burst-s", type=float, default=1.)
    parser.add_argument("--jpeg-quality", type=int, default=70)
    args = parser.parse_args()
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
    velocity = rospy.Publisher("/puppy_control/velocity", Velocity, queue_size=1)
    velocity_move = rospy.Publisher("/puppy_control/velocity_move", Velocity, queue_size=1)
    pose = rospy.Publisher("/puppy_control/pose", Pose, queue_size=1)
    controller = Ros1Controller(Velocity, Pose, velocity, velocity_move, pose,
        allow_motion=args.allow_motion, max_forward=args.max_forward_cm_s,
        max_yaw=args.max_yaw_rad_s, max_burst_s=args.max_burst_s)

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
                "control_profile": "ros1_commissioning_v1",
                "motion_enabled": args.allow_motion,
                "max_forward_cm_s": args.max_forward_cm_s,
                "max_yaw_rad_s": args.max_yaw_rad_s,
                "max_burst_s": args.max_burst_s,
                "opencv_threads": cv2.getNumThreads(),
            })

    subscriber = rospy.Subscriber(args.image_topic, Image, receive,
                                  queue_size=1, buff_size=4 * 1024 * 1024)
    server = EdgeRelayServer(lambda: bundle()[0], controller.apply, controller.halt,
        host=args.host, port=args.port, jpeg_quality=args.jpeg_quality,
        get_frame_bundle_fn=bundle, keep_idle_connections=True)
    server.start()
    print(json.dumps({"event": "relay_started", "port": server.bound_port,
                      "ros_version": 1, "motion_enabled": args.allow_motion,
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
