from pathlib import Path
import hashlib,json,subprocess
root=Path.cwd();items=[]
def record(path,url,files,license_note):
 p=root/path
 revision=subprocess.check_output(['git','-C',str(p),'rev-parse','HEAD'],text=True).strip()
 items.append({'url':url,'revision':revision,'path':str(p),'license':license_note,'inspected_files':{f:hashlib.sha256((p/f).read_bytes()).hexdigest()for f in files},'worktree_status':subprocess.check_output(['git','-C',str(p),'status','--short'],text=True).strip()})
record('.upstream/follow-anything','https://github.com/alaamaalouf/FollowAnything',['README.md','follow_anything.py','DRONE/drone_controller.py','VIDEO/video.py','Segment-and-Track-Anything/model_args.py','Segment-and-Track-Anything/licenses.md'],'Main follow_anything.py header declares MIT; review nested SAM/AOT/SiamMask/DINO licensing separately. No root license file found.')
record('.upstream/follow-visp','https://github.com/lagadic/visp',['README.md','LICENSE.txt','tutorial/robot/pioneer/tutorial-simu-pioneer.cpp','example/servo-pioneer/servoPioneerPoint2DDepth.cpp','modules/core/src/tracking/moments/vpMomentAreaNormalized.cpp','modules/visual_features/src/visual-feature/vpFeatureMomentAreaNormalized.cpp'],'GPL-2.0-or-later as declared in source/README; professional licensing offered by upstream. No distribution changes made.')
record('.upstream/follow-nav2','https://github.com/ros-navigation/navigation2',['LICENSE','nav2_msgs/action/FollowObject.action','nav2_following/opennav_following/src/following_server.cpp','nav2_following/opennav_following/package.xml','nav2_following/opennav_following/src/parameter_handler.cpp'],'Apache-2.0 as declared; pinned jazzy branch. Package path nested under nav2_following/opennav_following.')
record('.upstream/follow-trackvla','https://github.com/shaoanwang/TrackVLA',['README.md','baseline_agent.py','agent_uninavid.py','eval_uninavid.sh'],'README declares CC-BY-NC-SA-4.0; inspected sparse root includes benchmark/baseline code, not a demonstrated TrackVLA model/checkpoint path.')
record('.upstream/hiwonder-puppypi-ros1','https://github.com/Hiwonder/PuppyPi/tree/ros1',['object_tracking/scripts/tracking.py','object_tracking/package.xml'],'Package license field is TODO; no permission to redistribute assumed. Existing acquired checkout reused for inspection only.')
(root/'runs/2026-11-06-target-following/sources.json').write_text(json.dumps(items,indent=2)+'\n');print('\n'.join(x['url']+' '+x['revision']for x in items))
