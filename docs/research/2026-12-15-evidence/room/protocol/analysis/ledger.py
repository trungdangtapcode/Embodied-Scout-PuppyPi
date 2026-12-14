from evidence import *
def transport():
    data=rows(r/'latency.jsonl')
    by=lambda k:[t for t in data if t['kind']==k]
    packet=lambda t:[t['result'][k] for k in ('actions','raw_text','stop','waypoint_dt_s')]
    for a,b in zip(by('full'),by('reuse'),strict=True):
        assert a['sha']==b['sha'] and packet(a)==packet(b)
    out={k:{'ms':stats([d['ms'] for d in by(k)]),'above_1s':sum(d['ms']>=1000 for d in by(k)),'server_ms':stats([d['result']['latency_ms'] for d in by(k) if 'latency_ms' in d['result']])} for k in ('login','full','reuse','sequence')}
    out['paired_ms']=[dict(index=a['index'],sha=a['sha'],new_ms=a['ms'],reuse_ms=b['ms'],equal=packet(a)==packet(b)) for a,b in zip(by('full'),by('reuse'))]
    out['stream_total_ms']=by('sequence')[-1]['total']
    out['stream_queries']=sum(x['query'] for x in by('sequence'))
    out['wire_study']=[]
    for key in ('paced','remote-paced','deflate','pipe'):
        records=rows(r/(key+'.jsonl'))
        for i in sorted({t['trial'] for t in records}):
            sel=[t for t in records if t['trial']==i]
            recv=[v for v in sel if v['kind']=='response']
            sent=[v for v in sel if v['kind']=='send']
            assert all(x['equal'] for x in recv)
            assert all(s['sha']==by('sequence')[s['seq']-1]['sha'] for s in sent)
            end=sel[-1]
            if end['kind']=='complete':assert len(sent)==len(recv)==64
            else:assert end['kind']=='failure'
            out['wire_study'].append(dict(transport=key,trial=i,negotiated_deflate=bool(sel[0]['extensions']) if key=='deflate' else None,peak_unacked=max(v['pending'] for v in sent),sent=len(sent),received=len(recv),query_response_ms=stats([t['ms'] for t in recv if t['query']]),max_admission_slip_ms=max(t['slip_ms'] for t in sent),result=end['kind'],elapsed_s=end.get('elapsed'),failure=end.get('error')))
    return out
def cmd(gate):
    if type(gate)==str:return gate
    f,w=gate
    return ('forward' if f>0 else 'reverse' if f<0 else '')+('_' if f and w else '')+('left' if w>0 else 'right' if w<0 else '')
def model():
    original=rd(old/'forward/inputs/01.json');again=rd(r/'replay-original.json');archive=rd(r/'archive-analysis.json')
    assert archive[-1]['sha']==sha(old/'forward/inputs/01.jpg') and archive[-1]['id']==original['id']
    assert all(original['result'][k]==again[k] for k in ('waypoints','raw_text','stop','instruction'))
    plan=rd(r/'paired-plan.json');stream=rows(r/'paired-results.jsonl')
    a=rd(r/'paired-analysis.json');c=rd(r/'heading.json')
    variants={k:Counter(cmd(v['proposal'][k]) for v in a) for k in ('current_gate','both_gate','yaw_only_gate')}
    variants['mpc_digital']=Counter(cmd(v['mpc_gate']) if not v['stop'] else 'MODEL_STOP' for v in c)
    samples=[];counter=[]
    for n,(x,y,z) in enumerate(zip(a,c,(u for u in stream if u['action']),strict=True)):
        assert x['sha']==y['sha']==z['sha'] and x['seq']==z['seq']
        b=x['proposal'];h=plan['frames'][str(x['frame'])]
        assert b['end']==z['reply']['actions']['actions'][-1] and b['stop']==y['stop']
        v={k:x[k] for k in ['case','clip','frame','seq','key','kind']}
        v.update(endpoint=b['end'],stop=b['stop'],axes=b['axes'],gate=cmd(b['current_gate']),digital=cmd(b['both_gate']),yaw_only=cmd(b['yaw_only_gate']),mpc_digital='MODEL_STOP' if y['stop'] else cmd(y['mpc_gate']))
        if b['axes'][0]<0:
            counter.append(dict(**v,sha=z['sha'],points=z['reply']['actions']['actions'],increments_m=y['increments'],mpc_initial=y['mpc']))
        samples.append(v)
    pairs={}
    for key in ['forward','explore']:
        q={}
        for kind in ['single','buffered']:
            v=[item for item in samples if item['kind']==kind and item['key']==key]
            q[kind]=Counter(s['digital'] for s in v)
            assert len(v)==26
            if kind=='single':ix=[u['frame'] for u in v]
            else:assert ix==[u['frame'] for u in v]
        pairs[key]=q
    clips={}
    for name in ('turns','walk'):
        ix=next(c['ids'] for c in plan['cases'] if c['clip']==name and c['kind']=='history')
        X=[plan['frames'][str(i)] for i in ix];dt=[(b['stamp']-a['stamp'])/1e6 for a,b in zip(X,X[1:])]
        assert all(sha(r/'rgb2'/f'{i:04}.jpg')==u['sha'] for i,u in zip(ix,X))
        clips[name]=dict(first=ix[0],last=ix[-1],image_digests=len({u['sha'] for u in X}),gaps_ms=stats(dt),duration_ms=sum(dt))
    return dict(prompts=plan['queries'],clips=clips,old_forward=archive[-1]|{'points':again['waypoints'],'tokens_and_poses_equal':True,'prompt':again['instruction']},old_by_origin={origin:Counter(cmd(x['proposal']['current_gate']) for x in archive if x['origin']==origin) for origin in ('trial1','trial3','forward')},body_resets=rd(r/'body.json'),next_requests=len(stream),non_empty_queries=len(samples),distinct_source_frames=len({x['sha'] for x in a}),outcomes=variants,same_mpc_and_digital=sum(s['digital']==s['mpc_digital'] and not s['stop'] for s in samples),pairs=pairs,negative_examples=counter,queries=samples)
