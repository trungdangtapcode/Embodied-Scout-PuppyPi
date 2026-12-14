"""Offline original-SAM diagnostic on copied phone evidence; no live store writes."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import json,time,hashlib,inspect
from pathlib import Path
import numpy as np
from PIL import Image
from teach_and_find.config import Settings
from teach_and_find.sam_image import SamImageModel
r=Path(__file__).resolve().parent; evidence=json.loads((r/'selected-job-private.json').read_text())
image=np.asarray(Image.open(r/(evidence['image']['canonical_sha']+'.png')).convert('RGB'))
cfg=Settings().enrollment
model=SamImageModel(cfg.source,cfg.checkpoint,device='cpu',threads=4)
p=evidence['prompt']; bgr=image[:,:,::-1].copy()
masks,old_logits,metrics=model.select(bgr,p,cache_key='copied-phone-case')
for i,(mask,score) in enumerate(masks):
 expected=np.asarray(Image.open(r/(evidence['result']['candidates'][i]['mask_sha']+'.png')))>0
 assert np.array_equal(mask>0,expected),f'Production/upstream mismatch at {i}'
original_points=np.asarray(p['points'],np.float32);original_labels=np.asarray(p['labels'],np.int32);original_box=np.asarray(p['box'],np.float32)
saved=np.load(r/(evidence['result']['logits_sha']+'.npy'))['logits']
trace=[]
def hook(module,args,kwargs):
 point=kwargs['points'];trace.append({'point_shape':list(point[0].shape) if point else None,'labels':point[1].tolist()if point else None,'dense_mask_shape':list(kwargs['masks'].shape)if kwargs['masks']is not None else None})
handle=model.predictor.model.sam_prompt_encoder.register_forward_pre_hook(hook,with_kwargs=True)
results={};arrays={}
def run(name,points=original_points,labels=original_labels,box=original_box,mask_input=None,multi=True,threshold=0):
 model.predictor.mask_threshold=threshold;model.predictor._transforms.mask_threshold=threshold
 start=time.perf_counter()
 with model.torch.inference_mode():
  out,scores,logits=model.predictor.predict(point_coords=points,point_labels=labels,box=box,mask_input=mask_input,multimask_output=multi)
 elapsed=time.perf_counter()-start
 rows=[]
 for i,(mask,score)in enumerate(zip(out,scores)):
  yy,xx=np.nonzero(mask);coords=np.rint(original_points).astype(int)
  sampled=mask[coords[:,1],coords[:,0]]
  rows.append({'candidate':i,'quality_score':float(score),'pixels':int(mask.sum()),'bbox':[int(xx.min()),int(yy.min()),int(xx.max())+1,int(yy.max())+1]if len(xx)else None,'negative_pixel_violations':int(sampled[original_labels==0].sum()),'positive_pixel_hits':int(sampled[original_labels==1].sum()),'mask_sha256':hashlib.sha256(mask.tobytes()).hexdigest()})
  arrays[name+'__'+str(i)]=mask.astype(np.uint8)
 results[name]={'prompt':{'points':points.tolist()if points is not None else None,'labels':labels.tolist()if labels is not None else None,'box':box.tolist()if box is not None else None,'dense_mask_sha256':hashlib.sha256(mask_input.tobytes()).hexdigest()if mask_input is not None else None},'elapsed_s':elapsed,'multimask_output':multi,'mask_threshold':threshold,'candidates':rows,'prompt_encoder':trace[-1]}
 return out,scores,logits
run('current_multimask')
run('same_points_no_box',box=None)
run('box_only',points=None,labels=None)
run('box_only_single',points=None,labels=None,multi=False)
run('current_single',multi=False)
for i in [0,2]:run('current_dense_from_mask_'+str(i+1),mask_input=saved[i][None],multi=False)
run('extra_negative_single',points=np.vstack([original_points,[326,257]]).astype(np.float32),labels=np.r_[original_labels,0].astype(np.int32),multi=False)
run('extra_negative_dense_from_mask_3',points=np.vstack([original_points,[326,257]]).astype(np.float32),labels=np.r_[original_labels,0].astype(np.int32),mask_input=saved[2][None],multi=False)
run('manual_tight_box_only',points=None,labels=None,box=np.array([332,282,454,414],np.float32))
run('manual_tight_box_points',box=np.array([332,282,454,414],np.float32))
run('threshold_1',threshold=1)
run('threshold_2',threshold=2)
previous=None;sequence=[]
for n in range(1,len(original_points)+1):
 out,scores,logits=run('tutorial_step_'+str(n),points=original_points[:n],labels=original_labels[:n],mask_input=previous,multi=n==1)
 previous=logits[int(np.argmax(scores))][None]
 sequence.append({'step':n,'score':float(scores.max())})
np.savez_compressed(r/'sam-probe-masks.npz',**arrays)
report={'scope':'Diagnostic CPU original SAM source/checkpoint; copied immutable real phone/Gazebo case. No app/profile modification, manual mask or identity-quality pass.','source_sha':evidence['image']['canonical_sha'],'provenance':model.provenance,'production_pair_equal':True,'initial_encode_metrics':metrics,'original_source_prompt':p,'manual_tight_box_provenance':'Human-selected diagnostic box from this source RGB; not evaluator/simulator identity input','results':results,'iterative_sequence':sequence}
(r/'sam-probe.json').write_text(json.dumps(report,indent=2))
for name,v in results.items():
 if name.startswith('tutorial_step_')and name!='tutorial_step_15':continue
 print(name,round(v['elapsed_s'],3),[(round(x['quality_score'],3),x['pixels'],x['negative_pixel_violations'],x['positive_pixel_hits'])for x in v['candidates']],flush=True)
print('Original production masks reproduced exactly; box token labels',results['current_multimask']['prompt_encoder']['labels'][0][:2],flush=True)
