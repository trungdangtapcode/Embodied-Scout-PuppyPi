"""Read only the actual Gazebo ROS RGB and capture time, without commands."""
import sys,base64,json,threading,hashlib,time
import rospy,cv2
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
cv2.setNumThreads(1)
rospy.init_node('puppypi_research_camera_observer',anonymous=True,disable_signals=True)
done=threading.Event()
bridge=CvBridge()
n=0
def frame(msg):
    global n
    if done.is_set():return
    at=time.time_ns()
    rgb=bridge.imgmsg_to_cv2(msg,desired_encoding='bgr8')
    ok,data=cv2.imencode('.jpg',rgb,[cv2.IMWRITE_JPEG_QUALITY,90])
    if not ok:raise RuntimeError('JPEG encode failed')
    if done.is_set():return
    print(json.dumps(dict(i=n,t=at,stamp=msg.header.stamp.to_nsec(),seq=msg.header.seq,optical=msg.header.frame_id,sha=hashlib.sha256(data).hexdigest(),image=base64.b64encode(data).decode())),flush=True)
    n+=1
    if n>=280:done.set()
sub=rospy.Subscriber('/puppypi/rgb/image_raw',Image,frame,queue_size=5,buff_size=16*1024*1024)
done.wait(50)
done.set()
sub.unregister()
