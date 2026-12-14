import json,math
from pathlib import Path
from puppypi_sim.kinematics import KdlLeg,KinematicsError
r=Path('/evidence');urdf=(r/'vendor-vm-description.urdf').read_text();out=[]
for leg in ('lf','rf','lb','rb'):
 solver=KdlLeg(r/'libpuppypi_kdl.so',urdf,'base_link',leg+'_link3',1e-6,500,[(-2,2),(-2,2)])
 try:
  home=solver.forward([.8,0]);hip=solver.forward([.8,0],True);axis=solver.axis()
  length=math.hypot(axis[0],axis[1]);forward=[axis[1]/length,-axis[0]/length,0]
  samples=[];seed=[.8,0]
  for dx,dz in ((0,0),(.012,0),(-.012,0),(0,.012)):
   target=[home[i]+dx*forward[i]+(dz if i==2 else 0) for i in range(3)]
   answer=solver.solve(seed,target);reached=solver.forward(answer);error=math.dist(target,reached)
   samples.append({'dx':dx,'dz':dz,'answer':answer,'fk_error_m':error});seed=answer
  try:solver.solve(seed,[10,10,10]);raise AssertionError('Unreachable target was accepted')
  except KinematicsError as e:failure=str(e)
  out.append({'leg':leg,'home':home,'hip':hip,'axis':axis,'samples':samples,'unreachable_failure':failure})
 finally:solver.close()
(r/'kdl-leg-probe.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
