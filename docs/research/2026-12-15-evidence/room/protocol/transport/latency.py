from pathlib import Path
from base64 import b64encode
import os,json,time,hashlib
from websockets.sync.client import connect
from teach_and_find.config import WaypointSettings
from teach_and_find.inference.lightnav import LightNavWebSocket,_request
r=Path(os.environ['RUN'])
url='ws://127.0.0.1:18589'
w=LightNavWebSocket(WaypointSettings(),worker_url=url)
prompt=(r/'forward.txt').read_text().strip()
t=time.monotonic
f = (r/'latency.jsonl').open('x')
def record(**d):
    print(json.dumps(d),file=f,flush=True)
def start():
    now=t()
    c=connect(url,open_timeout=10,close_timeout=.25,max_size=w.settings.max_response_bytes,proxy=None)
    l=_request(c,'login',{'clientId':'scout-waypoints'},now+10)
    assert (l['horizon'],l['waypoint_dt_s'],l['task'])==(10,.1,'vlnce')
    record(kind='login',ms=1000*(t()-now),result=l)
    return c
def send(c,j,jpeg,q,reset):
    before=t()
    if reset:_request(c,'reset',{'camera':'pinhole'},before+10)
    after=t()
    res=_request(c,'next',{'seq':j,'image':b64encode(jpeg).decode('ascii'),'instruction':q},before+10)
    assert res['seq']==j
    if q:assert res['actions']['step']==j
    return res,1000*(after-before)
frames=[json.loads(s) for s in (r/'rgb2/frames.jsonl').read_text().splitlines()]
def rgb(i):
    data=(r/'rgb2'/f'{i:04}.jpg').read_bytes()
    assert hashlib.sha256(data).hexdigest()==frames[i]['sha']
    return data
with start() as c:
    for j,i in enumerate(range(139,199,6)):
        jpeg=rgb(i)
        a=None
        for mode in (['full','reuse'] if j%2==0 else ['reuse','full']):
            now=t()
            if mode=='full':
                res=w._exchange(10,jpeg,prompt)
                reset=None
            else:
                res,reset=send(c,1,jpeg,prompt,True)
            ms=1000*(t()-now)
            prediction=(res['actions'],res['stop'],res['raw_text'])
            record(kind=mode,index=i,sha=frames[i]['sha'],ms=ms,reset_ms=reset,result=res)
            print(mode,i,round(ms),round(res['latency_ms']),a is None or a==prediction,flush=True)
            assert a is None or a==prediction
            a=prediction
with start() as c:
    _request(c,'reset',{'camera':'pinhole'},t()+10)
    t0=t()
    for j,i in enumerate(range(139,203),1):
        data=rgb(i)
        query=prompt if (64-j)%5==0 else ''
        now=t()
        res,_=send(c,j,data,query,False)
        record(kind='sequence',index=i,sha=frames[i]['sha'],query=bool(query),ms=1000*(t()-now),total=1000*(t()-t0),result=res)
    print('64 requests total',round(t()-t0,3),flush=True)
