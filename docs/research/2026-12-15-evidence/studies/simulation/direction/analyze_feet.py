"""Geometric read-only foot diagnostics from actual ROS link states.

Near-floor velocity is a slip proxy; contact forces are not present in this run.
"""
from pathlib import Path
import json,sys,math
import numpy as np
r=Path(sys.argv[1]);rows=[json.loads(x) for x in (r/'ros.jsonl').read_text().splitlines()];ev=json.loads((r/'events.json').read_text())
def qr(q):
 x,y,z,w=q;return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
# Exact foot link offset and its collision-center transform from retained URDF.
a=.78;offset=np.array([.0032,-.053-math.sin(a)*.001,-.053+math.cos(a)*.001])
result=[]
for k in range(0,len(ev),3):
 start,end=ev[k:k+2];seq=[x for x in rows if start['monotonic']<=x['monotonic']<=end['monotonic']];legs={}
 for leg in ['rf','lf','rb','lb']:
  pos=[];vel=[];bottom=[]
  for row in seq:
   obj=row['streams'].get('links',{}).get('puppy::'+leg+'_link2')
   if not obj:continue
   rotation=qr(obj['pose']['xyzw']);disp=rotation@offset
   center=np.array(obj['pose']['xyz'])+disp
   # Collision cylinder orientation: fixed joint roll .78 then collision pitch 1.57.
   axis=rotation@np.array([math.sin(1.57),-math.sin(.78)*math.cos(1.57),math.cos(.78)*math.cos(1.57)])
   support=.0095*math.sqrt(max(0,1-axis[2]**2))+.005*abs(axis[2])
   bottom.append(center[2]-support)
   pos.append(center);vel.append(np.array(obj['twist']['linear'])+np.cross(obj['twist']['angular'],disp))
  pos=np.array(pos);vel=np.array(vel);near=np.array(bottom)<.001
  legs[leg]={'collision_center_z_p05_p50_p95_m':np.percentile(pos[:,2],[5,50,95]).tolist(),'collision_bottom_p05_p50_p95_m':np.percentile(bottom,[5,50,95]).tolist(),'near_floor_fraction':float(np.mean(near)),'near_floor_planar_speed_p50_m_s':float(np.median(np.linalg.norm(vel[near,:2],axis=1))) if near.any() else None,'near_floor_planar_speed_p95_m_s':float(np.percentile(np.linalg.norm(vel[near,:2],axis=1),95)) if near.any() else None}
 result.append({'phase':start['phase'],'legs':legs})
(r/'feet-analysis.json').write_text(json.dumps({'scope':'Foot collision-center positions and velocities; collision bottom below 1mm is a declared geometric proxy, not measured contact or force','offset_link2_m':offset.tolist(),'segments':result},indent=2))
for seg in result:print(seg['phase'],{l:{'z95_cm':round(s['collision_center_z_p05_p50_p95_m'][2]*100,2),'near_floor_speed95_cm_s':round(s['near_floor_planar_speed_p95_m_s']*100,2) if s['near_floor_planar_speed_p95_m_s'] is not None else None} for l,s in seg['legs'].items()})
