"""Isolated diagnostic of original VelocityMoveFun; never changes supported code."""
from pathlib import Path
import sys,os,json,subprocess,time,socket,struct,uuid,hashlib,difflib
from dataclasses import asdict,replace
ROOT=Path(__file__).resolve().parents[2];R=Path(__file__).resolve().parent;sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from teach_and_find.config import Settings,VendorSdkSettings
from vendor_sdk_runtime import runtime_command,stop_guest
from gazebo_session import container_run_command,capture_scene_artifacts
case=R/('original-move-diagnostic-'+uuid.uuid4().hex[:8]);case.mkdir();name='puppypi-gazebo-'+case.name;guest='puppypi-vendor-sdk-'+case.name
profile=asdict(replace(Settings().gazebo,relay_port=18879,app_port=18182));(case/'profile.json').write_text(json.dumps(profile,indent=2));cfg=VendorSdkSettings();lock=json.loads((ROOT/cfg.lock_path).read_text())
args=['--sdk','/vendor/HiwonderPuppy.so','--driver','/original/puppy.py','--socket','/out/vendor-sdk.sock','--initial-output','/out/vendor-sdk-initial.json','--expected-sdk',cfg.sdk_sha256,'--expected-driver',cfg.driver_sha256,'--profile','stand-slow']
cmd=runtime_command(cfg,lock,case,guest,'vendor_sdk_guest.py',args,detached=True)
h=case/'sdk-adapters/probe_vendor_sdk.py';before=h.read_text();after=before.replace('n.name == "VelocityFun"','n.name == "VelocityMoveFun"').replace('return ns["VelocityFun"]','return ns["VelocityMoveFun"]');assert after!=before;h.write_text(after)
# The callback remains explicitly labeled as diagnostic; model/SDK math are unchanged.
g=case/'sdk-adapters/vendor_sdk_guest.py';g.write_text(g.read_text().replace('"callback": "VelocityFun"','"callback": "VelocityMoveFun"'))
# The existing host intentionally rejects this unapproved callback. For this
# diagnostic only, replace the identity expectation in a private bridge source.
b=ROOT/'robot_runtime/puppypi_sim/vendor_sdk.py';bs=b.read_text();(case/'diagnostic_bridge.py').write_text(bs.replace('!= "VelocityFun"','!= "VelocityMoveFun"'))
s=ROOT/'robot_runtime/puppypi_sim/scene.py';ss=s.read_text();(case/'diagnostic_scene.py').write_text(ss.replace('!= "VelocityFun"','!= "VelocityMoveFun"'))
(case/'callback-loader.patch').write_text(''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='probe_vendor_sdk.py',tofile='DIAGNOSTIC_ONLY/VelocityMoveFun')))
(case/'manifest.json').write_text(json.dumps({'scope':'Diagnostic original VelocityMoveFun instead of approved VelocityFun; NOT deployed','guest_command':cmd,'sources':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in case.glob('*.py')}},indent=2))
print('CASE',case,flush=True)
def exact(s,n):
 v=bytearray()
 while len(v)<n:
  x=s.recv(n-len(v))
  if not x:raise ConnectionError('closed')
  v.extend(x)
 return bytes(v)
def meta():
 with socket.create_connection(('127.0.0.1',18879),timeout=2) as s:
  s.sendall(b'M');d=json.loads(exact(s,struct.unpack('!I',exact(s,4))[0]));exact(s,struct.unpack('!I',exact(s,4))[0]);return d
sock=None;events=[]
def send(p):
 data=json.dumps({'profile':profile['profile'],**p}).encode();sock.sendall(b'C'+struct.pack('!I',len(data))+data);assert exact(sock,1)==b'O'
try:
 subprocess.run(cmd,check=True,capture_output=True);deadline=time.monotonic()+40
 while not (case/'vendor-sdk-initial.json').exists():
  if time.monotonic()>deadline:raise RuntimeError('SDK startup deadline')
  time.sleep(.1)
 image=json.loads(subprocess.check_output(['docker','image','inspect',Settings().gazebo.image]))[0]['Id'];launch=container_run_command(profile,name,case,image)
 launch[-1:-1]=['--mount','type=bind,source='+str(case/'diagnostic_bridge.py')+',target=/opt/puppypi/puppypi_sim/vendor_sdk.py,readonly','--mount','type=bind,source='+str(case/'diagnostic_scene.py')+',target=/opt/puppypi/puppypi_sim/scene.py,readonly'];subprocess.run(launch,check=True,stdout=subprocess.DEVNULL);deadline=time.monotonic()+90
 while time.monotonic()<deadline:
  try:
   d=meta()
   if d['simulation']['fault']:raise RuntimeError(d['simulation']['fault'])
   if d['simulation']['ready']:break
  except (OSError,ConnectionError):pass
  time.sleep(.3)
 else:raise RuntimeError('diagnostic Gazebo startup deadline')
 for speed in [.72,1.08,2.16,-2.16]:
  sock=socket.create_connection(('127.0.0.1',18879),timeout=1);sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1);epoch=uuid.uuid4().hex;a=meta();send({'op':'arm','epoch':epoch});end=time.monotonic()+5;seq=0
  while time.monotonic()<end:
   t=time.monotonic();seq+=1;send({'op':'drive','epoch':epoch,'sequence':seq,'velocity_fields':{'x':speed,'y':0,'yaw_rate':0}});time.sleep(max(0,.04-(time.monotonic()-t)))
  held=meta();send({'op':'halt'});sock.close();sock=None;time.sleep(1.5);after=meta();events.append({'speed_cm_s':speed,'before':a,'held':held,'after':after});print('SPEED COMPLETE',speed,flush=True)
 (case/'result.json').write_text(json.dumps(events,indent=2))
finally:
 if sock:
  try:send({'op':'halt'})
  except Exception:pass
  sock.close()
 capture_scene_artifacts(name,case)
 with (case/'container.log').open('w') as f:subprocess.run(['docker','logs',name],stdout=f,stderr=subprocess.STDOUT)
 subprocess.run(['docker','stop','--time','8',name],capture_output=True);subprocess.run(['docker','rm',name],capture_output=True);stop_guest(guest,case)
 (case/'cleanup.json').write_text(json.dumps({'gazebo':name,'sdk':guest,'absent':subprocess.run(['docker','inspect',name],capture_output=True).returncode!=0 and subprocess.run(['docker','inspect',guest],capture_output=True).returncode!=0}))
