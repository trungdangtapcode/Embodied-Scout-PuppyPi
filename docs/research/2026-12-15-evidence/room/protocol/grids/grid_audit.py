"""Audit stored Scout cells. No goal from this script is sent to a controller."""
from pathlib import Path
import os,sys
from math import floor,ceil
import json,hashlib
import cv2
import numpy as np
from teach_and_find.world_model.nav_grid import _extract_frontiers
cv2.setNumThreads(1)
out=Path(os.environ['RUN'])/'maps'
def inspect(folder,key):
    content=(folder/'navgrid.json').read_bytes()
    g=json.loads(content); ov=json.loads((folder/'09-paused.json').read_bytes())['worker']
    assert g['map_id']==ov['map_id']
    a='puppypi_1'; p=ov['sessions'][a]['pose']
    grid=np.array(g['cells'],np.int8)
    assert grid.shape==(g['height'],g['width'])
    f=grid==0; unk=grid==-1; obs=grid==100; r=g['resolution']; scale=g['metric_scale_est']
    assert (f|unk|obs).all()
    def ij(d):return (floor((d['z']-g['origin_z'])/r),floor((d['x']-g['origin_x'])/r))
    start=ij(p)
    border=cv2.dilate(unk.astype('uint8'),np.ones((3,3),np.uint8))>0
    def analyze(rad,policy):
        ker=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(rad*2+1,rad*2+1))
        inflated=cv2.dilate(obs.astype('uint8'),ker)>0
        usable=f & ~inflated
        candidates=usable & border
        n,labels,sizes,centroids=cv2.connectedComponentsWithStats(candidates.astype('uint8'),connectivity=8)
        if policy=='nominal':
            raw=_extract_frontiers(grid,inflated,g['origin_x'],g['origin_z'],r,f.astype('uint8'))
            assert raw==g['frontiers'], (raw,g['frontiers'])
        _,comp=cv2.connectedComponents(usable.astype('uint8'),connectivity=4)
        reached=(comp==comp[start]) & usable if comp[start] else np.zeros_like(f)
        markers=[]
        for i,m in enumerate(g['frontiers']):
            cell=ij(m); lab=int(labels[cell])
            markers.append({'id':i+1,'assigned':m==g['assignments'][a],'xz':[m['x'],m['z']],'row_col':list(cell),'size':m['size_cells'],'cell':int(grid[cell]),'inflated':bool(inflated[cell]),'boundary':bool(candidates[cell]),'same_group':bool(lab and sizes[lab,4]==m['size_cells'] and all(abs((m[v]-g['origin_'+v])/r-0.5-centroids[lab,j])<0.011 for j,v in enumerate(('x','z')))),'reachable':bool(reached[cell]),'reachable_boundary':bool(reached[cell] and candidates[cell])})
        cost=np.where(inflated,254,np.where(unk,255,0)).astype(np.uint8)
        base=out/(key+'-'+policy)
        (base.with_suffix('.raw')).write_bytes(cost.tobytes())
        (base.with_suffix('.in')).write_text(' '.join(map(str,[grid.shape[1],grid.shape[0],r if policy=='nominal' else r*scale,*start[::-1],len(markers)]))+'\n'+''.join(f"{m['row_col'][1]} {m['row_col'][0]}\n" for m in markers))
        return {'inflation_cells':rad,'start_row_col':start,'start_cell':int(grid[start]),'start_inflated':bool(inflated[start]),'free_total':int(f.sum()),'free_after_inflation':int(usable.sum()),'free_connected':int(reached.sum()),'reachable_boundary_cells':int((reached&border).sum()),'reachable_clusters_gte3':sum(int(sizes[i,4]>=3 and (reached & (labels==i)).any()) for i in np.unique(labels[reached]) if i),'unobserved_total':int(unk.sum()),'occupied_total':int(obs.sum()),'markers':markers}
    result={'key':key,'grid_sha256':hashlib.sha256(content).hexdigest(),'map_id':ov['map_id'],'instance':ov['map_instance_id'],'camera_pose':p,'resolution_map_units':r,'metric_scale_est':scale,'nominal':analyze(round(.14/r),'nominal'),'scale_sensitivity':analyze(ceil(.14/(r*scale)),'scale')}
    (out/(key+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    for k in ['nominal','scale_sensitivity']:
        d=result[k];print(key,k,{s:d[s] for s in ['start_cell','start_inflated','free_total','free_connected','reachable_boundary_cells','reachable_clusters_gte3']},[sum(int(m[b]) for m in d['markers']) for b in ['boundary','same_group','reachable','reachable_boundary']])
        print([m for m in d['markers'] if m['assigned']])
for key in sys.argv[2:]: inspect(Path(sys.argv[1])/key,key)
