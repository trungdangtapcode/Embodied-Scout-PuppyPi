"""Build plan geometry from the same local SDF and COLLADA asset bytes."""
from pathlib import Path
import os, json, math
import xml.etree.ElementTree as ET
import numpy as np
d=Path(os.environ['RUN'])
info=json.loads((d/'trajectory.json').read_text())
assets=Path('robot_runtime/vendor/room_assets/models')
world=ET.parse('robot_runtime/scenes/furnished_room_v1.world')
polys={}
for node in world.findall('.//world/include'):
 name=node.findtext('name')
 if name not in ('bookshelf','corner_sofa','coffee_table','window'):continue
 x,y,yaw=info['world'][name]
 co,si=math.cos(yaw),math.sin(yaw)
 desc=ET.parse(assets / node.findtext('uri').removeprefix('model://') / 'model.sdf')
 assert not desc.findtext('.//model/pose') and not desc.findtext('.//link/pose')
 faces=[]
 for col in desc.findall('.//link/collision'):
  size=col.findtext('geometry/box/size')
  if size:
   a,b,_,rx,ry,rz=map(float,col.findtext('pose').split())
   assert rx==ry==rz==0
   w,h,_=map(float,size.split())
   faces.append(np.array([[a+w*i/2,b+h*j/2] for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]))
   continue
  assert col.findtext('pose') is None
  scale=np.fromstring(col.findtext('geometry/mesh/scale','1 1 1'),sep=' ')
  geo=ET.parse(assets / col.findtext('geometry/mesh/uri').removeprefix('model://'))
  for el in geo.iter():el.tag=el.tag.split('}')[-1]
  assert geo.findtext('.//up_axis')=='Z_UP' and len(geo.findall('.//geometry'))==1
  units=float(geo.find('.//unit').get('meter'))
  trans=np.fromstring(geo.findtext('.//visual_scene/node/matrix'),sep=' ').reshape(4,4)
  mesh=geo.find('.//geometry/mesh')
  pos=mesh.find("vertices/input[@semantic='POSITION']").get('source')[1:]
  vs=np.fromstring(mesh.findtext("source[@id='%s']/float_array"%pos),sep=' ').reshape(-1,3)
  uv=(np.c_[vs,np.ones(len(vs))]@trans.T)[:,:3]*units*scale
  for prim in [n for n in mesh if n.tag in ('triangles','polylist')]:
   vertex=int(prim.find("input[@semantic='VERTEX']").get('offset'))
   stride=1+max(int(n.get('offset')) for n in prim.findall('input'))
   idx=np.fromstring(prim.findtext('p'),sep=' ',dtype=int).reshape(-1,stride)[:,vertex]
   counts=[int(v) for v in prim.findtext('vcount').split()] if prim.findtext('vcount') else [3]*int(prim.get('count'))
   assert len(idx)==sum(counts) and len(counts)==int(prim.get('count'))
   for f in np.split(uv[idx,:2],np.cumsum(counts)[:-1]):
    area=np.sum(f[:,0]*np.roll(f[:,1],1)-f[:,1]*np.roll(f[:,0],1))
    if abs(area)>1e-8:faces.append(f)
 polys[name]=[(f@np.array([[co,si],[-si,co]])+[x,y]).round(5).tolist() for f in faces]
 print(name,len(polys[name]),np.vstack(polys[name]).min(axis=0),np.vstack(polys[name]).max(axis=0))
info['footprints']=polys
(d/'plan.json').write_text(json.dumps(info,separators=(',',':'),allow_nan=False))
