"""No action sink. Drive the native WebSocket service, with paired image identities."""
import sys,json,time,hashlib,base64
from websockets.sync.client import connect
p=json.load(sys.stdin);url='ws://127.0.0.1:18565'
for ci,c in enumerate(p['cases']):
    key=c['key'];query=p['queries'][key]
    with connect(url,open_timeout=6,close_timeout=1,proxy=None) as ws:
        def request(action,data):
            ws.send(json.dumps(dict(action=action,data=data)))
            res=json.loads(ws.recv(timeout=40))
            assert res['action']==action and res['data']['rc']==0,str(res)[:240]
            return res['data']
        login=request('login',{'clientId':f'scout-room-research-{ci}'})
        assert (login['task'],login['horizon'],login['waypoint_dt_s'])==('vlnce',10,0.1)
        request('reset',{'camera':'pinhole'})
        n=len(c['ids'])
        for j,i in enumerate(c['ids'],1):
            rec=p['frames'][str(i)]
            assert hashlib.sha256(base64.b64decode(rec['image'])).hexdigest()==rec['sha']
            active=j==n or c['query_every'] and (n-j)%c['query_every']==0
            t=time.monotonic()
            reply=request('next',{'seq':j,'image':rec['image'],'instruction':query if active else ''})
            ms=(time.monotonic()-t)*1000
            assert reply['seq']==j
            if active:assert len(reply['actions']['actions'])==10 and reply['actions']['step']==j
            else:assert 'actions' not in reply
            print(json.dumps(dict(case=ci,clip=c['clip'],kind=c['kind'],key=key,seq=j,frame=i,sha=rec['sha'],action=bool(active),wire_ms=round(ms,2),reply=reply)),flush=True)
