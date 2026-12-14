import os
os.environ['CUDA_VISIBLE_DEVICES']='-1';os.environ['YOLO_AUTOINSTALL']='false';os.environ['YOLO_CONFIG_DIR']='runs/yoloe-execution/config'
import torch,cv2,numpy as np,time,json
from ultralytics import YOLOE
from ultralytics.models.yolo.yoloe.predict_vp import YOLOEVPSegPredictor
from ultralytics.trackers.byte_tracker import BYTETracker
from ultralytics.engine.results import Boxes
from types import SimpleNamespace
from teach_and_find.config import Settings
from teach_and_find.sim.world3d import build_object_catalog,render_teaching_views,SimulatedLabWorld,PlacedObject
from teach_and_find.planner import TopologicalGraph,StationNode
cfg=Settings();cat=build_object_catalog();graph=TopologicalGraph();graph.add_node(StationNode('station',1,(0.,2.25)))
world=SimulatedLabWorld(graph,cfg.camera,cfg.apriltag.station_tag_size_m)
torch.set_num_threads(2);m=YOLOE('data/models/yoloe/yoloe-v8s-seg.pt');embs=[]
keys=['secret_box_1','blue_tool_case','emerald_med_kit']
for key in keys:
 refs=render_teaching_views(cat[key],cfg.camera,angles_deg=(-60.,0.,60.))
 canvas=np.full((320,960,3),128,np.uint8);boxes=[]
 for i,(_,img) in enumerate(refs):
  h,w=img.shape[:2];scale=min(200/w,200/h);img=cv2.resize(img,(int(w*scale),int(h*scale)));h,w=img.shape[:2]
  x=i*320+(320-w)//2;y=(320-h)//2;canvas[y:y+h,x:x+w]=img;boxes.append([x,y,x+w,y+h])
 m.predictor=None;m.predict(canvas,prompts={'bboxes':np.array(boxes,np.float32),'cls':np.zeros(len(boxes),int)},predictor=YOLOEVPSegPredictor,return_vpe=True,device='cpu',imgsz=640,conf=.2,verbose=False,save=False)
 embs.append(m.predictor.vpe.detach().clone());cv2.imwrite(f'runs/yoloe-execution/ref-{key}.png',canvas)
m.set_classes(keys,torch.cat(embs,dim=1));m.predictor=None
tracker=BYTETracker(SimpleNamespace(track_high_thresh=.25,track_low_thresh=.1,new_track_thresh=.25,track_buffer=30,match_thresh=.8,fuse_score=True),frame_rate=5)
outputs=[]
for i in range(12):
 world.place_station_objects([PlacedObject(cat[key],'station',(x,2.),-90.) for key,x in zip(keys,[-.26+(.01*i),.02+.01*i,.29+.01*i])])
 image=world.render_camera(0,1.15,90.,pitch_rad=np.deg2rad(-10),noise_std=0)
 t=time.monotonic();r=m.predict(image,device='cpu',imgsz=640,conf=.2,verbose=False,save=False)[0]
 tracks=tracker.update(r.boxes.cpu().numpy())
 print(i,'det',r.boxes.data.tolist(),'tracks',tracks.tolist(),flush=True)
 outputs.append({'i':i,'detections':r.boxes.data.tolist(),'tracks':tracks.tolist(),'elapsed_s':time.monotonic()-t})
 if i==0:cv2.imwrite('runs/yoloe-execution/multi-result.png',r.plot())
open('runs/yoloe-execution/multi.json','w').write(json.dumps(outputs,indent=2))
