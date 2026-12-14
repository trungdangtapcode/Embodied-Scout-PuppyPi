import json,math,time
from pathlib import Path
import rospy,yaml
from std_msgs.msg import Float64
from sensor_msgs.msg import JointState
from std_srvs.srv import Empty
from gazebo_msgs.srv import GetModelState
from controller_manager_msgs.srv import ListControllers
from puppypi_sim.kinematics import KdlLeg
from puppypi_sim.gait import create_backend,LEGS
root=Path('/evidence');config=json.loads((root/'gazebo-gain-4.json').read_text())
rospy.init_node('classical_gait_physics_probe',anonymous=True,disable_rostime=True)
rospy.wait_for_service('/gazebo/unpause_physics',timeout=40)
rospy.ServiceProxy('/gazebo/unpause_physics',Empty)()
rospy.wait_for_service('/puppy/controller_manager/list_controllers',timeout=40)
listing=rospy.ServiceProxy('/puppy/controller_manager/list_controllers',ListControllers)
end=time.monotonic()+30
while time.monotonic()<end:
 cs=listing().controller
 if len([x for x in cs if x.state=='running'])==9:break
 time.sleep(.1)
else:raise RuntimeError('Required eight joint controllers did not become ready')
model=rospy.ServiceProxy('/gazebo/get_model_state',GetModelState)
layout=yaml.safe_load(Path('/ws/src/puppy_description/config/gazebo_control.yaml').read_text())['puppy']
publishers={v['joint']:rospy.Publisher('/puppy/'+k+'/command',Float64,queue_size=1) for k,v in layout.items() if 'joint' in v}
feedback={};last_feedback=0.;stamp=0.
def sample(m):
 global feedback,last_feedback,stamp
 feedback=dict(zip(m.name,m.position));stamp=m.header.stamp.to_sec();last_feedback=time.monotonic()
subscription=rospy.Subscriber('/puppy/joint_states',JointState,sample,queue_size=1)
end=time.monotonic()+10
while time.monotonic()<end and not all(p.get_num_connections()>0 for p in publishers.values()):time.sleep(.05)
for j,p in publishers.items():p.publish(config['nominal_hip_rad'] if j.endswith('1') else config['nominal_knee_rad'])
time.sleep(.2)
urdf=rospy.get_param('/robot_description');solvers={leg:KdlLeg(root/'native-build/libpuppypi_kdl.so',urdf,'base_link',leg+'_link3',config['ik_tolerance_m'],config['ik_iterations'],[(-2,2),(-2,2)]) for leg in LEGS}
backend=create_backend(config['backend'],config,solvers)
rospy.ServiceProxy('/gazebo/unpause_physics',Empty)()
records=[];previous=None;started=time.monotonic();ready_at=None;failure=None
try:
 while time.monotonic()-started<33:
  now=time.monotonic()
  if not feedback:time.sleep(.01);continue
  current=stamp
  if previous is None:previous=current;continue
  dt=current-previous
  if dt<=0:time.sleep(.005);continue
  previous=current
  if backend.ready and ready_at is None:ready_at=now
  elapsed=now-ready_at if ready_at is not None else -1
  vx=0.
  yaw=.21 if 4 <= elapsed < 12 else (-.21 if 17 <= elapsed < 25 else 0.)
  backend.command(vx,yaw,now)
  output=backend.step(dt,dict(feedback),now-last_feedback,now)
  for joint,q in output.positions.items():publishers[joint].publish(q)
  if not records or now-records[-1]['wall']>=.1:
   m=model('puppy','world');q=m.pose.orientation
   records.append({'wall':now,'sim':current,'desired_vx':vx,'desired_yaw':yaw,'elapsed':elapsed,'ready':backend.ready,'xyz':[m.pose.position.x,m.pose.position.y,m.pose.position.z],'quat':[q.x,q.y,q.z,q.w],'joints':dict(feedback)})
  time.sleep(config['control_period_s'])
except Exception as error:failure=repr(error)
finally:
 backend.stop()
 result={'scope':'authored command input; actual Gazebo joint actuation/dynamics; pose truth evaluator-only, never supplied to gait','failure':failure,'backend':backend.status(),'trajectory':records}
 (root/'gait-yaw-gain-4.json').write_text(json.dumps(result,indent=2))
 for solver in solvers.values():solver.close()
if failure:raise RuntimeError(failure)
if not ready_at:raise RuntimeError('Standing readiness never reached')
