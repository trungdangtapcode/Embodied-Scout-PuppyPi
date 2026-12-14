"""Derived admission diagnostic; genuine SDK sender spot checks kept separately."""
import json
from pathlib import Path
import numpy as np
R=Path(__file__).parent
s=json.loads((R/'dense-sdk-v5/results.json').read_text());p=s['servo_params'];limits=json.loads((R/'dense-sdk-v5/inputs.json').read_text())['limits']
errors=json.loads((R/'residuals.json').read_text());rows=[]
for i,row in enumerate(s['grid']):
 raw=np.array(row['raw_servo_rad']);flag=[];uncertain=[]
 for axis in (1,2):
  for col in range(4):
   sid=int(p['ids'][axis][col]);ideal=p['neutral_position_value']+p['servo_multipliers'][axis][col]*p['micros_per_rad']*raw[axis,col]
   low,high=limits[str(sid)]
   if min(abs(ideal-low),abs(ideal-high))<=1:uncertain.append(sid)
   if ideal<low-1 or ideal>high+1:flag.append(sid)
 rows.append({'sample_index':i,'split':row['split'],'x_cm':row['coords_cm'][0][0],'z_cm':row['coords_cm'][2][0],'limited_servo_ids':flag,'boundary_uncertain_servo_ids':uncertain})
indices={r['sample_index'] for r in rows if not r['limited_servo_ids'] and not r['boundary_uncertain_servo_ids'] and r['split']=='validation'}
subset=[e for e in errors if e['sample_index'] in indices]
out={'scope':'derived raw-angle admission check with 1 us boundary uncertainty, not actual sender execution of all grid poses; original full gate unchanged','grid':rows,
 'derived_unlimited_pose_count':sum(not r['limited_servo_ids'] and not r['boundary_uncertain_servo_ids'] for r in rows),'uncertain_pose_count':sum(bool(r['boundary_uncertain_servo_ids']) and not r['limited_servo_ids'] for r in rows),'derived_limited_pose_count':sum(bool(r['limited_servo_ids']) for r in rows),
 'unlimited_validation_pose_count':len(indices),'unlimited_validation_before_rms_mm':float(np.sqrt(np.mean([v['before_error_mm']**2 for v in subset]))),
 'unlimited_validation_before_max_mm':max(v['before_error_mm'] for v in subset),'unlimited_validation_fitted_rms_mm':float(np.sqrt(np.mean([v['after_error_mm']**2 for v in subset]))),'unlimited_validation_fitted_max_mm':max(v['after_error_mm'] for v in subset)}
(R/'grid-admission.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items() if k!='grid'},indent=2))