def maps():
    info=[]
    for m in rd(r/'validated.json'):
        k=m['case'];policy=m['policy'];base=r if k in ('trial1','trial3') else r/'transfer'
        G=rd(base/'maps'/(k+'.json'))
        grid=G['nominal' if policy=='nominal' else 'scale_sensitivity']
        sl=rd((old if base==r else r)/k/'navgrid.json')
        assert G['grid_sha256']==sha((old if base==r else r)/k/'navgrid.json')
        cl=m['upstream']
        def stats(k):
            elems=[i[k] for i in cl];vv=[v['validation'] for v in elems if 'validation' in v]
            return dict(navfn_found=len(vv),navfn_no_contact=sum(not z['contact'] for z in vv),navfn_edge_or_vertex_only=sum(bool(z['contact']) and not z['interior'] for z in vv),navfn_interior=sum(bool(z['interior']) for z in vv),astar_found=sum('steps' in v['astar'] for v in elems),astar_known_disc=sum(bool(v['astar'].get('full_disc')) for v in elems))
        launch=(r/'launch/maps'/(k+'-'+policy+'.ros')).read_text().splitlines()
        out={name:value for name,value in m.items() if name not in ('scout','upstream')}
        out.update(width=sl['width'],height=sl['height'],camera_pose=G['camera_pose'],instance=G['instance'],metric_scale_est=G['metric_scale_est'],grid_sha256=G['grid_sha256'],marker_unknown=sum(v['cell']==-1 for v in grid['markers']),marker_boundary=sum(v['boundary'] for v in grid['markers']),marker_connected=sum(v['reachable'] for v in grid['markers']),assigned=next((m for m in grid['markers'] if m['assigned']),None),upstream_clusters=len(cl) if m['seed_cost']==0 else None,launch_clusters=sum(k.startswith('upstream ') for k in launch) if m['seed_cost']==0 else None,centroids=stats('centroid'),adjacent=stats('adjacent'),top_candidate=cl[0] if cl else None)
        if cl:
            out['top_candidate']['adjacent']['astar'].pop('ms',None)
        info.append(out)
    return info
