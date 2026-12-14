"""Original Stanford IK reference versus original SDK/conversion; diagnostic only."""
import ast,json,math,hashlib
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];R=Path(__file__).parent
source=ROOT/'.upstream/stanford-quadruped/pupper/Kinematics.py'
node=next(n for n in ast.parse(source.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='leg_explicit_inverse_kinematics')
ns={'np':np};exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),ns)
p=R/'dense-sdk-v4/results.json'
if not p.exists():p=R/'dense-sdk-v4/static.json'
d=json.loads(p.read_text());cfg=type('ActualSDKConfiguration',(),{})()
for k,v in d['configuration'].items():setattr(cfg,k,np.asarray(v) if isinstance(v,list) else v)
result={'method':'Unmodified original Stanford leg IK; actual SDK link lengths/offsets; explicit sole-to-leg offset +FOOT_RADIUS; geometry diagnostic, not installed controller','reference_sha256':hashlib.sha256(source.read_bytes()).hexdigest()}

def compare(row):
 coords=np.array(row['coords_cm']);angles=np.array(row['raw_servo_rad']);q=np.array(row['converted_rad'])
 out=[]
 for i in range(4):
  foot=coords[:,i]/100;foot[2]+=cfg.FOOT_RADIUS
  ref=ns[node.name](foot,i,cfg)
  knee=ref[2]-ref[1]+np.pi/2
  out.append({'hip_error_rad':float(ref[1]-angles[1,i]),'sdk_servo_knee_rad':float(angles[2,i]),'sdk_hip_rad':float(angles[1,i]),'reference_knee_rad':float(knee),'vendor_knee_rad':float(q[i+4]),'knee_error_rad':float(q[i+4]-knee)})
 return {'coords_cm':row['coords_cm'],'legs':out}
for name in ('grid','dense'):
 result[name]=[compare(row) for row in d[name]]
result['neutral']=compare(d['neutral'])
result['gaits']=[{'requested_x_cm_s':c['requested_x_cm_s'],'requested_yaw_rad_s':c['requested_yaw_rad_s'],'samples':[compare(row) for row in c['samples']]} for c in d.get('gaits',[])]
(R/'angle-comparison.json').write_text(json.dumps(result,indent=2))
for z in (-5,-5.25,-5.5,-5.75,-6,-8,-10,-14):
 row=min(result['dense'],key=lambda x:abs(x['coords_cm'][2][0]-z));print(row['coords_cm'][2][0],row['legs'][0])
hip=np.array([l['hip_error_rad'] for row in result['grid'] for l in row['legs']]);print('max hip discrepancy',abs(hip).max())
k=np.array([row['legs'][0]['sdk_servo_knee_rad'] for row in result['dense']]);ref=np.array([row['legs'][0]['reference_knee_rad'] for row in result['dense']]);print('nonmonotonic steps',np.where(np.diff(k)>0)[0].tolist())
for i in np.argsort(abs(np.diff(k)))[-8:]:print('largest knee step',result['dense'][i]['coords_cm'][2][0],k[i],k[i+1], 'ref',ref[i],ref[i+1])
