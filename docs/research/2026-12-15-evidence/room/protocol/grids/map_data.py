from pathlib import Path
from itertools import groupby
import os,json
import numpy as np,cv2
r=Path(os.environ['RUN']);old=Path(os.environ['OLD'])
stored=json.load(open('docs/research/2026-12-15-room-navigation-study/evidence.json'))['maps']
out=[]
for case in ['trial1','trial3']:
    g=json.loads((old/case/'navgrid.json').read_text())
    summary=next(v for v in stored if v['case']==case and v['policy']=='nominal')
    a=np.array(g['cells']);h,w=a.shape
    raster=np.fromfile(r/'world-origin'/'maps'/(case+'-nominal.raw'),np.uint8).reshape(a.shape)
    free=raster==0; _,cc=cv2.connectedComponents(free.astype(np.uint8),connectivity=4)
    sx,sz=summary['seed_xz'];reachable=cc==cc[sz,sx]
    assert reachable.sum()==summary['connected'] and reachable[sz,sx] and free[sz,sx]
    pix=np.select([a==100,reachable,free,a==0],[1,3,2,4],default=0)
    info=json.loads((r/'maps'/(case+'.json')).read_text())['nominal']
    path=summary['top_candidate']['adjacent']['astar']['xz']
    assert all(reachable[y,x] for x,y in path) and path[0]==[sx,sz]
    assigned=summary['assigned']
    m=dict(id=case,width=w,height=h,rle=[[int(k),len(list(y))] for k,y in groupby(pix.ravel())],free=info['free_after_inflation'],connected=summary['connected'],target=assigned['row_col'][::-1],reachable=assigned['reachable'],boundary=assigned['boundary'],path=path)
    out.append(m)
(r/'room-grid.json').write_text(json.dumps(out,separators=(',',':')))
