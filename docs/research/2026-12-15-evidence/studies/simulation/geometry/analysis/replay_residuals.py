"""Diagnostic parameter fitting of SDK displacement versus original KDL FK."""
import sys,json,subprocess,hashlib,copy,math
from pathlib import Path
import xml.etree.ElementTree as E
import numpy as np
from scipy.optimize import least_squares
R=Path(__file__).resolve().parent;ROOT=R.parents[1]
sys.path.insert(0,str(ROOT));from teach_and_find.config import Settings
image=Settings().gazebo.image
cmd=['docker','run','--rm','--name','puppypi-research-geometry-source-20261117','--label','io.puppypi.owner=embodied-scout','--network','none','--read-only','--tmpfs','/tmp:rw,size=32m','--cpus','1','--memory','256m','--entrypoint','/bin/bash',image,'-c','source /opt/ros/noetic/setup.bash; source /ws/devel/setup.bash; xacro /ws/src/puppy_description/urdf/puppy.urdf.xacro']
raw=subprocess.check_output(cmd,text=True);(R/'geometry-source.urdf').write_text(raw)
model=E.fromstring(raw)
for leg in ('rf','lf','rb','lb'):
 E.SubElement(model,'link',name=leg+'_collision_center')
 joint=E.SubElement(model,'joint',name=leg+'_collision_center_joint',type='fixed')
 E.SubElement(joint,'parent',link=leg+'_link3');E.SubElement(joint,'child',link=leg+'_collision_center')
 xyz=model.find("link[@name='%s_link3']/collision/origin"%leg).get('xyz');E.SubElement(joint,'origin',xyz=xyz,rpy='0 0 0')
name='puppypi-research-geometry-fk-20261117'
command=['docker','run','--rm','-i','--name',name,'--label','io.puppypi.owner=embodied-scout','--network','none','--read-only','--tmpfs','/tmp:rw,size=32m','--cpus','2','--memory','512m','--mount','type=bind,source='+str(R)+',target=/out,readonly','--entrypoint','/bin/bash',image,'-c','source /opt/ros/noetic/setup.bash; exec python3 /out/kdl_service.py']
log=(R/'kdl-service.log').open('w');p=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True)
source=json.loads((ROOT/'runs/2026-11-16-claude-continuation/sdk-geometry/samples.json').read_text());samples=source['samples'];joints=[source['neutral_joints_rad']]+[s['joints_rad'] for s in samples]
fitrows=np.array([s['split']=='fit' for s in samples]);coords=np.array([s['coords_cm'] for s in samples])/100
neutral=np.array(source['neutral_coords_cm'])/100;delta=coords-neutral
calls=0

def fk(m, qs=joints):
 global calls;calls+=1
 if calls>400:raise RuntimeError('geometry evaluation budget')
 p.stdin.write(json.dumps({'urdf':E.tostring(m,encoding='unicode'),'joints':qs})+'\n');p.stdin.flush()
 # Synchronous bounded matrix request; no producer queue or replay backlog.
 import select
 if not select.select([p.stdout],[],[],30)[0]:raise RuntimeError('KDL service response expired')
 out=json.loads(p.stdout.readline())
 if not out['ok']:raise RuntimeError(out['error'])
 feet=np.array([out['feet_m'][l] for l in ('rf','lf','rb','lb')]).transpose(1,2,0)
 return feet

def candidate(values):
 m=copy.deepcopy(model)
 for leg in ('rf','lf','rb','lb'):
  for num,scale in ((2,values[0]),(3,values[1])):
   o=m.find("joint[@name='%s_joint%s']/origin"%(leg,num));v=np.array(list(map(float,o.get('xyz').split())));v[1:]*=scale;o.set('xyz',' '.join(map(str,v)))
  for num,offset in ((1,values[2]),(2,values[3])):
   o=m.find("joint[@name='%s_joint%s']/origin"%(leg,num));v=np.array(list(map(float,o.get('rpy').split())));v[0]+=offset;o.set('rpy',' '.join(map(str,v)))
 return m

def error(values):
 feet=fk(candidate(values));return feet[1:]-feet[0]-delta
try:
 before=error([1,1,0,0])
 params=json.loads((ROOT/'runs/2026-11-16-claude-continuation/geometry-fit.json').read_text())['parameters']
 after=error(params)
 rows=[]
 for i,sample in enumerate(samples):
  for legno,leg in enumerate(('rf','lf','rb','lb')):
   rows.append({'sample_index':i,'leg':leg,'split':sample['split'],'x_cm':sample['coords_cm'][0][legno],'z_cm':sample['coords_cm'][2][legno],
    'joint_targets_rad':[sample['joints_rad'][legno],sample['joints_rad'][legno+4]],
    'before_xyz_mm':(before[i,:,legno]*1000).tolist(),'after_xyz_mm':(after[i,:,legno]*1000).tolist(),
    'before_error_mm':float(np.linalg.norm(before[i,:,legno])*1000),'after_error_mm':float(np.linalg.norm(after[i,:,legno])*1000)})
 (R/'residuals.json').write_text(json.dumps(rows,indent=2))
 for x in sorted([v for v in rows if v['split']=='validation'],key=lambda x:-x['after_error_mm'])[:12]: print(json.dumps(x),flush=True)

finally:
 p.stdin.close()
 try:p.wait(timeout=10)
 except subprocess.TimeoutExpired:p.terminate();p.wait(timeout=5)
 subprocess.run(['docker','stop','--time','2',name],capture_output=True)
 subprocess.run(['docker','rm',name],capture_output=True);log.close()
