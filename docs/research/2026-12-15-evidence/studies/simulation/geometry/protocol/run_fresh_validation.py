"""Diagnostic parameter fitting of SDK displacement versus original KDL FK."""
import sys,json,subprocess,hashlib,copy,math
from pathlib import Path
import xml.etree.ElementTree as E
import numpy as np
from scipy.optimize import least_squares
R=Path(__file__).resolve().parent;ROOT=R.parents[1]
sys.path.insert(0,str(ROOT));from teach_and_find.config import Settings
image=Settings().gazebo.image
cmd=['docker','run','--rm','--name','puppypi-research-fresh-source-20261117','--label','io.puppypi.owner=embodied-scout','--network','none','--read-only','--tmpfs','/tmp:rw,size=32m','--cpus','1','--memory','256m','--entrypoint','/bin/bash',image,'-c','source /opt/ros/noetic/setup.bash; source /ws/devel/setup.bash; xacro /ws/src/puppy_description/urdf/puppy.urdf.xacro']
raw=subprocess.check_output(cmd,text=True);(R/'geometry-source.urdf').write_text(raw)
model=E.fromstring(raw)
for leg in ('rf','lf','rb','lb'):
 E.SubElement(model,'link',name=leg+'_collision_center')
 joint=E.SubElement(model,'joint',name=leg+'_collision_center_joint',type='fixed')
 E.SubElement(joint,'parent',link=leg+'_link3');E.SubElement(joint,'child',link=leg+'_collision_center')
 xyz=model.find("link[@name='%s_link3']/collision/origin"%leg).get('xyz');E.SubElement(joint,'origin',xyz=xyz,rpy='0 0 0')
name='puppypi-research-fresh-fk-20261117'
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
 from scipy.interpolate import PchipInterpolator
 calibration=json.loads((R/'pchip-diagnostic.json').read_text());knots=np.array(calibration['knots']);curve=PchipInterpolator(knots[:,0],knots[:,1],extrapolate=False)
 data=json.loads((R/'angle-comparison.json').read_text());sdk=json.loads((R/'dense-sdk-v5/results.json').read_text())
 selected=[];failed=[];vendor=[sdk['neutral']['converted_rad']];mapped=[[l['sdk_hip_rad'] for l in data['neutral']['legs']]+[float(curve(l['sdk_servo_knee_rad'])) for l in data['neutral']['legs']]]
 for i,row in enumerate(data['dense']):
  k=row['legs'][0]['sdk_servo_knee_rad'];q=float(curve(k))
  if not np.isfinite(q):failed.append({'index':i,'coords_cm':row['coords_cm'],'reason':'OUTSIDE_CALIBRATION_DOMAIN'});continue
  selected.append({'index':i,'coords_cm':row['coords_cm'],'shared_calibration_angle':bool(np.min(abs(knots[:,0]-k))<1e-12)})
  mapped.append([l['sdk_hip_rad'] for l in row['legs']]+[q]*4);vendor.append(sdk['dense'][i]['converted_rad'])
 desired=np.array([row['coords_cm'] for row in selected])/100-np.array(sdk['neutral']['coords_cm'])/100
 output={'all_requested':len(data['dense']),'out_of_domain_failures':failed,'selected':selected,'training_frozen':True,'supported_method_changed':False}
 for name,qs in [('vendor',vendor),('pchip',mapped)]:
  foot=fk(model,qs);err=foot[1:]-foot[0]-desired;norm=np.linalg.norm(err,axis=1)
  pure=np.array([not row['shared_calibration_angle'] for row in selected])
  output[name]={'all_inrange_rms_mm':float(np.sqrt(np.mean(norm**2))*1000),'all_inrange_max_mm':float(norm.max()*1000),'fresh_angle_pose_count':int(pure.sum()),'fresh_angle_rms_mm':float(np.sqrt(np.mean(norm[pure]**2))*1000),'fresh_angle_max_mm':float(norm[pure].max()*1000),'xyz_mm':(err*1000).tolist()}
 (R/'fresh-validation.json').write_text(json.dumps(output,indent=2));print(json.dumps({k:v for k,v in output.items() if k not in ('out_of_domain_failures','selected','vendor','pchip')},indent=2),flush=True)
 for k in ('vendor','pchip'):print(k,{kk:vv for kk,vv in output[k].items() if kk!='xyz_mm'},flush=True)

finally:
 p.stdin.close()
 try:p.wait(timeout=10)
 except subprocess.TimeoutExpired:p.terminate();p.wait(timeout=5)
 subprocess.run(['docker','stop','--time','2',name],capture_output=True)
 subprocess.run(['docker','rm',name],capture_output=True);log.close()
