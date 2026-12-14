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
function=p._HiwonderPuppy__leg_explicit_inverse_kinematics
closures=[]
for cell in (function.__closure__ or ()):
 refs=gc.get_referents(cell.cell_contents)
 closures.append({'scope_type':str(type(cell.cell_contents)),'refs':[{'type':str(type(v)),'name':getattr(v,'__name__',None),'numeric':float(v) if isinstance(v,(int,float)) else None} for v in refs]})
params={k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in p.servo_params.__dict__.items()}
Path('/out/semantics.json').write_text(json.dumps({'steps':results,'closure':closures,'params':params},indent=2))
print(json.dumps(results),flush=True)
