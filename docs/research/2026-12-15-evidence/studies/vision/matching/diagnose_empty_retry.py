from pathlib import Path
import json,sqlite3,shutil,cv2,torch
from teach_and_find.config import Settings,VisionSettings
from teach_and_find.yoloe_adapter import YoloeAdapter
from teach_and_find.lightglue_adapter import LocalCorrespondence
from teach_and_find.storage import EvidenceStore
root=Path('runs/geometry-fix-2026-11-02/qualification-v4/empty-30707');out=Path('runs/geometry-fix-2026-11-02/degenerate-diagnostic-retry');out.mkdir();torch.set_num_threads(2)
with sqlite3.connect(root/'store/assistant.sqlite3') as c:
 payload=json.loads(c.execute('select payload_json from searches').fetchone()[0]);frame=json.loads(c.execute("select record_json from search_events where kind='inference_stationary' order by id limit 1").fetchone()[0])['frame']
with EvidenceStore(out/'store') as store:
 for p in (root/'store/images').glob('*.png'):shutil.copyfile(p,store.root/'images'/p.name)
 inferred=YoloeAdapter(VisionSettings(**payload['vision_profile']), lambda stage, record: None, lambda: None).run(store,{'references':payload['references'],'frames':[frame]})
 model=LocalCorrespondence(Settings().search);target=payload['references'][0];refs=[model.extract(store.load_image(s)) for s in target['image_shas']];records=[];native=cv2.findFundamentalMat
 def observed(a,b,params):
  try:return native(a,b,params)
  except cv2.error as error:
   records.append({'a':a.tolist(),'b':b.tolist(),'error':str(error),'code':error.code,'method':'native findFundamentalMat; observational capture only'});raise
 cv2.findFundamentalMat=observed
 try:
  for d in inferred['frames'][0]['detections']:
   query=model.extract(store.load_image(d['crop_image_sha']))
   for ref in refs:
    try:model.compare(ref,query)
    except cv2.error:pass
 finally:cv2.findFundamentalMat=native
 (out/'result.json').write_text(json.dumps({'source_run':str(root),'frame':frame,'inferred':inferred,'native_failures':records},indent=2))
 print('native_failures',len(records),'descriptor_decisions',[d['reference_comparison']['decision'] for d in inferred['frames'][0]['detections']])
