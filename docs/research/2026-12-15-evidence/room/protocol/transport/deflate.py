from pathlib import Path
import os,time,hashlib,asyncio,json,base64
from websockets.asyncio.client import connect
r=Path(os.environ['RUN'])
d=[json.loads(v) for v in (r/'latency.jsonl').read_text().splitlines() if json.loads(v)['kind']=='sequence']
assert len(d)==64
frames=[json.loads(s) for s in (r/'rgb2/frames.jsonl').read_text().splitlines()]
q=(r/'forward.txt').read_text().strip()
data=[]
for j,l in enumerate(d,1):
    i=l['index']; f=frames[i]; b=(r/'rgb2'/f'{i:04}.jpg').read_bytes()
    assert f['sha']==l['sha']==hashlib.sha256(b).hexdigest() and i==138+j
    data.append(((f['stamp']-frames[139]['stamp'])/1e9,b))
t=time.monotonic
async def session(trial,out):
    def save(**kw):print(json.dumps(dict(trial=trial,**kw)),file=out,flush=True)
    async with connect('ws://127.0.0.1:18589',open_timeout=10,close_timeout=.25,max_queue=6,proxy=None,compression="deflate" if trial in [2,3,6] else None) as c:
        save(kind='transport',extensions=c.response.headers.get('Sec-WebSocket-Extensions'))
        for action,params in [('login',{'clientId':'scout-room-paced'}),('reset',{'camera':'pinhole'})]:
            await c.send(json.dumps(dict(action=action,data=params)))
            msg=json.loads(await asyncio.wait_for(c.recv(),5))
            assert msg['action']==action and msg['data']['rc']==0
            save(kind=action,result=msg['data'])
        inflight={}
        async def send():
            for j,(rel,b) in enumerate(data,1):
                target=t0+rel
                await asyncio.sleep(max(0,target-t()))
                raw=json.dumps(dict(action='next',data=dict(seq=j,image=base64.b64encode(b).decode(),instruction=q if d[j-1]['query'] else '')))
                now=t()
                if len(inflight)>=6 or now-target>.05:raise RuntimeError(f'saturation or slip at {j} {len(inflight)} {now-target}')
                inflight[j]=now
                save(kind='send',seq=j,sha=d[j-1]['sha'],scheduled_s=rel,slip_ms=(now-target)*1000,pending=len(inflight))
                await asyncio.wait_for(c.send(raw),.09)
        async def recv():
            for j,row in enumerate(d,1):
                target=t0+data[j-1][0]
                msg=json.loads(await asyncio.wait_for(c.recv(),max(.001,target+1-t())))
                now=t()
                v=msg['data']
                assert msg['action']=='next' and v['rc']==0 and v['seq']==j and j in inflight
                dt=(now-inflight.pop(j))*1e3
                equal=all(v.get(k)==row['result'].get(k) for k in ('actions','stop','raw_text','waypoint_dt_s','visible'))
                save(kind='response',seq=j,ms=(now-target)*1e3,wire=dt,query=row['query'],equal=equal,result=v)
                if now-target>=1 or not equal:raise RuntimeError(f'late or different prediction at {j}')
        t0=t()
        async with asyncio.TaskGroup() as g:
            g.create_task(send());g.create_task(recv())
        assert not inflight
        save(kind='complete',elapsed=t()-t0)
async def main():
    fails=0
    with (r/'deflate.jsonl').open('x') as out:
        for i in range(1,7):
            try:await session(i,out);print(i,'done',flush=True)
            except Exception as e:
                import traceback
                traceback.print_exc()
                print(json.dumps(dict(trial=i,kind='failure',error=repr(e))),file=out,flush=True)
                fails+=1
    if fails:raise SystemExit(1)
asyncio.run(main())
