from pathlib import Path
import os,json,shutil
r=Path(os.environ['RUN']);s=r/'world-origin';o=Path(os.environ['OLD'])
(s/'maps').mkdir(parents=True);(s/'probes').mkdir()
for inp in (r/'maps').glob('*.in'):
    k=inp.name.split('-')[0];g=json.loads((o/k/'navgrid.json').read_text())
    scale=g['metric_scale_est'] if '-scale.' in inp.name else 1
    head,rest=inp.read_text().split('\n',1)
    (s/'maps'/inp.name).write_text(head+' '+str(g['origin_x']*scale)+' '+str(g['origin_z']*scale)+'\n'+rest)
    shutil.copy(inp.with_suffix('.raw'),s/'maps')
a=(r/'probes/frontier_probe.cpp').read_text().replace('double r;','double r,ox,oz;').replace('>>count)','>>count>>ox>>oz)').replace('cm(nx,ny,r,0,0,255)','cm(nx,ny,r,ox,oz,255)').replace('hypot((a+0.5)*r-f.centroid.x,(b+0.5)*r-f.centroid.y)','hypot(ox+(a+0.5)*r-f.centroid.x,oz+(b+0.5)*r-f.centroid.y)')
(s/'probes/frontier_probe.cpp').write_text(a)
shutil.copy(r/'probes/frontier_probe.sh',s/'probes')
