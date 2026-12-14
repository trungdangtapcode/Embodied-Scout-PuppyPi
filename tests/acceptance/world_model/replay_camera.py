"""ROS Noetic replay producer. This never publishes a motion command.

The fixture uses recorded pixels. Clock, optical frame, replay rate, fault
injections and CameraInfo publication are diagnostic inputs, not live kit data.
"""

import json
from pathlib import Path
import time

import cv2
from cv_bridge import CvBridge
import rospy
from sensor_msgs.msg import CameraInfo, Image
import yaml


def read_source(name):
    if name == "pi_raw":
        data = yaml.safe_load(Path("/samples/head_camera.yaml").read_text())
        k = data["camera_matrix"]["data"]
        d = data["distortion_coefficients"]["data"]
        paths = [Path("/samples/pi_frame.jpg")]
    else:
        root = Path("/samples") / name
        fx, fy, cx, cy = yaml.safe_load((root / "intr.yaml").read_text())["calibration"]
        k = [fx, 0., cx, 0., fy, cy, 0., 0., 1.]
        d = [0.] * 5
        paths = sorted((root / "images").glob("*.jpg"))
    images = [cv2.imread(str(path), cv2.IMREAD_COLOR) for path in paths]
    if not images or any(img is None for img in images):
        raise RuntimeError(f"Cannot decode {name}")
    return k, d, paths, images


def publish():
    cv2.setNumThreads(1)
    rospy.init_node("world_model_replay")
    bridge = CvBridge()
    rgb = rospy.Publisher("/replay/image_raw", Image, queue_size=1)
    calibration = rospy.Publisher("/replay/camera_info", CameraInfo, queue_size=1)
    request = {}
    index = 0
    while not rospy.is_shutdown():
        current = json.loads(Path("/run-case/request.json").read_text())
        if current != request:
            if current["source"] != request.get("source"):
                k, d, paths, images = read_source(current["source"])
            index = int(current.get("start", 0))
            request = current
            print(json.dumps({"replay": request, "count": len(images)}), flush=True)
        fault = request.get("fault")
        if fault == "offline":
            time.sleep(0.05)
            continue
        image = images[index]
        if fault == "dark":
            image = image * 0
        if fault == "blur":
            image = cv2.GaussianBlur(image, (51, 51), 12)
        message = bridge.cv2_to_imgmsg(image, encoding="bgr8")
        message.header.stamp = rospy.Time.now()
        message.header.frame_id = "replay_optical"
        info = CameraInfo()
        info.header.stamp = message.header.stamp
        info.header.frame_id = message.header.frame_id
        info.height, info.width = image.shape[:2]
        info.distortion_model = "plumb_bob"
        info.K, info.D = k.copy(), d.copy()
        if fault == "different_stamp":
            info.header.stamp -= rospy.Duration(nsecs=1)
        elif fault == "different_frame":
            info.header.frame_id = "unrelated_camera"
        elif fault == "uncalibrated":
            info.K[0] = 0.0
        elif fault == "changed_calibration":
            info.K[0] += 10
        elif fault == "wrong_size":
            info.width += 1
        elif fault == "roi":
            info.roi.x_offset = 1
        elif fault == "unsupported":
            info.distortion_model = "equidistant"
        if fault == "conflict":
            # Let both records arrive on the CameraInfo connection before
            # publishing the matching image on its separate TCPROS connection.
            calibration.publish(info)
            time.sleep(.01)
            info.K[0] += 10
            calibration.publish(info)
            time.sleep(.01)
        rgb.publish(message)
        if fault not in {"missing", "conflict"}:
            calibration.publish(info)
        print(json.dumps({"time": str(message.header.stamp.to_nsec()), "file": paths[index].name,
                          "dataset": request["source"], "fault": fault}), flush=True)
        if request.get("advance"):
            index = min(index + 1, len(images) - 1)
        time.sleep(1 / request.get("hz", 8))


if __name__ == "__main__":
    publish()
