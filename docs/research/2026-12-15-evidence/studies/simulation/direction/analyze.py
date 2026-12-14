"""Analyze recorded ROS observations; no live inputs or actuation."""
from pathlib import Path
import sys,json,math
import numpy as np
r=Path(sys.argv[1]);rows=[json.loads(x) for x in (r/'ros.jsonl').read_text().splitlines()];ev=json.loads((r/'events.json').read_text());result={'scope':'Measured isolated SDK/Gazebo diagnostics; no physical result','case':r.name,'segments':[]}
def yaw(q):
 x,y,z,w=q;return math.atan2(2*(w*z+x*y),1-2*(y*y+z*z))
for k in range(0,len(ev),3):
 a,b,c=ev[k:k+3];s=[x for x in rows if a['monotonic']<=x['monotonic']<=b['monotonic']]
 def p(event):return event['metadata']['simulation']['diagnostic_motion']['pose']
 pa,pb,pc=map(p,[a,b,c]);heading=pa['yaw_rad'];f=np.array([math.cos(heading),math.sin(heading)]);right=np.array([f[1],-f[0]])
 def delta(p):
  v=np.array([p['x_m']-pa['x_m'],p['y_m']-pa['y_m']])*100
  return {'forward_cm':float(v@f),'right_cm':float(v@right),'yaw_deg':math.degrees(math.atan2(math.sin(p['yaw_rad']-heading),math.cos(p['yaw_rad']-heading)))}
 rec={'phase':a['phase'],'held_motion':delta(pb),'after_stop_motion':delta(pc),'controllers':{},'rows':len(s)}
 for j in range(1,9):
  data=[x['streams'].get('controller'+str(j)) for x in s];data=[x for x in data if x]
  if not data:continue
  e=np.abs([x['error'] for x in data]);v=np.abs([x['v'] for x in data]);eff=np.abs([x['effort_command'] for x in data]);unique={x['stamp']:x for x in data};seq=sorted(unique.values(),key=lambda x:x['stamp']);t=np.array([x['stamp'] for x in seq]);target=np.array([x['target'] for x in seq]);rate=np.abs(np.diff(target)/np.diff(t))
  rec['controllers'][str(j)]={'abs_error_p95_rad':float(np.percentile(e,95)),'abs_error_max_rad':float(np.max(e)),'rms_error_rad':float(np.sqrt(np.mean(e*e))),'abs_velocity_p95_rad_s':float(np.percentile(v,95)),'fraction_effort_request_over_0_5':float(np.mean(eff>.5)),'fraction_velocity_over_2':float(np.mean(v>2)),'abs_target_rate_p95_rad_s':float(np.percentile(rate,95)),'abs_target_rate_max_rad_s':float(np.max(rate))}
 result['segments'].append(rec)
(r/'analysis.json').write_text(json.dumps(result,indent=2))
for x in result['segments']:
 print(x['phase'],x['held_motion'],x['after_stop_motion']);print(' p95 error', {k:round(v['abs_error_p95_rad'],3) for k,v in x['controllers'].items()});print(' effort>limit frac',{k:round(v['fraction_effort_request_over_0_5'],2) for k,v in x['controllers'].items()});print(' targetrate p95',{k:round(v['abs_target_rate_p95_rad_s'],1) for k,v in x['controllers'].items()})
print('recorded streams',list(rows[-1]['streams']))
