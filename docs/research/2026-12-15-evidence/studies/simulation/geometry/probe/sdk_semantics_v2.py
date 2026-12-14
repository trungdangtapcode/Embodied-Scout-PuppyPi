"""Passive SDK introspection and exact virtual-sink sender behavior."""
import inspect,json,gc
from pathlib import Path
import numpy as np
import HiwonderPuppy as sdk
calls=[]
def sink(id,pulse,use_time):calls.append([int(id),float(pulse),float(use_time)])
p=sdk.HiwonderPuppy(setServoPulse=sink,servoParams=sdk.PWMServoParams(),dof='8');p.imu=None
results=[]
def record(name,action):
 before=len(calls);value=action();results.append({'step':name,'new_calls':calls[before:],'force_execute':p.force_execute,'return':repr(value)[:200]})
record('send literal angles',lambda:p.sendServoAngle(np.array([[0.]*4,[.95]*4,[.2]*4]),100))
raw=p.fourLegsRelativeCoordControl(np.array([[-.005]*4,[0.]*4,[-.1]*4]))
record('send original IK ndarray',lambda:p.sendServoAngle(raw,time=100))
record('force',p.servo_force_run)
record('send original IK after force',lambda:p.sendServoAngle(raw,time=100))
record('send copied original IK',lambda:p.sendServoAngle(raw.copy(),time=100))
record('send re-created original IK',lambda:p.sendServoAngle(np.array(raw.tolist()),time=100))
record('send original IK positional time',lambda:p.sendServoAngle(raw,100))
record('send new literal angles keyword time',lambda:p.sendServoAngle(np.array([[0.]*4,[.96]*4,[.21]*4]),time=100))
record('send new literal angles positional time',lambda:p.sendServoAngle(np.array([[0.]*4,[.96]*4,[.21]*4]),100))
config=p._HiwonderPuppy__config
before={k:config.__dict__.get(k) for k in ('overlap_time','swing_time','clearance_time','_Configuration__z_clearance')}
p.gait_config(overlap_time=.11,swing_time=.17,clearance_time=.03,z_clearance=4.)
after={k:config.__dict__.get(k) for k in before}
p.move(x=5.,y=0.,yaw_rate=.2)
move={'horizontal_velocity':p.command.horizontal_velocity.tolist(),'yaw_rate':p.command.yaw_rate,'yaw_rate_8dof':p.command.yaw_rate_8dof}
params={k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in p.servo_params.__dict__.items()}
Path('/out/semantics.json').write_text(json.dumps({'steps':results,'params':params,'gait_before':before,'gait_after':after,'move_keyword':move},indent=2))
print(json.dumps({'steps':[(r['step'],len(r['new_calls'])) for r in results],'gait_before':before,'gait_after':after,'move_keyword':move}),flush=True)
