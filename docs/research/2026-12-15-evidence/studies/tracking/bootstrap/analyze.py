import json,statistics,hashlib,shutil
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
out=Path('docs/research/2026-11-03-tracking-bootstrap-audit');run=Path('runs/tracking-bootstrap-audit-2026-11-03');origin=Path('runs/mission-console-2026-11-03/native-tracking.json')
s=json.loads(origin.read_text())['session'];a=s['observations'];t0=a[0]['published_unix_ms']
rows=[{'sequence':r['sequence'],'frame_id':r['frame_id'],'capture_ms':r['capture_unix_ms'],'inference_started_ms':r['inference_started_unix_ms'],'published_ms':r['published_unix_ms'],'step_s':r['step_s'],'age_at_publish_s':(r['published_unix_ms']-r['capture_unix_ms'])/1000,'capture_gap_s':r['capture_gap_s'],'phase':r['stream_phase_after']} for r in a]
metric={'source':str(origin),'source_sha256':hashlib.sha256(origin.read_bytes()).hexdigest(),'status':s['status'],'error':s['error_code'],'total_outputs':len(a),'anchor_outputs':sum(r['sequence']==0 for r in a),'future_outputs':sum(r['sequence']>0 for r in a),'rows':rows,'publish_span_s':(a[-1]['published_unix_ms']-t0)/1000,'capture_span_s':(a[-1]['capture_unix_ms']-a[0]['capture_unix_ms'])/1000,'median_step_s':statistics.median(r['step_s'] for r in a),'stream':s['stream']}
(out/'trace-metrics.json').write_text(json.dumps(metric,indent=2)+'\n')
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,ax=plt.subplots(1,2,figsize=(12,4.5),layout='constrained');x=[(r['published_ms']-t0)/1000 for r in rows]
ax[0].plot(x,[r['age_at_publish_s'] for r in rows],'o-',color='#b84b30',label='Actual result age');ax[0].axhline(1,color='#777',linestyle='--',label='Existing freshness budget');ax[0].set(xlabel='Seconds since first publication',ylabel='Seconds',title='Evidence age grows despite bounded bootstrap');ax[0].legend()
ax[1].plot(x,[r['step_s'] for r in rows],'o-',label='Model step');ax[1].plot(x[1:],np.diff([r['published_ms'] for r in rows])/1000,'s-',label='Time between outputs');ax[1].plot(x[1:],np.diff([r['capture_ms'] for r in rows])/1000,'^-',label='Capture-time advance');ax[1].set(xlabel='Seconds since first publication',ylabel='Seconds',title='Processing speed and timeline progress differ');ax[1].legend()
fig.suptitle('Recorded Gazebo / CPU failure — 1 anchor + 18 future outputs; not a clean speed benchmark');fig.savefig(out/'timing.png',dpi=170);plt.close(fig)
p=json.loads((run/'probe.json').read_text());(out/'sampling-probe.json').write_text(json.dumps(p,indent=2)+'\n');c=p['comparisons'][-1];i=c['index'];img=np.asarray(Image.open(run/f'source-{i}.png'));dense=np.asarray(Image.open(run/f'dense-{i}.png'))>0;jump=np.asarray(Image.open(run/f'jump-{i}.png'))>0
fig,axes=plt.subplots(1,3,figsize=(12,4),layout='constrained')
for ax,mask,title in zip(axes,[None,dense,jump],['Actual saved Gazebo RGB','Original Cutie: all admitted inputs',f'Original Cutie: anchor to +{c["gap_s"]:.2f}s']):
 ax.imshow(img)
 if mask is not None:ax.contour(mask,levels=[.5],colors=['#00ffff'],linewidths=1)
 ax.set_title(title);ax.axis('off')
fig.suptitle(f'Offline probe: mask agreement IoU {c["agreement_iou_not_accuracy"]:.4f}; NOT ground-truth accuracy');fig.savefig(out/'sampling.png',dpi=170);plt.close(fig)
shutil.copyfile(run/'materials/manifest.json',out/'materials-manifest.json');shutil.copyfile(run/'sources.json',out/'source-manifest.json')
print('Wrote trace metrics and figures; no production code changed')
