"""Paired control analysis, never sends commands to a runtime."""
import os,sys,json,math,hashlib,time,ast
from pathlib import Path
import numpy as np
from teach_and_find.sim.gazebo_device import gazebo_console_settings
from teach_and_find.control import ControlGate
from teach_and_find.errors import AssistantError
from teach_and_find.waypoints import waypoints_to_drive
from vln_mujoco.mpc import MpcTracker
from lightnav.velocity import first_waypoint_to_velocity_cmd
from joystick import original_joystick
r=Path(os.environ['RUN']);old=Path(os.environ['OLD'])
profile=json.load(open(r/'probes/six.json'))['profile']
cfg=gazebo_console_settings(profile,r/'unused','127.0.0.1',18794,18093,4.,4.,command_lease_s=4.)
# Isolate the author's unmodified pure selection function from the heavyweight Habitat imports.
file=Path('.upstream/follow-lightnav05/src/lightnav/habitat/policy.py')
part=ast.parse(file.read_text());part.body=[node for node in part.body if getattr(node,'name','')=='select_action_waypoint']
exec(compile(part,str(file),'exec'))
vmax=cfg.mobile.manual_speed_cm_s/100;wmax=cfg.mobile.manual_yaw_rate_rad_s
def gate(pair,release_if_zero=False):
    g=ControlGate(cfg)
    owner='diagnostic';ep=g.arm(owner,g.challenge(),ready=True)
    try:
        if release_if_zero and pair[0]==pair[1]==0:
            g.release(owner,ep,1);return 'RELEASE'
        act=g.drive(owner,ep,1,g.challenge(),*pair,ready=True)
        return [act.vx_cm_s,act.yaw_rate_rad_s]
    except AssistantError as exc:return exc.code
    finally:g.stop('end_probe')
def mpc(t,wp):
    # This is a single, rest-to-first-command diagnostic. Body path, capture
    # and current frame coincide. No pretend pose history or measured tracking.
    t.reset();t.set_body_path(wp,[0,0,0]);t.submit([0,0,0])
    start=time.monotonic()
    while (answer:=t.poll()) is None:
        if time.monotonic()-start>5:raise TimeoutError('MPC failed to answer')
        time.sleep(.001)
    if t.error:raise RuntimeError(t.error)
    return [float(x) for x in answer]
def evaluate(wp,stop,full=False):
    control=waypoints_to_drive(wp,stop)
    vx,w,events=original_joystick(*control)
    digital=[vx/(vmax*100),round(w/wmax)]
    yaw_only=[control[0],digital[1]]
    a={'end':wp[-1],'stop':stop,'axes':control,'current_gate':'MODEL_STOP' if stop else gate(control),
       'both_gate':'MODEL_STOP' if stop else gate(digital,True),
       'yaw_only_gate':'MODEL_STOP' if stop else gate(yaw_only,True)}
    if full:
        wi,p=select_action_waypoint(np.array(wp))
        raw=first_waypoint_to_velocity_cmd(p,.1,(0.,2.5),(-300.,300.))['action_args']
        a.update(joystick_events=events,habitat_step=wi,habitat_normalized=raw,
                 habitat_mps_radps=[1.25*(1+raw['linear_velocity']),math.radians(300*raw['angular_velocity'])],
                 objectnav_mpc=mpc(objectnav,wp),puppy_limits_mpc=mpc(puppy,wp))
    return a
def archive():
    for trial in ['trial1','trial3','forward']:
        for file in sorted((old/trial/'inputs').glob('*.json')):
            d=json.load(open(file));h=hashlib.sha256(file.with_suffix('.jpg').read_bytes()).hexdigest()
            a=evaluate(d['result']['waypoints'],d['result']['stop'],full=True)
            yield {'origin':trial,'id':d['id'],'frame_id':d['frame_id'],'sha':h,'proposal':a}
def paired():
    plan=json.load(open(r/'paired-plan.json'))
    rows=[json.loads(line) for line in (r/'paired-results.jsonl').read_text().splitlines()]
    assert len(rows)==sum(len(c['ids']) for c in plan['cases'])
    for i,c in enumerate(plan['cases']):
        group=[d for d in rows if d['case']==i]
        assert [item['frame'] for item in group]==c['ids']
        for j,d in enumerate(group,1):
            assert d['seq']==j and plan['frames'][str(d['frame'])]['sha']==d['sha']
            if not d['action']:continue
            res=d.pop('reply')
            a=evaluate(res['actions']['actions'],res['stop'],full=d['kind'] in ('snapshot','history'))
            yield {**d,'ms':res['latency_ms'],'mean_action':res.get('pointing'),'proposal':a}
if __name__=='__main__':
    objectnav=MpcTracker();puppy=MpcTracker(v_max=vmax,w_max=wmax)
    try:
        a=list(archive());(r/'archive-analysis.json').write_text(json.dumps(a,indent=2)+'\n')
        print('archive',len(a),a[-1]['proposal'])
        if len(sys.argv)>1:
            p=list(paired());print('rs',len(p))
            (r/'paired-analysis.json').write_text(json.dumps(p,indent=2)+'\n')
    finally:
        puppy.close();objectnav.close()
