from pathlib import Path
import os,shutil,xml.etree.ElementTree as ET
r=Path(os.environ['RUN'])
params={q.get('name'):float(q.get('value')) for q in ET.parse('.upstream/room-explore-ros1/explore/launch/explore.launch').findall('.//param') if q.get('name') in ('potential_scale','gain_scale','min_frontier_size')}
assert params==dict(potential_scale=3,gain_scale=1,min_frontier_size=.75)
root=r/'launch'
(root/'maps').mkdir(parents=True)
(root/'probes').mkdir()
for b in (r/'world-origin',r/'transfer/world-origin'):
    for f in (b/'maps').glob('*'):
        if f.suffix in ['.in','.raw']:shutil.copy(f,root/'maps')
a=(r/'world-origin/probes/frontier_probe.cpp').read_text().replace('cm,0.001,1.0,0.5','cm,3.0,1.0,0.75')
assert 'cm,3.0,1.0,0.75' in a
(root/'probes/frontier_probe.cpp').write_text(a)
shutil.copy(r/'transfer/world-origin/probes/frontier_probe.sh',root/'probes')
