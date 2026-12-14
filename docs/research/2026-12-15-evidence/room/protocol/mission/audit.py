from pathlib import Path
from collections import Counter
from hashlib import sha256
from statistics import median
from xml.etree import ElementTree as ET
from datetime import datetime,timezone
import json, math, re, sys, os, shutil
root=Path(os.environ['RUN'])
dst=Path('docs/research/2026-12-15-room-signal')
dst.mkdir(exist_ok=True)
def read(p):
    return json.loads(p.read_text())
def stream(p):
    return [json.loads(z) for z in p.read_text().splitlines()]
def write(p,v):
    p.write_text(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def sha(p):
    return sha256(p.read_bytes()).hexdigest()
def utc(t):
    return datetime.fromtimestamp(t/1000,tz=timezone.utc).isoformat(timespec='milliseconds')
def degrees(rad):
    return math.degrees(math.atan2(math.sin(rad),math.cos(rad)))
def metrics(rows):
    first=rows[0]['pose']
    last=rows[-1]['pose']
    dx=lambda r:r['pose']['x_m']-first['x_m']
    dy=lambda r:r['pose']['y_m']-first['y_m']
    cm=lambda r:100*math.hypot(dx(r),dy(r))
    return dict(source='gazebo_model_states_world_diagnostic_only',samples=len(rows),first=first,settled=last,
      delta_xy_cm=[round(d(rows[-1])*100,3) for d in [dx,dy]],displacement_cm=round(cm(rows[-1]),5),
      max_observed_radius_cm=round(max(map(cm,rows)),3),heading_change_deg=round(degrees(last['yaw_rad']-first['yaw_rad']),3),
      sdk_command_counter_delta=rows[-1]['sdk']-rows[0]['sdk'],stop_acknowledged=rows[-1]['stopAck'],
      armed_at_end=rows[-1]['armed'],max_sample_gap_ms=max(b['t']-a['t'] for a,b in zip(rows,rows[1:])))
world=Path('robot_runtime/scenes/furnished_room_v1.world')
objs={o.get('name') or o.findtext('name'):o for o in ET.parse(world).findall('.//world/*')}
objects={}
for name in ['wood_floor','blue_cube','orange_cube','left_wall','right_wall','rear_wall','back_wall','coffee_table','corner_sofa','bookshelf','window']:
    o=objs[name]
    x,y,z,roll,pitch,yaw=map(float,o.findtext('pose').split())
    size=o.findtext('.//geometry/box/size')
    objects[name]=[x,y,yaw]+([float(u) for u in size.split()[:2]] if size else [])
data={'world':objects,'paths':{}}
summary={'head_before_uncommitted_changes':(root/'project.head').read_text().strip(),'artifacts':str(root.relative_to(Path.cwd())),
 'scene':str(world),'scene_sha256':sha(world),'application_sha256':{},'backend':'hiwonder_sdk_qemu_v1','vendor_sdk_profile':'joystick-autogait','room_coverage':None,
 'runs':{},'screenshots':{}}
for line in (root/'adapters.sha256').read_text().splitlines():
    digest,p=line.split()
    assert digest==sha(Path(p))
    summary['application_sha256'][p]=digest
for path in ['teach_and_find/control.py','teach_and_find/sim/gazebo_device.py','teach_and_find/inference/follow_budget.py']:
    summary['application_sha256'][path]=sha(Path(path))
for name,label,host in [('trial1','slow','slow'),('trial3','normal','normal'),('forward','direct','control'),('manual','manual','control')]:
    p=root/name
    r=read(p/'result.json')
    s=[v for v in stream(p/'state.jsonl') if r['before']['t']<=v['t']<=r['settled']['t']]
    assert s[0]==r['before'] and s[-1]==r['settled'] and all(z['poseFresh'] for z in s)
    assert not s[-1]['armed'] and s[-1]['stopAck'] and s[-1]['vx']==s[-1]['yaw']==0
    assert not r['errors']
    assert not any(u['vx'] or u['yaw'] or u['armed'] for u in s if u['t']>=r.get('after',r.get('stop'))['t'])
    if r.get('final'):
        assert not r['final']['armed'] and r['final']['stopAck'] and r['final']['vx']==r['final']['yaw']==0
    out=summary['runs'][label]=dict(artifacts=name,gazebo_session=r['source'],started_utc=utc(r['started']),settled_utc=utc(r['settled']['t']),motion=metrics(s),state_log_sha256=sha(p/'state.jsonl'))
    if name=='manual':
        out.update(held_ms=r['gestures'][1]['at']-r['gestures'][0]['at'],velocity_cm_s=r['held']['vx'],forward_cm=round(r['travelCm'],3),map_state=r['afterMapping'])
        continue
    assert r['response']['code']==200 and r['response']['body']['active'] and r['finished']['active']==False
    assert sum(v['path']=='/api/waypoints/follow' for v in r['requests'])==1
    logs=[z for z in (root/(host+'.log')).read_text().splitlines() if z.startswith('[VLA step=')]
    (p/'commands.log').write_text('\n'.join(logs)+'\n')
    docs=[read(j) for j in sorted((p/'inputs').glob('*.json'))]
    assert len(logs)==len(docs)==len(r['jobs'])==r['finished']['step']
    assert len(set(d['frame_id'] for d in docs))==len(docs)
    commands=[]
    for i,(ln,doc,job) in enumerate(zip(logs,docs,r['jobs']),1):
        assert ln.startswith('[VLA step='+str(i)+' task=vlnce]') and r['text'] in ln
        assert doc['instruction']==doc['result']['instruction']==r['text']
        assert len(doc['result']['waypoints'])==10 and doc['id']==job['id'] and doc['frame_id']==job['frame']
        assert job['sha256']==doc['sha256']==sha(p/'inputs'/f'{i:02}.jpg')
        match=re.search(r'-> forward=([-0-9.]+) turn=([-0-9.]+)',ln)
        commands.append(list(map(float,match.groups())))
    cfg=read(p/('control-profile.json' if name=='forward' else 'profile.json'))
    assert cfg['revision']==r['finished']['profile_revision']
    m=read(p/'09-paused.json')
    session=m['worker']['sessions'][m['local']['default_agent_id']]
    receipts=read(p/'09-paused-receipts.json')['receipts']
    counts=Counter(e['outcome'] for e in receipts)
    assert all(e['session_id']==session['session_id'] for e in receipts)
    assert len(receipts)==m['local']['submitted_frames'] and counts['INTEGRATED']==m['local']['integrated_frames']
    if name!='forward':
        review=root/('review1' if name=='trial1' else 'review3')
        view=read(review/'end.json')
        assert view['local']['stream_state']=='paused'
        assert view['worker']['sessions'][m['local']['default_agent_id']]['session_id']==session['session_id']
        out['render_valid_depth_fraction']=read(review/'render.json')['coverage']
        data['paths'][label]=[[max(0,b['t']-r['started']),*[round(b['pose'][k],6) for k in ['x_m','y_m','yaw_rad']]] for b in s]
    out.update(configured_camera_hz=r['rgbHz'],drop_every_nth=r['dropEvery'],camera_callbacks=s[-1]['callbacks']-s[0]['callbacks'],camera_omissions=s[-1]['omitted']-s[0]['omitted'],
      instruction=r['text'],task=r['task'],response=r['response']['code'],signal_to_observed_end_ms=r['ended']-r['started'],call_limit=r['finished']['loop_limit'],steps=len(commands),
      distinct_source_frames=len({j['frame_id'] for j in docs}), waypoint_count=sum(len(j['result']['waypoints']) for j in docs),
      model_stop_count=sum(d['result']['stop'] for d in docs),reason=r['finished']['reason'],error=r['finished']['error'],
      model_median_server_ms=round(median(j['server_ms'] for j in r['jobs']),2),median_request_ms=round(median(j['roundtrip_ms'] for j in r['jobs']),2),
      proposed_normalized_drive=[{'forward':a,'turn':b,'count':num} for (a,b),num in Counter(map(tuple,commands)).items()],
      sampled_host_velocity_cm_s=sorted(set(q['vx'] for q in s)),sampled_host_yaw_rad_s=sorted(set(q['yaw'] for q in s)),
      mapping={'id':session['session_id'],'stream_cap_hz':m['local']['stream_hz'],'submitted':len(receipts),'integrated':counts['INTEGRATED'],'final_lost':counts['LOST'],'initial_tracking_misses':session['lost_count'],'keyframes':r['keyframes'],'gaussians':r['gaussians']},
      waypoint_job_ids=[j['id'] for j in docs],command_log_sha256=sha(p/'commands.log'),receipts_sha256=sha(p/'09-paused-receipts.json'))
paths={'acknowledged':'trial3/12-after','instruction':'trial3/05-query','turning':'trial3/06-follow-04','end':'trial3/07-result','map':'trial3/10-map','orbit':'review3/10-orbit','render':'trial3/11-render','slow-map':'review1/10-map','rejected':'forward/07-result','manual':'manual/02-held','stopped':'manual/03-stopped','mission':'trial3/03-mission'}
for dest,src in paths.items():
    a=root/(src+'.png');b=dst/(dest+'.png')
    shutil.copyfile(a,b)
    assert sha(a)==sha(b)
    summary['screenshots'][b.name]={'source':str(a.relative_to(root)),'sha256':sha(b)}
write(root/'trajectory.json',data)
write(dst/'evidence.json',summary)
for label,v in summary['runs'].items():
    print(label,v['motion']['displacement_cm'],v['motion']['max_observed_radius_cm'],v['motion']['heading_change_deg'],v.get('mapping'),v.get('proposed_normalized_drive'))
