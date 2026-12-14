from pathlib import Path
import json, os, math, hashlib, statistics, subprocess
r=Path(os.environ['RUN'])
d=Path('docs/research/2026-12-15-room-navigation-study')
sl=lambda p:json.loads(p.read_bytes())
h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
v=sl(d/'evidence.json')
assert all(h(p)==s for p,s in v['hashes'].items())
print('confirmed',len(v['hashes']),'file digests')
for k,c in v['source'].items():
 if 'sha256' in c:assert h(k)==c['sha256'];continue
 assert subprocess.check_output(['git','-C',k,'rev-parse','HEAD'],text=True).strip()==c['revision']
 assert all(h(Path(k)/f)==s for f,s in c['files'].items())
for k,c in v['material'].items():assert h(r/'research'/k)==c['sha256']
w=sl(d/'stand-off.json')
assert all(h(p)==s for p,s in w['inputs'].items())
assert len(w['results'])==len(v['maps'])==20
for x,y in zip(w['results'],v['maps']):
 assert x['grid_sha256']==y['grid_sha256'] and x['case']==y['case'] and x['units']==y['policy']
for key,p in [('after-stop','both3/07-result'),('during-follow','both3/06-follow-01'),('stationary-render','livebase/11-render')]:
 assert h(d/(key+'.png'))==h(r/(p+'.png'))
print('source, material, stand-off and screenshots verified')
assert h(r/'start.patch')==hashlib.sha256(subprocess.check_output(['git','diff','--binary'])).hexdigest()
for l in (r/'untracked.sha256').read_text().splitlines():
 s,p=l.split('  ',1)
 if p=='docs/handoffs/2026-12-15-handoff.md':
  assert Path(p).read_bytes().startswith((r/'prior-handoff.md').read_bytes()) and h(r/'prior-handoff.md')==s
 else:assert h(p)==s,p
for run in v['runs']:
 assert h(r/run['case']/'result.json')==run['record_sha256']
 assert h(r/run['case']/'poses.jsonl')==run['pose_trace_sha256']
 assert run['zero_ack'] and run['world']['render_valid_fraction']==1
 if run['manual_stop']:
  assert run['manual_stop']['after_zero_nonzero']==0 and run['manual_stop']['after_stop_submits']==0
assert sum(t['world']['integrated'] for t in v['runs'])==sum(t['world']['submitted'] for t in v['runs'])==62
assert sum(t['accepted'] for t in v['runs'])==14
ages=[q['accepted_after_capture_ms'] for t in v['runs'] for q in t['jobs'] if q['accepted_epoch_s']]
assert min(ages)>1000 and round(statistics.median(ages))==1413
assert len(v['model']['queries'])==146
assert sum(y['stop'] for y in v['model']['queries'])==6
assert len(v['latency']['paired_ms'])==10 and all(t['equal'] for t in v['latency']['paired_ms'])
assert sum(t['assigned_eligible'] for t in v['maps'] if t['policy']=='nominal')==4
assert sum(t['reachable_boundary'] for t in v['maps'] if t['policy']=='nominal')==4
for p in [d/'report.md',Path('docs/handoffs/2026-12-15-handoff.md')]:
 assert not any(l.rstrip()!=l for l in p.read_text().splitlines())
print('verified original working tree, log identities, accepted commands, maps and paired inputs')
assert (r/'room-frontiers.html').stat().st_size>20000
print('OK')
