"""Build same-endpoint frame series from the operator's ROS camera. No resampling pixels."""
import os,json,base64,hashlib
from pathlib import Path
r=Path(os.environ['RUN'])
records=[json.loads(a) for a in (r/'rgb2/frames.jsonl').read_text().splitlines()]
qs={'forward':(r/'forward.txt').read_text().strip(),'explore':(r/'instruction.txt').read_text().strip(),
    'left':'Turn left in place.', 'right':'Turn right in place.',
    'stop':'Stop now. Do not move.', 'blue':'Go to the blue cube on the left and stop in front of it.',
    'red':'Go to the red cube straight ahead and stop in front of it.'}
clips={'turns':list(range(66,130)), 'walk':list(range(139,203))}
cases=[]
for clip,indices in clips.items():
    assert len(indices)==64
    gaps=[(records[b]['stamp']-records[a]['stamp'])/1e6 for a,b in zip(indices,indices[1:])]
    assert all(95<=ms<=105 for ms in gaps)
    print(clip,len(set(records[i]['sha'] for i in indices)),min(gaps),sum(gaps),max(gaps))
    for key in qs:
        for kind,frames in [('snapshot',indices[-1:]),('history',indices),('sparse',indices[3::5])]:
            assert frames[-1]==indices[-1]
            cases.append(dict(clip=clip,key=key,kind=kind,ids=frames,query_every=0))
    for key in ('forward','explore'):
        cases.append(dict(clip=clip,key=key,kind='buffered',ids=indices,query_every=5))
        # Query the exact matching images without history as a paired control.
        for i in indices[3::5]:
            cases.append(dict(clip=clip,key=key,kind='single',ids=[i],query_every=0))
probes={'queries':qs,'cases':cases,'frames':{str(i):records[i] for ids in clips.values() for i in ids}}
(r/'paired-plan.json').write_text(json.dumps(probes,indent=2)+'\n')
for key,record in probes['frames'].items():
    b=(r/'rgb2'/f"{int(key):04d}.jpg").read_bytes();assert hashlib.sha256(b).hexdigest()==record['sha']
    record['image']=base64.b64encode(b).decode()
(r/'paired-requests.json').write_text(json.dumps(probes))
