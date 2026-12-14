#!/usr/bin/python3
"""Kit ball/AprilTag follower using Hiwonder ROS 1 params and re-centering search."""

from __future__ import annotations

import argparse
import math
import signal
import subprocess
import sys
import threading
import time

import cv2
import numpy as np
import rospy
from cv_bridge import CvBridge
from puppy_control.msg import Velocity
from sensor_msgs.msg import Image


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


class KitFollower:
    def __init__(self, target: str) -> None:
        self.target = target
        self.bridge = CvBridge()
        self.lock = threading.Lock()
        self.running = True
        self.last_err_x = 0.0
        self.last_seen_at = 0.0
        self.color_range = None
        self.apriltag_detector = None

        if target == "apriltag":
            from common import apriltag

            self.apriltag_detector = apriltag.Detector(searchpath=apriltag._get_demo_searchpath())
        else:
            ranges = rospy.get_param("/lab_config_manager/color_range_list", {})
            if target not in ranges:
                raise RuntimeError(f"Color {target!r} not found in /lab_config_manager/color_range_list")
            self.color_range = ranges[target]

        self.vel_pub = rospy.Publisher("/puppy_control/velocity/autogait", Velocity, queue_size=1)
        self.sub = rospy.Subscriber("/usb_cam/image_raw", Image, self._on_image, queue_size=1)

    def stop_robot(self) -> None:
        self.vel_pub.publish(Velocity(x=0.0, y=0.0, yaw_rate=0.0))

    def _detect(self, bgr: np.ndarray) -> tuple[float, float] | None:
        h, w = bgr.shape[:2]
        if self.target == "apriltag":
            gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
            detections = self.apriltag_detector.detect(gray)
            if not detections:
                return None
            det = max(detections, key=lambda d: cv2.contourArea(np.array(d.corners, dtype=np.float32)))
            cx = float(det.center[0])
            area = float(cv2.contourArea(np.array(det.corners, dtype=np.float32)))
            size_ratio = math.sqrt(max(0.0, area)) / max(1.0, float(w))
            err_x = (cx - w / 2.0) / (w / 2.0)
            return err_x, size_ratio

        resized = cv2.resize(bgr, (320, 240))
        blurred = cv2.GaussianBlur(resized, (3, 3), 3)
        lab = cv2.cvtColor(blurred, cv2.COLOR_BGR2LAB)
        mask = cv2.inRange(
            lab,
            tuple(self.color_range["min"]),
            tuple(self.color_range["max"]),
        )
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel)
        contours = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[-2]
        valid = [c for c in contours if cv2.contourArea(c) > 120]
        if not valid:
            return None
        largest = max(valid, key=cv2.contourArea)
        (cx, _), radius = cv2.minEnclosingCircle(largest)
        err_x = (float(cx) - 160.0) / 160.0
        size_ratio = float(radius) / 160.0
        return err_x, size_ratio

    def _on_image(self, msg: Image) -> None:
        if not self.running:
            return
        bgr = self.bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8")
        det = self._detect(bgr)
        now = time.monotonic()
        with self.lock:
            if det is not None:
                err_x, size_ratio = det
                self.last_err_x = err_x
                self.last_seen_at = now
                yaw_rate = 0.0 if abs(err_x) < 0.12 else clamp(-err_x * 0.65, -0.45, 0.45)
                vx = 8.0 if size_ratio < 0.14 and abs(err_x) < 0.45 else 0.0
            elif self.last_seen_at > 0 and (now - self.last_seen_at) <= 2.5 and abs(self.last_err_x) > 0.2:
                # Re-center toward the side where the target just exited the frame.
                vx = 0.0
                yaw_rate = 0.38 if self.last_err_x < 0 else -0.38
            else:
                vx = 0.0
                yaw_rate = 0.0
            self.vel_pub.publish(Velocity(x=vx, y=0.0, yaw_rate=yaw_rate))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", required=True, choices=("red", "green", "blue", "apriltag"))
    args = parser.parse_args()

    rospy.init_node("scout_kit_follower", anonymous=True)
    subprocess.run(["rosservice", "call", "/puppy_control/go_home"], check=False, timeout=5)
    follower = KitFollower(args.target)

    def handle_stop(*_):
        follower.running = False
        follower.stop_robot()
        rospy.signal_shutdown("stopped")

    signal.signal(signal.SIGINT, handle_stop)
    signal.signal(signal.SIGTERM, handle_stop)
    rospy.on_shutdown(follower.stop_robot)
    rospy.spin()


if __name__ == "__main__":
    main()
