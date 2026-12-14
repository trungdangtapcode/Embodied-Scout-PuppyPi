from pathlib import Path
import os,json,time,math
from websockets.sync.client import connect
from lightnav.embodiment import check_prior
from teach_and_find.config import WaypointSettings
from teach_and_find.inference.lightnav import LightNavWebSocket
r=Path(os.environ['RUN']);s=r/'research'
m=json.load(open(s/'tokenizer.json'))
e=json.load(open(s/'eval_config.json'))['tasks']['vlnce']['embodiment']
p=json.load(open(r/'probes/six.json'))['profile']
cases={'default':e,'linear_only':{**e,'max_lin_vel_mps':p['manual_speed_cm_s']/100},'yaw_only':{**e,'max_ang_vel_radps':p['manual_yaw_rad_s']}}
cases['both']={**cases['linear_only'],'max_ang_vel_radps':p['manual_yaw_rad_s']}
url='ws://127.0.0.1:18589'
out={}
for name,e in cases.items():
    with connect(url,open_timeout=10,close_timeout=.5,proxy=None) as ws:
        def req(action,data):
            ws.send(json.dumps(dict(action=action,data=data)));reply=json.loads(ws.recv(timeout=10));assert reply['action']==action;return reply['data']
        try:check_prior(e,m);verdict='valid'
        except ValueError as exc:verdict=str(exc)
        d={'body':e,'check_prior':verdict,'login':req('login',{'clientId':'puppy-research-body'}),'reset':req('reset',{'camera':'pinhole','embodiment':e})}
        out[name]=d
        print(name,verdict,d['reset'])
(r/'body.json').write_text(json.dumps(out,indent=2)+'\n')
inp=Path(os.environ['OLD'])/'forward/inputs/01'
old=json.loads(inp.with_suffix('.json').read_bytes())['result']
w=LightNavWebSocket(WaypointSettings(),worker_url=url)
new=w.infer(inp.with_suffix('.jpg').read_bytes(),old['instruction'])
(r/'replay-original.json').write_text(json.dumps(new,indent=2)+'\n')
print('identical:',old['waypoints']==new['waypoints'],old['raw_text']==new['raw_text'],new['waypoints'][0],new['waypoints'][-1])
