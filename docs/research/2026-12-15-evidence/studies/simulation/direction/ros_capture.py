"""Read-only, bounded ROS capture inside an isolated Gazebo instance."""
import json,sys,time,threading
import rospy
from sensor_msgs.msg import JointState
from gazebo_msgs.msg import ModelStates,LinkStates
from control_msgs.msg import JointControllerState
from rosgraph_msgs.msg import Clock
lock=threading.Lock();latest={}; received={};count=0

def pose(p):return {'xyz':[p.position.x,p.position.y,p.position.z],'xyzw':[p.orientation.x,p.orientation.y,p.orientation.z,p.orientation.w]}
def twist(t):return {'linear':[t.linear.x,t.linear.y,t.linear.z],'angular':[t.angular.x,t.angular.y,t.angular.z]}
def store(name,value):
 with lock:latest[name]=value;received[name]=time.monotonic()
def joints(m):store('joints',{'stamp':m.header.stamp.to_sec(),'name':m.name,'q':m.position,'v':m.velocity,'effort':m.effort})
def states(key,m):store(key,{n:{'pose':pose(p),'twist':twist(t)} for n,p,t in zip(m.name,m.pose,m.twist) if n=='puppy' or n.startswith('puppy::')})
def controller(index,m):store('controller'+str(index),{'stamp':m.header.stamp.to_sec(),'target':m.set_point,'q':m.process_value,'v':m.process_value_dot,'error':m.error,'effort_command':m.command,'p':m.p,'i':m.i,'d':m.d,'dt':m.time_step})
rospy.init_node('sdk_direction_read_only_capture',disable_rostime=True)
sub=[rospy.Subscriber('/puppy/joint_states',JointState,joints,queue_size=1),rospy.Subscriber('/gazebo/model_states',ModelStates,lambda m:states('model',m),queue_size=1),rospy.Subscriber('/gazebo/link_states',LinkStates,lambda m:states('links',m),queue_size=1)]
for i in range(1,9):sub.append(rospy.Subscriber('/puppy/joint%d_position_controller/state'%i,JointControllerState,lambda m,j=i:controller(j,m),queue_size=1))
started=time.monotonic();deadline=started+float(sys.argv[2]);period=.01
with open(sys.argv[1],'w') as f:
 while not rospy.is_shutdown() and time.monotonic()<deadline and count<6000:
  now=time.monotonic()
  with lock:row={'monotonic':now,'streams':dict(latest),'receipt_age_s':{k:now-v for k,v in received.items()}}
  f.write(json.dumps(row,allow_nan=False)+'\n');count+=1
  time.sleep(max(0.,period-(time.monotonic()-now)))
print('read-only rows',count,flush=True)
