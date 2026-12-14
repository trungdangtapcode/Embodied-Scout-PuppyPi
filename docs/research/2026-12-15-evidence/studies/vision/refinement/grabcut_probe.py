"""Original OpenCV GrabCut diagnostics; separate classical method, never SAM fallback."""
from pathlib import Path
import cv2,numpy as np,json,time,urllib.request,hashlib
from PIL import Image
r=Path(__file__).resolve().parent;v=json.loads((r/'selected-job-private.json').read_text());rgb=np.asarray(Image.open(r/(v['image']['canonical_sha']+'.png')).convert('RGB'));bgr=rgb[:,:,::-1].copy();box=np.rint(v['prompt']['box']).astype(int);rect=tuple([int(box[0]),int(box[1]),int(box[2]-box[0]),int(box[3]-box[1])]);arrays={};results={}
for name,use_points in [('official_rect_example',False),('original_touchup_brush',True)]:
 mask=np.zeros(rgb.shape[:2],np.uint8);bg=np.zeros((1,65),np.float64);fg=bg.copy();cv2.setRNGSeed(0);start=time.perf_counter();cv2.grabCut(bgr,mask,rect,bg,fg,5,cv2.GC_INIT_WITH_RECT)
 if use_points:
  for point,label in zip(v['prompt']['points'],v['prompt']['labels']):cv2.circle(mask,tuple(np.rint(point).astype(int)),3,cv2.GC_FGD if label else cv2.GC_BGD,-1)
  cv2.grabCut(bgr,mask,None,bg,fg,5,cv2.GC_INIT_WITH_MASK)
 selected=np.isin(mask,[cv2.GC_FGD,cv2.GC_PR_FGD]);arrays[name]=selected.astype(np.uint8);results[name]={'pixels':int(selected.sum()),'elapsed_s':time.perf_counter()-start,'rectangle_xywh':rect,'brush_radius':3 if use_points else None,'original_entrypoint':'cv2.grabCut','method':'classical foreground/background GMM + graph cuts; not a neural model or SAM'}
np.savez_compressed(r/'grabcut-masks.npz',**arrays);(r/'grabcut-probe.json').write_text(json.dumps({'scope':'Separate explicit classical diagnostic, original OpenCV 4.13 example/correction operations; no app changes or fallback','results':results},indent=2));print(json.dumps(results,indent=2))
url='https://www.microsoft.com/en-us/research/wp-content/uploads/2004/08/siggraph04-grabcut.pdf'
try:
 data=urllib.request.urlopen(url,timeout=20).read();p=r/'materials/grabcut-paper.pdf';p.write_bytes(data);(r/'materials/grabcut-source.json').write_text(json.dumps({'url':url,'sha256':hashlib.sha256(data).hexdigest(),'path':str(p)},indent=2))
except Exception as e:(r/'materials/grabcut-source.json').write_text(json.dumps({'url':url,'error':str(e)}))
