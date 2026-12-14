import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
import json,warnings
from pathlib import Path
import numpy as np
from PIL import Image
from teach_and_find.sam_image import SamImageModel
from teach_and_find.config import Settings
r=Path(__file__).resolve().parent;v=json.loads((r/'selected-job-private.json').read_text());cfg=Settings().enrollment
rgb=np.asarray(Image.open(r/(v['image']['canonical_sha']+'.png')).convert('RGB'));model=SamImageModel(cfg.source,cfg.checkpoint,device='cpu',threads=4)
model.select(rgb[:,:,::-1].copy(),v['prompt'],cache_key='copied-case')
model.predictor._transforms.max_hole_area=8;model.predictor._transforms.max_sprinkle_area=8
with warnings.catch_warnings(record=True)as caught:
 warnings.simplefilter('always');model.select(rgb[:,:,::-1].copy(),v['prompt'],cache_key='copied-case')
messages=[str(w.message)for w in caught]
result={'scope':'Diagnostic original source CPU postprocessing probe; app still has holes=0/sprinkles=0','requested_holes':8,'requested_sprinkles':8,'warnings':messages,'postprocessing_acceptance':'FAIL' if any('Skipping the post-processing'in x for x in messages)else'unverified_without_kernel_trace'}
(r/'postprocess-probe.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