def sources():
    import subprocess
    srcs={}
    upstream={'room-networkx':('BSD-3-Clause',['LICENSE.txt','networkx/algorithms/shortest_paths/astar.py','networkx/generators/lattice.py']),'room-explore-ros1':('BSD',['explore/src/frontier_search.cpp','explore/src/explore.cpp','explore/launch/explore.launch']),'room-navigation-ros1':('BSD package metadata',['costmap_2d/src/costmap_2d.cpp','navfn/src/navfn.cpp','navfn/test/path_calc_test.cpp','navfn/test/willow_costmap.pgm']),'room-active-neural-slam':('MIT',['README.md','main.py','LICENSE']),'room-l3mvn':('No root license found. Review only.',['main_llm_zeroshot.py','model.py','pretrained_models/llm_model.pt']),'follow-lightnav05':('LightNav-0.5 Model License',['LICENSE','docs/PROTOCOL.md','src/lightnav/cli/ws_client.py','src/lightnav/serving/ws_server.py','src/lightnav/serving/service.py','src/lightnav/embodiment.py','src/lightnav/inference/model.py','src/lightnav/velocity.py','src/lightnav/habitat/policy.py','mujoco_demo/vln_mujoco/mpc.py']),'ARTDECO':('No root license found. Local reference only.',['README.md'])}
    for name,(license,paths) in upstream.items():
        src=Path('.upstream')/name
        git=lambda *args:subprocess.check_output(['git','-C',str(src),*args],text=True).strip()
        srcs[str(src)]=dict(url=git('remote','get-url','origin'),revision=git('rev-parse','HEAD'),license=license,files={str(f):sha(src/f) for f in paths})
    ref=Path('.upstream/puppypi-kit-ros1-20261112/src/puppy_control/scripts/remote_control_joystick.py')
    srcs[str(ref)]=dict(license='Backup from kit. Redistribution rights not established.',sha256=sha(ref))
    docs={}
    for line in (r/'research/sources.tsv').read_text().splitlines():
        file,url=line.split('\t')
        docs[file]=dict(url=url,sha256=sha(r/'research'/file))
    for file in ['LightNav-protocol.md','networkx-astar.html','eval_config.json','tokenizer.json']:
        docs[file]=dict(sha256=sha(r/'research'/file))
    return dict(source=srcs,material=docs)
if __name__=='__main__':
    d=dict(study='gazebo_room_diagnostic_v1',date='2026-12-15',base=(r/'head').read_text().strip(),dirty=True,supported_method_changed=False,environment='simulation only',hardware_tested=False,room_completion='FAIL',judgement='Experimental, not deployed',archive='runs/'+old.name,experiment='runs/'+r.name,world='runs/world-model/scout-world-20261214172511-73f733ca',sdk=rd(r/'probes/dual2.sdk.json')['sdk_sha256'],lightnav_image=re.search(r'(?m)^[0-9a-f]{64} (sha256:[0-9a-f]{64}) ',(r/'nav2worker.log').read_text())[1],world_image=(r.parent/'world-model/scout-world-20261214172511-73f733ca/identity').read_text().split()[1],hf_revision='1e850805d8a4512e06a01a2492b477ab88ff942c',manual=[manual(k) for k in ['manual1','manual2']],runs=trials(),latency=transport(),model=model(),maps=maps(),**sources())
    hashes=['teach_and_find/waypoints.py','teach_and_find/control.py','teach_and_find/inference/lightnav.py','teach_and_find/world_model/nav_grid.py','teach_and_find/world_model/gpu_worker.py','teach_and_find/inference/follow_budget.py','web/node_modules/playwright/package.json']
    for p in ['charter.md','research-plan.md','trial.mjs','full.mjs','paired-results.jsonl','paired-plan.json','archive-analysis.json','paired-analysis.json','heading.json','latency.jsonl','paced.jsonl','remote-paced.jsonl','pipe.jsonl','deflate.jsonl','validated.json','world-origin/probes/frontier_probe.cpp','world-origin/probes/frontier_probe.sh','digital/diff.patch','turnonly/diff.patch','start.patch']:
        hashes.append((r/p).relative_to(Path.cwd()))
    for candidate in ('livebase','both1','both2','turn1','turn2','both3','both4','turn3'):
        for shot in ('06-follow-01.png','07-result.png','10-map.png','11-render.png','12-after.png'):
            q=r/candidate/shot
            if q.exists():hashes.append(q.relative_to(Path.cwd()))
    assert d['lightnav_image'].startswith('sha256:46dc') and d['world_image'].startswith('sha256:6752')
    d['hashes']={str(p):sha(p) for p in hashes}
    d['cleanups']={p.stem:p.stat().st_size for p in r.glob('*.leftovers')}
    assert sum(d['cleanups'].values())==0
    print('loose paths',[(m['case'],m['upstream_clusters'],m['launch_clusters'],m['adjacent']['navfn_found'],m['adjacent']['astar_found']) for m in d['maps'] if m['policy']=='nominal'])
    print('counts',d['model']['next_requests'],d['model']['distinct_source_frames'])
    (dest/'evidence.json').write_text(json.dumps(fmt(d),indent=2,allow_nan=False)+'\n')
