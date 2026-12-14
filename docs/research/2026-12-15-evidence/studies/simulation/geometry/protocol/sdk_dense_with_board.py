"""Actual SDK pose/angle/virtual-board research; no physical I/O or app changes."""
import ast,hashlib,json,time,threading
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import HiwonderPuppy as sdk
from probe_vendor_sdk import original_geometry,original_joint_conversion,original_profile,original_velocity_callback
from vendor_servo_policy import ServoPulsePolicy
DRIVER=Path('/original/puppy.py');BOARD=Path('/board-source/pwm_servo_control.py')
# Limits are read from the pinned existing source by the host and passed as data.
args=json.loads(Path('/out/inputs.json').read_text())
if hashlib.sha256(DRIVER.read_bytes()).hexdigest()!=args['driver_sha256']:raise RuntimeError('driver checksum')
policy=None
def servo_sink(servo_id,pulse,use_time):
 policy.receive(servo_id,pulse,use_time)
p=sdk.HiwonderPuppy(setServoPulse=servo_sink,servoParams=sdk.PWMServoParams(),dof='8')
p.imu=None
policy=ServoPulsePolicy(p.servo_params,args['limits'],BOARD,args['board_sha256'])
stance,_=original_geometry(DRIVER,np);convert=original_joint_conversion(DRIVER)
pose,gait,profile=original_profile(DRIVER,np,'joystick-autogait');holder=type('Inputs',(),{'puppy':p,'stance':stance})()
velocity=original_velocity_callback(DRIVER,np,pose,'VelocityAutogaitFun',gait)
errors=[];threading.excepthook=lambda info:errors.append(repr(info.exc_value))

def sample(coords,write=False):
 raw=p.fourLegsRelativeCoordControl(coords/100)
 q=list(map(float,convert(list(raw[1,:])+list(raw[2,:]))))
 if not np.isfinite(raw).all() or not np.isfinite(q).all():raise RuntimeError('Nonfinite SDK result')
 row={'coords_cm':coords.tolist(),'raw_servo_rad':raw.tolist(),'converted_rad':q}
 if write:
  p.servo_force_run()
  p.sendServoAngle(raw,time=100)
  a,record=policy.read();row['original_virtual_board']=record;row['accepted_servo_rad']=a
 return row

neutral=np.array([[-.5]*4,[0]*4,[-10]*4],dtype=float)
result={'source':'actual original ARM SDK and original conversion; virtual board','sdk_sha256':hashlib.sha256(Path(sdk.__file__).read_bytes()).hexdigest(), 'driver_sha256':args['driver_sha256'],'configuration':{},'servo_params':{k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in p.servo_params.__dict__.items()},'profile':profile,'neutral':sample(neutral),'grid':[],'dense':[],'gaits':[]}
for k,v in p._HiwonderPuppy__config.__dict__.items():
 if k.startswith('LEG_') or k in ('FOOT_RADIUS','ANGLE_DAE_ANGLE','ABDUCTION_OFFSET','ABDUCTION_OFFSETS'):
  result['configuration'][k]=v.tolist() if isinstance(v,np.ndarray) else v
for ix,x in enumerate(np.linspace(-4,4,17)):
 for iz,z in enumerate(np.linspace(-5,-14,19)):
  row=sample(np.array([[x]*4,[0]*4,[z]*4],dtype=float));row['split']='fit' if (ix+iz)%2==0 else 'validation';result['grid'].append(row)
for z in np.linspace(-4,-14.5,211):
 result['dense'].append(sample(np.array([[0.]*4,[0.]*4,[z]*4],dtype=float)))
Path('/out/static.json').write_text(json.dumps(result,indent=2,allow_nan=False))
cls=next(n for n in ast.parse(DRIVER.read_text()).body if isinstance(n,ast.ClassDef) and n.name=='PUPPY')
reset=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='go_home')
ns={'Stand':pose,'rospy':SimpleNamespace(logdebug=lambda m:None,sleep=time.sleep)}
exec(compile(ast.Module(body=[reset],type_ignores=[]),str(DRIVER),'exec'),ns)
try:
 p.gait_config(**gait);p.start();ns['go_home'](holder)
 cases=[(5,0),(15,0),(25,0),(-5,0),(-15,0),(-25,0),(0,.34906585),(0,-.34906585),(15,.34906585)]
 for x,yaw in cases:
  rows=[];start=time.monotonic();velocity(holder,SimpleNamespace(x=float(x),y=0.,yaw_rate=float(yaw)))
  while time.monotonic()-start<1.5:
   t=time.monotonic();row=sample(p.get_coord().copy());row['at_s']=t-start;rows.append(row)
   if len(rows)>100:raise RuntimeError('case budget')
   time.sleep(max(0,.02-(time.monotonic()-t)))
  velocity(holder,SimpleNamespace(x=0.,y=0.,yaw_rate=0.));time.sleep(.5)
  result['gaits'].append({'requested_x_cm_s':x,'requested_yaw_rad_s':yaw,'samples':rows,'virtual_board_after_stop':policy.read()[1]})
  if errors:raise RuntimeError(str(errors))
  Path('/out/results.json').write_text(json.dumps(result,indent=2,allow_nan=False))
finally:p.move_stop(servo_run_time=100);p.end()
print(json.dumps({'static_samples':len(result['grid'])+len(result['dense']),'gait_samples':sum(len(c['samples']) for c in result['gaits']),'errors':errors}),flush=True)
