import base64, json, threading

import cv2
import rospy
from cv_bridge import CvBridge
from sensor_msgs.msg import Image

rospy.init_node("lightnav_context_camera_capture", anonymous=True)
bridge=CvBridge()
done=threading.Event()
records=[]
def sample(message):
    if done.is_set():
        return
    stamp=message.header.stamp.to_nsec()
    if records and stamp <= records[-1]:
        return
    if records and not 95_000_000 <= stamp-records[-1] <= 105_000_000:
        records.clear()
    image=bridge.imgmsg_to_cv2(message,desired_encoding="bgr8")
    ok, data=cv2.imencode(".png",image,[cv2.IMWRITE_PNG_COMPRESSION,1])
    if not ok:
        raise ValueError("Gazebo camera PNG encoding failed")
    records.append(stamp)
    print("SCOUT_FRAME "+json.dumps({"index":len(records)-1,
          "stamp_ns":stamp,"optical_frame":message.header.frame_id,
          "image":base64.b64encode(data.tobytes()).decode()}),flush=True)
    if len(records)>=64:
        done.set()

subscriber=rospy.Subscriber("/puppypi/rgb/image_raw", Image, sample, queue_size=4)
if not done.wait(35):
    raise RuntimeError("Insufficient consecutive native 10 Hz camera frames")
subscriber.unregister()
