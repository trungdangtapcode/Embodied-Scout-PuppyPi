"""Research-only CPU feasibility; no host/control/API access or enrollment writes."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
from pathlib import Path
import sys,json,time,hashlib,platform
from types import SimpleNamespace
import numpy as np
from PIL import Image
ROOT=Path.cwd();OUT=ROOT/'runs/camera-enrollment-2026-11-04'
SRC=ROOT/'.upstream/enrollment-sam2'
sys.path.insert(0,str(SRC));sys.path.insert(0,str(ROOT))
import torch
from sam2.build_sam import build_sam2
from sam2.sam2_image_predictor import SAM2ImagePredictor
from teach_and_find.tracking_models import TrackingModels
weights=ROOT/'data/models/tracking/sam2.1_hiera_tiny.pt'
assert hashlib.sha256(weights.read_bytes()).hexdigest()=='7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69'
torch.set_num_threads(4);torch.set_num_interop_threads(1);torch.manual_seed(0)
start=time.perf_counter()
model=build_sam2('configs/sam2.1/sam2.1_hiera_t.yaml',str(weights),device='cpu',apply_postprocessing=False)
predictor=SAM2ImagePredictor(model,max_hole_area=0,max_sprinkle_area=0)
result={'scope':'Component diagnostic only; no app enrollment, physical phone or quality qualification', 'device':'cpu','torch':torch.__version__,'threads':4,'precision':'float32','source_path':str(SRC.relative_to(ROOT)),'source_revision':'2b90b9f5ceec907a1c18123530e92e794ad901a4','weights_sha256':hashlib.sha256(weights.read_bytes()).hexdigest(),'postprocessing':'Existing approved profile: dynamic postprocessing disabled, no CUDA hole/sprinkle processing','model_load_s':time.perf_counter()-start,'cases':[]}
inputs=[('upstream_truck',SRC/'notebooks/images/truck.jpg',[{'points':[[500,375]],'labels':[1],'box':None}]),('recorded_gazebo',ROOT/'docs/research/2026-11-03-mission-console/saved-gazebo.jpg',[{'points':[],'labels':[],'box':[459,288,570,409]},{'points':[[512,345]],'labels':[1],'box':[459,288,570,409]},{'points':[[512,345],[610,345]],'labels':[1,0],'box':[459,288,570,409]}])]
for name,path,prompts in inputs:
 rgb=np.array(Image.open(path).convert('RGB'));case={'name':name,'input_path':str(path.relative_to(ROOT)),'input_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'shape':list(rgb.shape),'prompt_origin':'Original notebook point' if name=='upstream_truck' else 'Researcher-selected pixel prompts on a historical authored Gazebo image; not inferred identity','prompts':[]}
 with torch.inference_mode():
  start=time.perf_counter();predictor.set_image(rgb);case['encode_s']=time.perf_counter()-start
  for i,p in enumerate(prompts):
   points=np.array(p['points'],dtype=np.float32) if p['points'] else None
   labels=np.array(p['labels'],dtype=np.int32) if p['points'] else None
   box=np.array(p['box'],dtype=np.float32) if p['box'] is not None else None
   start=time.perf_counter();masks,scores,logits=predictor.predict(point_coords=points,point_labels=labels,box=box,multimask_output=True);elapsed=time.perf_counter()-start
   np.savez_compressed(OUT/f'{name}-{i}.npz',masks=masks,scores=scores,logits=logits)
   best=int(np.argmax(scores));mask=masks[best].astype(np.uint8);Image.fromarray(mask*255).save(OUT/f'{name}-{i}-mask.png')
   alpha=np.zeros((*mask.shape,4),dtype=np.uint8);alpha[mask.astype(bool)]=[238,182,96,100]
   base=Image.fromarray(rgb).convert('RGBA');base.alpha_composite(Image.fromarray(alpha));base.convert('RGB').save(OUT/f'{name}-{i}-overlay.png')
   ys,xs=np.nonzero(mask);bbox=[int(xs.min()),int(ys.min()),int(xs.max())+1,int(ys.max())+1] if len(xs) else None
   record={'prompt':p,'predict_cached_s':elapsed,'scores':scores.tolist(),'foreground_pixels':[int(x.sum()) for x in masks],'display_candidate_index':best,'bbox_of_displayed_mask':bbox}
   # Existing production method re-encodes; compare same pixels and full prompt.
   if name=='recorded_gazebo':
    holder=SimpleNamespace(torch=torch,predictor=predictor,sync=lambda:None)
    adapted,adapt_elapsed=TrackingModels.preview(holder,rgb[:,:,::-1].copy(),p)
    record['existing_preview_total_s']=adapt_elapsed
    record['paired_masks_equal']=all(np.array_equal(masks[j],a[0]) for j,a in enumerate(adapted))
    record['paired_score_max_absolute_difference']=max(abs(float(scores[j])-a[1]) for j,a in enumerate(adapted))
    assert record['paired_masks_equal'] and record['paired_score_max_absolute_difference']==0
   case['prompts'].append(record)
 result['cases'].append(case)
 predictor.reset_predictor()
(OUT/'probe-results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
