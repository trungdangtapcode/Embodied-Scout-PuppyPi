import os
os.environ['CUDA_VISIBLE_DEVICES']='-1';os.environ['YOLO_AUTOINSTALL']='false';os.environ['YOLO_CONFIG_DIR']='runs/yoloe-execution/config'
import torch,cv2,numpy as np,time,json
from ultralytics import YOLOE
from ultralytics.models.yolo.yoloe.predict_vp import YOLOEVPSegPredictor
from teach_and_find.config import Settings
from teach_and_find.sim.world3d import build_object_catalog,render_teaching_views,SimulatedLabWorld,PlacedObject
from teach_and_find.planner import build_default_lab_graph
print('torch',torch.__version__,'cuda',torch.cuda.is_available(),flush=True)
torch.set_num_threads(2)
m=YOLOE('data/models/yoloe/yoloe-v8s-seg.pt')
cfg=Settings();cat=build_object_catalog();graph=build_default_lab_graph();world=SimulatedLabWorld(graph,cfg.camera,cfg.apriltag.station_tag_size_m)
world.place_station_objects([PlacedObject(cat['secret_box_1'],'Station_A',(-1.1,1.2),-45)])
# Use the established simulated teaching crops, independent query viewpoints.
refs=render_teaching_views(cat['secret_box_1'],cfg.camera)
ref=cv2.copyMakeBorder(refs[2][1],80,80,80,80,cv2.BORDER_CONSTANT,value=(128,128,128));cv2.imwrite('runs/yoloe-execution/reference.png',ref)
h,w=ref.shape[:2];vp={'bboxes':np.array([[80,80,w-80,h-80]],np.float32),'cls':np.array([0])}
t=time.monotonic();m.predict(ref,prompts=vp,predictor=YOLOEVPSegPredictor,return_vpe=True,device='cpu',imgsz=640,conf=.05,verbose=False,save=False)
print('vpe',tuple(m.predictor.vpe.shape),'s',time.monotonic()-t,flush=True)
m.set_classes(['target'],m.predictor.vpe);m.predictor=None
# Render query via camera pose relative to station; no query labels/boxes supplied.
rx,ry,rz=world.station_front_pose('Station_A',distance_m=.82)
image=world.render_camera(rx,ry,rz,pitch_rad=np.deg2rad(-10),noise_std=0)
cv2.imwrite('runs/yoloe-execution/query.png',image)
t=time.monotonic();result=m.predict(image,device='cpu',imgsz=640,conf=.05,verbose=False,save=False)[0]
print('prediction',result.boxes.data.tolist(),'s',time.monotonic()-t,flush=True)
cv2.imwrite('runs/yoloe-execution/result-context.png',result.plot())
