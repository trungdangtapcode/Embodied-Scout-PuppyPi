from pathlib import Path
import os,math,json
import numpy as np
r=Path(os.environ['RUN'])
def intersect(a,b,x,y,h):
    l,hend=0.,1.
    for p,q,e in zip(a,b,(x,y)):
        d=q-p
        if d==0:
            if abs(p-e)>h:return False
        else:
            d1=(e-h-p)/d; d2=(e+h-p)/d
            l=max(l,min(d1,d2));hend=min(hend,max(d1,d2))
            if l>hend:return False
    return True
def review(a,path):
    hit=set();interior=set()
    for p,q in zip(path,path[1:]):
        for x in range(math.ceil(min(p[0],q[0])-.5),math.floor(max(p[0],q[0])+.5)+1):
            for y in range(math.ceil(min(p[1],q[1])-.5),math.floor(max(p[1],q[1])+.5)+1):
                if a[y,x]==0:continue
                cell=(x,y,int(a[y,x]))
                if intersect(p,q,x,y,.5):hit.add(cell)
                if intersect(p,q,x,y,.5-1e-7):interior.add(cell)
    return {'contact':sorted(hit),'interior':sorted(interior)}
rows=json.loads((r/'astar-review.json').read_text())
for s in rows:
    key=s['case'];base=r if key in ('trial1','trial3') else r/'transfer'
    p=base/'world-origin'/'maps'/(key+'-'+s['policy'])
    w,h=[int(f) for f in p.with_suffix('.in').read_text().splitlines()[0].split()[:2]]
    a=np.fromfile(p.with_suffix('.raw'),dtype='uint8').reshape(h,w)
    for group in ('scout','centroid','adjacent'):
        items=s['scout'] if group=='scout' else [c[group] for c in s['upstream']]
        for j,d in enumerate(items,1):
            if 'xz' in d['astar']:
                assert not review(a,d['astar']['xz'])['contact']
            if d['samples']<=0:continue
            path=np.loadtxt(str(p)+f'-{group}{j}.path').reshape(-1,2).tolist()
            d['validation']=review(a,[s['seed_xz']]+path)
            assert all([x,z] in [[q[0],q[1]] for q in d['validation']['contact']] for x,z in d['bad_cells'])
            if j==1:d['path_xz']=path
        if group=='adjacent':
            print(key,s['policy'],len(items),*[sum(bool(d['validation'][k]) for d in items if 'validation' in d) for k in ['contact','interior']],[(i+1,d.get('validation',{}).get('interior')) for i,d in enumerate(items) if d.get('validation',{}).get('interior')][:2])
(r/'validated.json').write_text(json.dumps(rows,indent=2)+'\n')
