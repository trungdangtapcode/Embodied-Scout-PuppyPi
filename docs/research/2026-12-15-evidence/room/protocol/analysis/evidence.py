"""Write the measurement ledger from original files only. No simulation or inference."""
from pathlib import Path
from datetime import datetime
from collections import Counter
from statistics import median
import math,json,os,hashlib,re
r=Path(os.environ['RUN']);old=Path(os.environ['OLD']);dest=Path('docs/research/2026-12-15-room-navigation-study')
def rd(f):return json.loads(Path(f).read_bytes())
def rows(f):return [json.loads(x) for x in Path(f).read_text().splitlines()]
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
def ts(s):return datetime.fromisoformat(s).timestamp()*1000
def stats(v):
    if not v:return None
    return {k:round(fun(v),3) for k,fun in zip(('n','min','median','max'),(len,min,median,max))}
def fmt(data):
    if type(data)==float:return round(data,6)
    if isinstance(data,dict):return {k:fmt(v) for k,v in data.items()}
    if isinstance(data,(list,tuple)):return [fmt(x) for x in data]
    return data
ids={'livebase':'baseline','both1':'dual1','both2':'dual2','turn1':'yaw1','turn2':'yaw2','both3':'dual3','both4':'dual4','turn3':'yaw3'}
def e2e(n,sim):
    f=r/n
    d=rd(f/'result.json');m=d['motion'];a=m['start']['pose'];b=m['finish']['pose']
    dx=b['x_m']-a['x_m'];dy=b['y_m']-a['y_m'];c=math.cos(a['yaw_rad']);s=math.sin(a['yaw_rad'])
    log=(r/(sim+'.log')).read_text()
    events=lambda key:[json.loads(k.split('] ',1)[1]) for k in log.splitlines() if k.startswith('['+key+'] ')]
    app=[s for s in log.splitlines() if re.match('Gazebo study (digital|turnonly) app ',s)]
    submits=events('SUBMIT');accepts=events('ACCEPT')
    if n in ('livebase','both1'):assert not app and not submits and not accepts
    else:
        assert app and app[-1].split()[-1]==sha(r/app[-1].split()[2]/'waypoints.py')
        assert [x['job'] for x in accepts]==[x['job'] for x in submits]
        assert [x['job'] for x in submits]==[item['id'] for item in d['jobs'][:len(submits)]]
    state=rows(f/'state.jsonl')
    prof=rd(f/'control-profile.json')['settings']
    simrec=rd(r/'probes'/(sim+'.json')); sdk=rd(r/'probes'/(sim+'.sdk.json'))
    assert d['source'] in simrec['container_name'] and simrec['profile']['backend']=='hiwonder_sdk_qemu_v1'
    assert sdk['profile_key']=='joystick-autogait'
    assert d['backend']['model']=='LightNav-0.5' and d['backend']['task']=='vlnce'
    assert d['response']['code']==200 and len([p for p in d['requests'] if p['path']=='/api/waypoints/follow'])==1
    assert d['walkthrough']=='completed' and not d['errors'] and d['final']['stopAck'] and d['final']['vx']==d['final']['yaw']==0
    jobs=[]
    for h in d['jobs']:
        q=f/'inputs'/h['key'];j=rd(q.with_suffix('.json'))
        assert j['sha256']==h['sha256']==sha(q.with_suffix('.jpg'))
        assert h['frame']==j['frame_id'] and h['id']==j['id'] and j['instruction']==d['text']
        assert len(j['result']['waypoints'])==10
        ac=next((x for x in accepts if x['job']==h['id']),None)
        sub=next((x for x in submits if x['job']==h['id']),None)
        jobs.append(dict(id=h['id'],frame=h['frame'],sha256=h['sha256'],age_at_admission_ms=1000*j['source_age_s'],call_ms=h['roundtrip_ms'],server_ms=h['server_ms'],accepted_epoch_s=ac['t'] if ac else None,accepted_after_capture_ms=ac['t']*1000-ts(j['captured_at']) if ac else None,submitted_axes=sub['axes'] if sub else None,endpoint=h['endpoint'],first=j['result']['waypoints'][0],stop=h['stop']))
    st=d.get('sentStop')
    stop=None
    if st:
        post=next(k['t'] for k in d['requests'] if k['path']=='/api/stop')
        first=next(x for x in state if x['t']>=st and x['stopAck'] and x['vx']==x['yaw']==0 and not x['armed'])
        assert len(accepts)==2 and [h['id'] for h in jobs][-1] not in {x['job'] for x in accepts}
        stop=dict(positive_to_click_ms=st-d['mobileAt'],click_to_post_ms=post-st,click_to_first_observed_zero_ack_ms=first['t']-st,click_to_follow_end_ms=d['finished']['updated_at']*1000-st,after_zero_samples=sum(x['t']>first['t'] for x in state),after_zero_window_ms=state[-1]['t']-first['t'],after_zero_nonzero=sum((x['vx']!=0 or x['yaw']!=0) for x in state if x['t']>first['t']),after_stop_submits=sum(x['t']*1000>post for x in submits))
    wp=rd(f/'09-paused.json')['worker'];sess=wp['sessions']['puppypi_1'];grid=rd(f/'navgrid.json')
    assert sess['state']=='PAUSED' and grid['map_id']==wp['map_id'] and wp['device']=='cuda:0'
    v=rd(f/'04-map-initial.json')['worker']['sessions']['puppypi_1']['pose'];p=sess['pose']
    est=math.hypot(p['x']-v['x'],p['z']-v['z'])*grid['metric_scale_est']*100
    receipts=rd(f/'09-paused-receipts.json')['receipts']
    return dict(case=n,role=app[0].split()[2] if app else ('launcher_only_injection_failed' if n=='both1' else 'stock'),simulator=d['source'],experiment_launcher=sim,variant_sha256=app[-1].split()[-1] if app else None,host_pid=int(app[-1].split()[4]) if app else None,container_ids=[l.split(' ')[0] for l in (r/(n+'.containers')).read_text().splitlines()],pose_trace_sha256=sha(f/'poses.jsonl'),record_sha256=sha(f/'result.json'),api_http=d['response']['code'],budget_per_target=prof['vla']['max_loops_per_target'],attempts=d['finished']['step'],accepted=len(accepts),end=d['finished']['reason'],zero_ack=d['final']['stopAck'],forward_cm=(dx*c+dy*s)*100,left_cm=(dy*c-dx*s)*100,distance_cm=m['distance_from_start_cm'],yaw_deg=m['yaw_delta_deg'],drift_cm_between_late_reads=m['settled_cm'],body_samples=m['samples'],observed_positive_host_vx=sorted(set(e['vx'] for e in state if e['vx']>0)),manual_stop=stop,jobs=jobs,world=dict(id=wp['map_id'],instance=wp['map_instance_id'],submitted=d['mapAfter']['submitted_frames'],integrated=d['mapAfter']['integrated_frames'],lost=sess['lost_count'],rate=d['mapAfter']['integrated_fps'],keyframes=d['keyframes'],gaussians=d['gaussians'],render_valid_fraction=d['renderCoverage'],camera_planar_estimate_cm=est,source_receipts=Counter(v['outcome'] for v in receipts),map_sha256=sha(f/'navgrid.json')))
