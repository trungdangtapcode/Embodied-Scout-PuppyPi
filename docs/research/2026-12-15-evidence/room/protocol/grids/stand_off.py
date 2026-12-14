"""Sensitivity analysis for static maps. No actuator access."""
import os, json, hashlib, math, ast
from pathlib import Path
import xml.etree.ElementTree as ET
import cv2
import numpy as np
import networkx as nx
r=Path(os.environ['RUN'])
old=Path(os.environ['OLD'])
cv2.setNumThreads(1)
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert nx.__version__=='3.5' and Path(nx.__file__).resolve().is_relative_to(Path('.upstream/room-networkx').resolve())
corners=r/'probes'/'corners.py'
tree=ast.parse(corners.read_text())
tree.body=[q for q in tree.body if isinstance(q,ast.FunctionDef)]
exec(compile(tree,str(corners),'exec'))
vendor=Path('robot_runtime/vendor/puppy_description/urdf/puppy.urdf.xacro')
scene=Path('robot_runtime/puppypi_sim/scene.py')
u=ET.parse(vendor)
def origin(j):
    node=u.find(f".//joint[@name='{j}']/origin")
    return tuple(tuple(float(w) for w in node.get(k).split()) for k in ['xyz','rpy'])
pose,rpy=origin('camera_joint')
root,base=origin('dummy_joint')
assert root==(0,0,0) and base[:2]==(0,0)
assert pose[0]==0 and rpy[1:]==(0,0)
base_lens=[]
for name in ('dual1','dual2','dual3','dual4','yaw1','yaw2','yaw3','baseline'):
    setup=read(r/'probes'/(name+'.json'))
    for f in (vendor,scene):assert setup['sources'][str(f)]==sha(f)
    base_lens.append(setup['profile']['camera_lens_offset_m'])
assert len(set(base_lens))==1
offset=-pose[1]+math.cos(rpy[0])*base_lens[0]
ranges=(0.3,0.6,1.)
def test(cells,raw,rad,res,seed,targets):
    k=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*rad+1,2*rad+1))
    center=cv2.erode((cells==0).astype(np.uint8),k,borderType=cv2.BORDER_CONSTANT,borderValue=0)>0
    disk=cv2.dilate((cells==100).astype(np.uint8),k)>0
    assert np.array_equal((cells==0)&~disk,raw==0)
    h,w=cells.shape
    x,z=seed
    assert 0<=x<w and 0<=z<h
    info=dict(seed_xz=seed,cost=int(raw[z,x]),full_disc=bool(center[z,x]),eligible_clusters_by_range=[0]*3,connected=0,targets=[])
    if not center[z,x]:return info
    graph=nx.grid_2d_graph(w,h)
    graph.remove_nodes_from(zip(*np.nonzero(~center.T)))
    steps=nx.single_source_shortest_path_length(graph,seed);info['connected']=len(steps)
    for target in targets:
        p=target['adjacent']
        goal=p['x'],p['z']
        assert raw[goal[1],goal[0]]==0
        candidates=[]
        for q in steps:
            distance=math.dist(q,goal)*res
            if .14<=distance<=ranges[-1]:candidates.append((distance,steps[q],q))
        record=dict(target=goal)
        for distance,cost,q in sorted(candidates):
            if review(raw,[q,goal])['contact']:continue
            path=nx.astar_path(graph,seed,q,heuristic=math.dist)
            assert len(path)==cost+1 and all(center[b,a] for a,b in path)
            assert not review(raw,path)['contact']
            record.update(nearest_xz=q,standoff_m=distance,route_cells=path,edges=cost)
            for i,limit in enumerate(ranges):info['eligible_clusters_by_range'][i]+=int(distance<=limit)
            break
        info['targets'].append(record)
    return info
out=[]
for item in read(r/'validated.json'):
    case=item['case']; policy=item['policy']; is_old=case in ('trial1','trial3')
    order=(old if is_old else r)/case
    g=read(order/'navgrid.json')
    p=read(order/'09-paused.json')['worker']['sessions']['puppypi_1']['pose']
    yaw=math.radians(p['yaw_deg'])
    scale=1 if policy=='nominal' else g['metric_scale_est']
    res=g['resolution']*scale
    rad=item['disc']['radius_cells']
    plane=tuple((p[key]-g['origin_'+key])/g['resolution'] for key in ('x','z'))
    cam=tuple(map(math.floor,plane))
    assert list(cam)==item['seed_xz']
    body=tuple(math.floor(c-offset*d/res) for c,d in zip(plane,[math.sin(yaw),math.cos(yaw)]))
    cells=np.asarray(g['cells'])
    source=(r if is_old else r/'transfer')/'world-origin/maps'/f'{case}-{policy}.raw'
    a=np.fromfile(source,np.uint8).reshape(cells.shape)
    obs=[test(cells,a,rad,res,seed,item['upstream']) for seed in [cam,body]]
    assert obs[0]['connected']==item['disc']['connected']
    out.append(dict(case=case,units=policy,grid_sha256=sha(order/'navgrid.json'),radius_cells=rad,upstream_targets=len(item['upstream']),camera=obs[0],planar_base=obs[1]))
    print(case,policy,len(item['upstream']),[(d['seed_xz'],d['cost'],d['connected'],d['eligible_clusters_by_range']) for d in obs])
dest=Path('docs/research/2026-12-15-room-navigation-study/stand-off.json')
dest.write_text(json.dumps(dict(kind='offline sensitivity only, prior adjacent proxies, no 3D visibility or motion',offset_m=offset,ranges_m=ranges,lower_m=.14,inputs={str(p.relative_to(Path.cwd()) if p.is_absolute() else p):sha(p) for p in [vendor,scene,Path(__file__),corners,r/'validated.json',r/'research-plan.md']},results=out),indent=2)+'\n')
