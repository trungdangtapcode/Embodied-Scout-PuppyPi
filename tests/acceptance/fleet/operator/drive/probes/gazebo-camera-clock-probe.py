"""Collect capture timing from Gazebo's clock topic without copying image pixels."""

import argparse
import json
import select
import sys
import time

import rospy
from std_msgs.msg import String


def observe(message):
    received = time.time_ns()
    sample = json.loads(message.data)
    sample["received_unix_ns"] = received
    print(json.dumps(sample), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=40)
    args = parser.parse_args(rospy.myargv()[1:])
    if not 0 < args.duration <= 420:
        parser.error("The camera clock probe duration must be within (0, 420] seconds.")
    rospy.init_node("scout_acceptance_camera_clock", anonymous=True)
    subscription = rospy.Subscriber("/puppypi/rgb/capture_clock", String, observe, queue_size=32)
    try:
        select.select([sys.stdin], [], [], args.duration)
    finally:
        subscription.unregister()


if __name__ == "__main__":
    main()