def manual(key):
    m=rd(r/key/'result.json');assert not m['errors']
    rr=rows(r/('rgb'+key[-1])/'frames.jsonl')
    d=[(b['stamp']-a['stamp'])/1e6 for a,b in zip(rr,rr[1:])]
    return dict(case=key,source=m['source'],record_sha256=sha(r/key/'result.json'),frames=len(rr),gaps_ms=stats(d),within95_105=sum(95<=z<=105 for z in d),actions=[{k:c[k] for k in ('direction','turnDeg','heldMs','travelCm','leftCm','displacementCm')}|{'ack':c['settled']['stopAck']} for c in m['actions']])
def trials():
    app=[e2e(k,v) for k,v in ids.items()]
    for x in app:
        z=x['manual_stop']
        print(x['case'],x['role'],x['end'],x['accepted'],*[round(x[k],2) for k in ['forward_cm','left_cm','yaw_deg']],round(x['world']['camera_planar_estimate_cm'],1),x['observed_positive_host_vx'],round(z['click_to_first_observed_zero_ack_ms']) if z else '-')
    a=[j for m in app for j in m['jobs'] if j['accepted_epoch_s']]
    print('on accepted',stats([j['accepted_after_capture_ms'] for j in a]),stats([j['call_ms'] for j in a]),stats([j['server_ms'] for j in a]))
    return app
if __name__=='__main__':print(manual('manual1'));print(manual('manual2'));trials()
