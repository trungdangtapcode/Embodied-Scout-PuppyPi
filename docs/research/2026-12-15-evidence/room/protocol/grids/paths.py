"""Offline paths measured from frozen W(x,z) grids only. No robot or task owner."""
from pathlib import Path
import os,math,json
import numpy as np
r=Path(os.environ['RUN'])
def analyze(key,base,method):
    p=base/'world-origin'/'maps'/(key+'-'+method)
    name='nominal' if method=='nominal' else 'scale_sensitivity'
    grid=json.loads((base/'maps'/(key+'.json')).read_bytes())[name]
    w,h,res,sx,sy,n,ox,oz=[float(v) for v in p.with_suffix('.in').read_text().splitlines()[0].split()]
    a=np.fromfile(p.with_suffix('.raw'),dtype='uint8').reshape(int(h),int(w))
    def validpath(j,suffix,col,row,num):
        if num<=0:return dict(samples=num,free_path=False)
        path=np.loadtxt(str(p)+f'-{suffix}{j}.path').reshape(-1,2)
        assert len(path)==num
        seeded=np.vstack(([sx,sy],path))
        nsteps=32
        dense=np.linspace(seeded[:-1],seeded[1:],nsteps+1).reshape(-1,2)
        ij=np.floor(dense+0.5).astype('int')
        bad=np.unique(ij[a[ij[:,1],ij[:,0]]!=0],axis=0)
        end=np.allclose([col,row],path[-1])
        center=float(np.linalg.norm(np.array([sx-col,sy-row])))
        length=np.linalg.norm(np.diff(seeded,axis=0),axis=1).sum()
        return dict(samples=num,free_path=bool(not len(bad) and end),start_gap_cells=float(np.linalg.norm([sx-path[0,0],sy-path[0,1]])),ends_on_goal=bool(end),bad_cells=bad.tolist(),arc_length_cells=float(length),distance_cells=center)
    raw=p.with_suffix('.ros').read_text().splitlines()
    scout=[];clusters=[]
    if raw!=['invalid_seed']:
        for line in raw:
            label,*numbers=line.split()
            L=list(map(int,numbers))
            if label=='scout':
                i,x,y,cost,samples=L
                marker=grid['markers'][i-1]
                assert [y,x]==marker['row_col']
                scout.append(dict(id=i,assigned=marker['assigned'],boundary=marker['boundary'],same=marker['same_group'],reachable=marker['reachable'],x=x,z=y,cost=cost,**validpath(i,'scout',x,y,samples)))
            elif label=='upstream':
                i,size,x,y,cost,samples,neighbors,feasible,gx,gy,best,_=L
                clusters.append(dict(id=i,unknown_cells=size,neighbors=neighbors,feasible=feasible,centroid=dict(x=x,z=y,cost=cost,**validpath(i,'centroid',x,y,samples)),adjacent=dict(x=gx,z=gy,**validpath(i,'adjacent',gx,gy,best))))
            else:assert label=='frontier_count'
    else:assert a[int(sy),int(sx)]!=0
    row=dict(case=key,policy=method,resolution=res,origin_xz=[ox,oz],seed_xz=[int(sx),int(sy)],seed_cost=int(a[int(sy),int(sx)]),connected=grid['free_connected'],free=grid['free_total'],marker_count=len(grid['markers']),reachable_boundary=sum(x['reachable_boundary'] for x in grid['markers']),reachable_same=sum(x['same_group'] and x['reachable'] for x in grid['markers']),assigned_eligible=any(x['reachable_boundary'] and x['assigned'] for x in grid['markers']),scout=scout,upstream=clusters)
    print(key,method,row['seed_cost'],row['connected'],row['reachable_boundary'],row['reachable_same'],row['assigned_eligible'],sum(t['free_path'] for t in scout),len(clusters),*[str(sum(f[m]['free_path'] for f in clusters))+'/'+str(sum(f[m]['samples']>0 for f in clusters)) for m in ['centroid','adjacent']],[(c['id'],c['adjacent']['bad_cells']) for c in clusters if c['adjacent']['samples']>0 and not c['adjacent']['free_path']])
    return row
rows=[]
for b in (r,r/'transfer'):
    for path in sorted((b/'maps').glob('*.json')):
        for method in ['nominal','scale']:rows.append(analyze(path.stem,b,method))
(r/'path-review.json').write_text(json.dumps(rows,indent=2)+'\n')
