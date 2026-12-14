from pathlib import Path
import os,json,math,time
import networkx as nx
import cv2
import numpy as np
r=Path(os.environ['RUN']);old=Path(os.environ['OLD'])
assert Path(nx.__file__).resolve().is_relative_to((Path('.upstream/room-networkx')).resolve())
assert nx.__version__=='3.5'
print(nx.__version__,nx.__file__)
cv2.setNumThreads(1)
a=json.loads((r/'path-review.json').read_text())
for row in a:
    k=row['case'];old_case=k in ('trial1','trial3')
    root=r if old_case else r/'transfer'
    policy=row['policy']
    base=root/'world-origin'/'maps'/(k+'-'+policy)
    g=json.load(open((old if old_case else r)/k/'navgrid.json'))
    sg=json.load(open(root/'maps'/(k+'.json')))['nominal' if policy=='nominal' else 'scale_sensitivity']
    cells=np.array(g['cells'],dtype=np.int16)
    h,w=cells.shape
    src=tuple(row['seed_xz'])
    raw=np.fromfile(base.with_suffix('.raw'),np.uint8).reshape(h,w)
    free=raw==0
    rad=sg['inflation_cells']
    kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*rad+1,2*rad+1))
    disk_free=cv2.erode((cells==0).astype(np.uint8),kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0)
    _,components=cv2.connectedComponents(disk_free,connectivity=4)
    strict=components[src[1],src[0]]
    row['disc']={'radius_cells':rad,'known_free_centers':int(disk_free.sum()),'seed_ok':bool(strict),'connected':int(np.count_nonzero(components==strict)) if strict else 0}
    if not free[src[1],src[0]]:
        print(k,policy,'invalid start');continue
    t=time.perf_counter()
    G=nx.grid_2d_graph(w,h,periodic=False)
    G.remove_nodes_from(zip(*np.nonzero(~free.T)))
    lens=nx.single_source_shortest_path_length(G,src)
    assert set(G.nodes)==set(zip(*np.nonzero(free.T)))
    assert len(lens)==row['connected']
    row['build_and_bfs_ms']=(time.perf_counter()-t)*1000
    for dest in row['scout']+[d[t] for d in row['upstream'] for t in ('centroid','adjacent')]:
        goal=(dest['x'],dest['z'])
        if goal not in G:
            dest['astar']={'reason':'goal_not_free'}; continue
        start=time.perf_counter()
        try:
            path=nx.astar_path(G,src,goal,heuristic=math.dist)
        except nx.NetworkXNoPath:
            assert goal not in lens
            dest['astar']={'reason':'disconnected'}; continue
        ms=(time.perf_counter()-start)*1000
        assert path[0]==src and path[-1]==goal
        assert len(path)-1==lens[goal]
        array=np.array(path,dtype=np.int32);steps=np.diff(array,axis=0)
        assert np.all(np.abs(steps).sum(axis=1)==1)
        assert np.all(free[array[:,1],array[:,0]])
        bends=int(np.count_nonzero(np.any(np.diff(steps,axis=0),axis=1)))
        dest['astar']={'steps':len(path)-1,'turns':bends,'full_disc':bool(np.all(disk_free[array[:,1],array[:,0]])),'ms':ms,'xz':array.tolist()}
    goals=row['upstream']
    print(k,policy,'start footprint',bool(strict),row['disc']['connected'],'route families',len(goals),[len([d for d in goals if 'steps' in d[t]['astar']]) for t in ('centroid','adjacent')], 'first', {k:v for k,v in goals[0]['adjacent']['astar'].items() if k!='xz'} if goals else '-')
(r/'astar-review.json').write_text(json.dumps(a,indent=2)+'\n')
