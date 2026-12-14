from pathlib import Path
import json,os,math
from collections import Counter
import actions as m
from joystick import original_joystick
r=Path(os.environ['RUN'])
def projection(u,v):
    initial=u[2]
    final=initial+math.atan2(math.sin(v[2]-initial),math.cos(v[2]-initial))
    return [(v[0]-u[0])*math.cos(a)+(v[1]-u[1])*math.sin(a) for a in (initial,(initial+final)/2,final)]
def check(d,wp):
    a=d['proposal']
    if a['stop']: return dict(stop=True)
    inc=[projection(u,v) for u,v in zip([[0.,0.,0.]]+wp[:-1],wp)]
    assert len(inc)==10
    z=m.mpc(tracker,wp)
    v,w,_=original_joystick(z[0]/m.vmax,z[1]/m.wmax)
    test=m.gate((v/(m.vmax*100),round(w/m.wmax)),True)
    return dict(stop=False,increments=inc,mpc=z,mpc_gate=test,both_gate=a['both_gate'],yaw_only_gate=a['yaw_only_gate'],original_gate=a['current_gate'],axes=a['axes'])
tracker=m.MpcTracker(v_max=m.vmax,w_max=m.wmax)
rows=[]
try:
    cases=[d for d in map(json.loads,(r/'paired-results.jsonl').read_text().splitlines()) if d['action']]
    for item,d in zip(cases,json.load(open(r/'paired-analysis.json')),strict=True):
        assert all(item[k]==d[k] for k in ('case','frame','seq','sha'))
        p=item['reply']['actions']['actions']
        q=check(d,p)
        rows.append({k:item[k] for k in ('case','clip','key','kind','frame','seq','sha')}|q)
        if not q['stop'] and (q['axes'][0]<0 or item['kind']=='snapshot' and item['key']=='forward'):
            print(item['case'],item['key'],q['axes'],[round(v,4) for v in z] if (z:=q['mpc']) else '-',q['mpc_gate'],[round(min(v),5) for v in zip(*q['increments'])])
    print(Counter('stop' if q['stop'] else str(q['mpc_gate']) for q in rows))
    print('identical',sum(q['mpc_gate']==q['both_gate'] for q in rows if not q['stop']))
    (r/'heading.json').write_text(json.dumps(rows,indent=2)+'\n')
finally:
    tracker.close()
