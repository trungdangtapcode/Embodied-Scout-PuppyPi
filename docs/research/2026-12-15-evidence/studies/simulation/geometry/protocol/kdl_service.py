"""Original KDL FK service, process-isolated; no custom kinematic solver."""
import sys,json,math
sys.path.insert(0,'/opt/puppypi')
from puppypi_sim.kinematics import KdlLeg
for line in sys.stdin:
 try:
  req=json.loads(line);out={}
  for col,leg in enumerate(('rf','lf','rb','lb')):
   solver=KdlLeg('/opt/puppypi/lib/libpuppypi_kdl.so',req['urdf'],'base_link',leg+'_collision_center',1e-6,500,[(-2,2),(-2,2)])
   try:out[leg]=[solver.forward((q[col],q[col+4])) for q in req['joints']]
   finally:solver.close()
  print(json.dumps({'ok':True,'feet_m':out}),flush=True)
 except Exception as e:print(json.dumps({'ok':False,'error':str(e)}),flush=True)
