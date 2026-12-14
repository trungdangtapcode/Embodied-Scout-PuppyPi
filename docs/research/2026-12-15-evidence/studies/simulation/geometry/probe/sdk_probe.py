"""Original SDK introspection/paired 8/12 mode diagnostic, virtual I/O only."""
import json,inspect,hashlib
from pathlib import Path
import numpy as np
import HiwonderPuppy as sdk
from probe_vendor_sdk import original_geometry
source=Path('/original/puppy.py')
output={'sdk_sha256':hashlib.sha256(Path(sdk.__file__).read_bytes()).hexdigest(),'driver_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'profiles':{}}
for dof in ('8','12'):
 p=sdk.HiwonderPuppy(setServoPulse=lambda *a:None,servoParams=sdk.PWMServoParams(),dof=dof)
 p.imu=None
 cfg=p._HiwonderPuppy__config
 entry={'configuration':{},'methods':{},'poses':[]}
 for k,v in cfg.__dict__.items():
  if k.startswith('LEG_') or k in ('dof','FOOT_RADIUS','ABDUCTION_OFFSET','ABDUCTION_OFFSETS','ANGLE_DAE_ANGLE'):
   entry['configuration'][k]=v.tolist() if isinstance(v,np.ndarray) else v
 for name in ('fourLegsRelativeCoordControl','__leg_explicit_inverse_kinematics__','_HiwonderPuppy__leg_explicit_inverse_kinematics'):
  method=getattr(p,name)
  entry['methods'][name]={'signature':str(inspect.signature(method)),'doc':method.__doc__}
 for x,z in ((-.5,-10),(-4,-5),(4,-5),(-4,-14),(4,-14),(0,-5),(0,-14)):
  coords=np.array([[x]*4,[0.]*4,[z]*4],dtype=float)
  entry['poses'].append({'x_cm':x,'z_cm':z,'angles_rad':p.fourLegsRelativeCoordControl(coords/100).tolist()})
 output['profiles'][dof]=entry
Path('/out/sdk-probe.json').write_text(json.dumps(output,indent=2,allow_nan=False))
print(json.dumps(output,indent=2),flush=True)
