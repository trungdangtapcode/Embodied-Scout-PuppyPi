import os,sys,time,json,hashlib
from pathlib import Path
os.environ['CUDA_VISIBLE_DEVICES']='-1';os.environ['TORCH_HOME']=str(Path('runs/dinov2-probe/cache').resolve())
import torch,cv2,numpy as np
from PIL import Image
from teach_and_find.storage import EvidenceStore
root=Path('.upstream/dinov2').resolve();sys.path.insert(0,str(root));torch.set_num_threads(2)
from dinov2.data.transforms import make_classification_eval_transform
pre=make_classification_eval_transform()
m=torch.hub.load(str(root),'dinov2_vits14',source='local',weights=str(Path('data/models/dinov2/dinov2_vits14_pretrain.pth').resolve())).eval()
b=Path('runs/vision-app-2026-11-01-acceptance');runs=json.loads((b/'app-runs.json').read_text());refs=runs[0]['job']['result']['references']
@torch.inference_mode()
def embed(images):
 x=torch.stack([pre(Image.fromarray(cv2.cvtColor(im,cv2.COLOR_BGR2RGB))) for im in images]);return torch.nn.functional.normalize(m(x),dim=-1)
out=[]
with EvidenceStore(b/'state') as store:
 es=[embed([store.load_image(s) for s in r['image_shas']]) for r in refs]
 for run in runs:
  f=run['job']['result']['frames'][0];im=store.load_image(f['image_sha'])
  for d in f['detections']:
   x1,y1,x2,y2=np.array(d['xyxy']).astype(int);crop=im[max(0,y1):min(im.shape[0],y2),max(0,x1):min(im.shape[1],x2)]
   e=embed([crop]);scores=[float((e@r.T).max()) for r in es]
   row={'scene':run['scene'],'box':d['xyxy'],'yolo_label':d['prompt_name'],'reference_max_cosines':dict(zip([r['name'] for r in refs],scores))};print(row,flush=True);out.append(row)
Path('runs/dinov2-probe').mkdir(exist_ok=True);Path('runs/dinov2-probe/raw.json').write_text(json.dumps(out,indent=2))
