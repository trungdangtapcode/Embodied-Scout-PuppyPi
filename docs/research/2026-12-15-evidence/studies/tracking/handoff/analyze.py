import hashlib,json,shutil,sqlite3
from pathlib import Path
root=Path('runs/tracking-handoff-2026-11-03')
out=Path('docs/research/2026-11-03-tracking-handoff');out.mkdir(parents=True,exist_ok=True)
summary={'scope':'Actual local Gazebo and original CPU SAM/Cutie; experimental profile, no quality or hardware qualification','contract':{'profile':3,'initial_gap_s':4,'steady_gap_s':.6,'result_age_s':1,'offer_hz':5,'requested_duration_s':300},'runs':[]}
for name,session in [('native-first','20261103-152956-3f4cf34d'),('native-repeat','20261103-153701-7d0a0e7b'),('native-final-repeat','20261103-153701-7d0a0e7b')]:
 path=root/name/'result.json';r=json.loads(path.read_text());sid=r['pinned']['id']
 db=sqlite3.connect(f'runs/gazebo/{session}/store/assistant.sqlite3')
 failed=[json.loads(x[0]) for x in db.execute("select record_json from tracking_events where session_id=? and kind='failed'",(sid,))]
 rows=[{k:o.get(k) for k in ['sequence','frame_id','image_sha','mask_sha','capture_unix_ms','published_unix_ms','inference_started_unix_ms','inference_finished_unix_ms','step_s','image_load_s','mask_persist_s','publication_lock_wait_s','capture_gap_s','stream_phase_at_claim','stream_phase_after','skipped_admitted_frames','observation_state']}|{'age_at_publish_s':(o['published_unix_ms']-o['capture_unix_ms'])/1000} for o in r['observations']]
 summary['runs'].append({'name':name,'source':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'gazebo_run':session,'id':sid,'final_status':r['final']['status'],'failure':r['failure'],'failure_event':failed,'duration_completed':r.get('duration_completed',False),'elapsed_after_approval_s':r['elapsed_s'],'first_live_observed_after_approval_s':(r['first_live_client_ms']-r['started_client_ms'])/1000,'sam_preview_s':r['final']['preview']['elapsed_s'],'total_outputs':len(rows),'future_outputs':len(rows)-1,'peak_sampled_pending':max(s['stream']['pending'] for s in r['samples']),'stream_final':r['final']['stream'],'observations_after_stop':len(r['after_stop']['observations']),'browser_errors':r['errors'],'rows':rows,'paint_rows':[{k:o.get(k) for k in ['sequence','capture_unix_ms','painted_client_unix_ms','stale','observation_state']} for o in r['paints']]})
 if name=='native-final-repeat':
  (out/'model-provenance.json').write_text(json.dumps(r['final']['preview']['provenance'],indent=2)+'\n')
  for src,dst in [('failure.png','desktop-failure.png'),('phone-final.png','phone-failure.png')]:shutil.copyfile(root/name/src,out/dst)
(out/'metrics.json').write_text(json.dumps(summary,indent=2)+'\n')
shutil.copyfile(root/'contract.md',out/'experiment-contract.md')
print([(r['name'],r['future_outputs'],r['first_live_observed_after_approval_s']) for r in summary['runs']])
