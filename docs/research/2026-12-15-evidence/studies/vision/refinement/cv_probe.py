"""Explicit non-AI editing diagnostics using original OpenCV 4.13 functions."""
import json,time,hashlib
from pathlib import Path
import numpy as np,cv2
from PIL import Image
r=Path(__file__).resolve().parent;v=json.loads((r/'selected-job-private.json').read_text());rgb=np.asarray(Image.open(r/(v['image']['canonical_sha']+'.png')).convert('RGB'));bgr=rgb[:,:,::-1].copy();arrays={};report={'scope':'Original OpenCV color/edge-based diagnostic on copied source; human seed/anchors; not SAM, object identity or automatic selection quality','opencv_version':cv2.__version__,'results':{}}
# Run the official documented scissors sequence first on this copied source.
tool=cv2.segmentation.IntelligentScissorsMB();tool.setEdgeFeatureCannyParameters(16,100);tool.setGradientMagnitudeMaxLimit(200)
t0=time.perf_counter();tool.applyImage(bgr);tool.buildMap((200,100));contour=tool.getContour((400,300));report['original_documentation_example']={'source':[200,100],'target':[400,300],'contour_points':len(contour),'elapsed_s':time.perf_counter()-t0}
for tol in [15,40,70]:
 for kind,seeds in [('one_seed',[(392,317)]),('two_seeds',[(392,317),(342,350)])]:
  start=time.perf_counter();combined=np.zeros(rgb.shape[:2],np.uint8)
  for seed in seeds:
   mask=np.zeros((rgb.shape[0]+2,rgb.shape[1]+2),np.uint8)
   count,_,mask,rect=cv2.floodFill(bgr.copy(),mask,seed,(0,0,0),(tol,tol,tol),(tol,tol,tol),4|cv2.FLOODFILL_FIXED_RANGE|cv2.FLOODFILL_MASK_ONLY|(255<<8))
   combined|=(mask[1:-1,1:-1]>0).astype(np.uint8)
  name=f'wand_fixed_{kind}_{tol}';arrays[name]=combined;report['results'][name]={'seeds':seeds,'tolerance_rgb':tol,'connectivity':4,'fixed_range':True,'pixels':int(combined.sum()),'elapsed_s':time.perf_counter()-start}
anchors=[(335,291),(352,285),(450,285),(451,408),(352,411),(335,404)]
contours=[];start=time.perf_counter()
for a,b in zip(anchors,anchors[1:]+anchors[:1]):
 tool.buildMap(a);contours.append(tool.getContour(b).reshape(-1,2))
points=np.concatenate(contours);mask=np.zeros(rgb.shape[:2],np.uint8);cv2.fillPoly(mask,[points.astype(np.int32)],1);arrays['magnetic_lasso']=mask;report['results']['magnetic_lasso']={'anchors':anchors,'pixels':int(mask.sum()),'elapsed_s':time.perf_counter()-start,'provenance':'Six human-selected corner anchors from the visible source; original OpenCV shortest edge paths; not AI inference'}
manual=np.zeros(rgb.shape[:2],np.uint8);cv2.fillPoly(manual,[np.array(anchors,np.int32)],1);arrays['manual_polygon']=manual;report['results']['manual_polygon']={'anchors':anchors,'pixels':int(manual.sum()),'provenance':'Human-authored polygon, original OpenCV rasterization only; not segmentation inference or independent ground truth'}
np.savez_compressed(r/'cv-probe-masks.npz',**arrays);(r/'cv-probe.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
