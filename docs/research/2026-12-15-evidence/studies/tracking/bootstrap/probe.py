"""Offline diagnostic only. Original Cutie; no production policy revision or GT accuracy."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import json,sqlite3,time,hashlib
from pathlib import Path
from dataclasses import replace
import numpy as np
import cv2
from PIL import Image
from teach_and_find.config import Settings
from teach_and_find.tracking_models import TrackingModels
root=Path('runs/tracking-bootstrap-audit-2026-11-03');data=Path('runs/gazebo/20261103-042900-4fc92e6d/store')
s=json.loads(Path('runs/mission-console-2026-11-03/native-tracking.json').read_text())['session']
c=sqlite3.connect(f'file:{data}/assistant.sqlite3?mode=ro',uri=True)
frames=[json.loads(row[0]) for row in c.execute('select record_json from tracking_frames where session_id=? order by sequence',(s['id'],))];c.close()
seed_sha=s['preview']['candidates'][s['preview']['selected']]['mask_sha'];seed=(np.asarray(Image.open(data/'tracking-masks'/f'{seed_sha}.png'))>0).astype(np.uint8)
cfg=replace(Settings().tracking,enabled=True,sources='runs/interactive-tracking-research-2026-11-02',device='cpu')
models=TrackingModels(cfg)
images=[cv2.imread(str(data/'images'/f"{f['image_sha']}.png")) for f in frames];assert all(i is not None for i in images)
indices=sorted({min(range(1,len(frames)),key=lambda i:abs((frames[i]['capture_unix_ms']-frames[0]['capture_unix_ms'])/1000-gap)) for gap in [.6,1,2,4]})
reference={};steps=[];models.reset()
for i,img in enumerate(images[:max(indices)+1]):
 mask,elapsed=models.step(img,seed if i==0 else None);steps.append(elapsed)
 if i in indices:reference[i]=mask.copy();Image.fromarray(mask*255).save(root/f'dense-{i}.png')
rows=[]
for i in indices:
 models.reset();models.step(images[0],seed);mask,elapsed=models.step(images[i]);ref=reference[i]
 union=np.logical_or(mask,ref).sum();iou=float(np.logical_and(mask,ref).sum()/union) if union else None
 Image.fromarray(mask*255).save(root/f'jump-{i}.png');Image.fromarray(cv2.cvtColor(images[i],cv2.COLOR_BGR2RGB)).save(root/f'source-{i}.png')
 rows.append({'index':i,'frame_id':frames[i]['frame_id'],'gap_s':(frames[i]['capture_unix_ms']-frames[0]['capture_unix_ms'])/1000,'agreement_iou_not_accuracy':iou,'dense_pixels':int(ref.sum()),'jump_pixels':int(mask.sum()),'jump_step_s':elapsed})
result={'scope':'Offline diagnostic on one saved Gazebo view; dense reference is model output, not ground truth. No app policy change. No accuracy qualification.','seed_sha':seed_sha,'inputs':[{'frame_id':f['frame_id'],'image_sha':f['image_sha']} for f in frames[:max(indices)+1]],'source_provenance':models.provenance,'dense_step_s':steps,'comparisons':rows}
(root/'probe.json').write_text(json.dumps(result,indent=2));print(json.dumps(rows,indent=2),flush=True)
