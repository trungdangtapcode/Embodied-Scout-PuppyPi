"""Use existing SDK/bridge on a separate simulation; no physical or live-app I/O."""
from pathlib import Path
import sys,os,json,subprocess,time,socket,struct,uuid
from dataclasses import asdict,replace
ROOT=Path(__file__).resolve().parents[2];sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from teach_and_find.config import Settings
from vendor_sdk_runtime import start_guest,stop_guest,runtime_command
from teach_and_find.config import VendorSdkSettings
import hashlib,difflib
from gazebo_session import container_run_command
RUN=Path(__file__).resolve().parent
variant=os.environ.get('SDK_DIAGNOSTIC_VARIANT','baseline')
assert variant in {'baseline','velocity20','original100hz','original-slow','original-autogait'}
case=RUN/(variant+'-'+uuid.uuid4().hex[:8]);case.mkdir();name='puppypi-gazebo-'+case.name;guest=None;rec=None;contacts=None
cfg=replace(Settings().gazebo,backend='hiwonder_sdk_qemu_v1',relay_port=18879,app_port=18182)
if variant=='original100hz':cfg=replace(cfg,control_period_s=.01)
profile=asdict(cfg);(case/'profile.json').write_text(json.dumps(profile,indent=2))
image=json.loads(subprocess.check_output(['docker','image','inspect',cfg.image]))[0]['Id']
(case/'manifest.json').write_text(json.dumps({'container':name,'image':image,'profile':profile,'scope':'Isolated diagnostic through original production bridge; live app untouched','sequence':os.environ.get('SDK_DIAGNOSTIC_SEQUENCE','original-four-phase')},indent=2))
(case/'runner-snapshot.py').write_text(Path(__file__).read_text())
print('CASE',case,flush=True)
def exact(s,n):
 b=bytearray()
 while len(b)<n:
  t=s.recv(n-len(b))
  if not t:raise ConnectionError('diagnostic connection closed')
  b.extend(t)
 return bytes(b)
def metadata():
 with socket.create_connection(('127.0.0.1',18879),timeout=2) as s:
  s.sendall(b'M');n=struct.unpack('!I',exact(s,4))[0];assert n<32768
  d=json.loads(exact(s,n));n=struct.unpack('!I',exact(s,4))[0];assert n<8*1024*1024;exact(s,n);return d
sock=None;events=[]
def command(payload):
 b=json.dumps({'profile':cfg.profile,**payload}).encode();sock.sendall(b'C'+struct.pack('!I',len(b))+b);assert exact(sock,1)==b'O'
def mark(phase):
 events.append({'phase':phase,'monotonic':time.monotonic(),'metadata':metadata()});print(phase,flush=True)
try:
 if variant in {'original-slow','original-autogait'}:
  sdk_cfg=VendorSdkSettings();lock=json.loads((ROOT/sdk_cfg.lock_path).read_text());guest='puppypi-vendor-sdk-'+case.name
  arguments=['--sdk','/vendor/HiwonderPuppy.so','--driver','/original/puppy.py','--socket','/out/vendor-sdk.sock','--initial-output','/out/vendor-sdk-initial.json','--expected-sdk',sdk_cfg.sdk_sha256,'--expected-driver',sdk_cfg.driver_sha256]
  cmd=runtime_command(sdk_cfg,lock,case,guest,'vendor_sdk_guest.py',arguments,detached=True)
  adapter=case/'sdk-adapters/vendor_sdk_guest.py';original=adapter.read_text()
  if variant=='original-slow':
   changed=original.replace('constants["GaitConfigFast"]','constants["GaitConfigSlow"]').replace('original_Stand_GaitConfigFast_v1','original_Stand_GaitConfigSlow_DIAGNOSTIC_v1')
  else:
   changed=original.replace('original_Stand_GaitConfigFast_v1','original_Stand_VelocityAutogaitFun_DIAGNOSTIC_v1')
   helper=case/'sdk-adapters/probe_vendor_sdk.py';hs=helper.read_text();updated=hs.replace('n.name == "VelocityFun"','n.name == "VelocityAutogaitFun"').replace('"PuppyPose": pose, "rospy":','"PuppyPose": pose, "GaitConfig": original_constants(path, np)["GaitConfig"].copy(), "rospy":').replace('return ns["VelocityFun"]','return ns["VelocityAutogaitFun"]')
   assert updated!=hs;helper.write_text(updated)
   (case/'callback-loader.patch').write_text(''.join(difflib.unified_diff(hs.splitlines(True),updated.splitlines(True),fromfile='probe_vendor_sdk.py',tofile='DIAGNOSTIC_ONLY/VelocityAutogaitFun')))
   changed=changed.replace('self.velocity = original_velocity_callback(driver, np, self.pose)','self.velocity = original_velocity_callback(driver, np, self.pose)\n        self.gait = self.velocity.__globals__["GaitConfig"]')
  assert changed!=original;adapter.write_text(changed)
  (case/'guest-profile.patch').write_text(''.join(difflib.unified_diff(original.splitlines(True),changed.splitlines(True),fromfile='vendor_sdk_guest.py',tofile='DIAGNOSTIC_ONLY/GaitConfigSlow')))
  (case/'sdk-manifest.json').write_text(json.dumps({'scope':'Diagnostic original slow-profile or original auto-gait callback selection; not production','variant':variant,'command':cmd,'sdk_sha256':sdk_cfg.sdk_sha256,'driver_sha256':sdk_cfg.driver_sha256,'guest_sha256':hashlib.sha256(adapter.read_bytes()).hexdigest(),'helper_sha256':hashlib.sha256((case/'sdk-adapters/probe_vendor_sdk.py').read_bytes()).hexdigest(),'lock':lock},indent=2))
  subprocess.run(cmd,check=True,capture_output=True);deadline=time.monotonic()+40
  while not (case/'vendor-sdk-initial.json').exists():
   if time.monotonic()>deadline:raise RuntimeError('Diagnostic slow-profile SDK startup deadline')
   time.sleep(.1)
 else:
  guest=start_guest(case)
 launch=container_run_command(profile,name,case,image)
 if variant=='velocity20':
  launch[-1:-1]=['--mount','type=bind,source='+str(RUN/'scene-velocity20.py')+',target=/opt/puppypi/puppypi_sim/scene.py,readonly']
 (case/'launch.json').write_text(json.dumps(launch,indent=2))
 subprocess.run(launch,check=True,stdout=subprocess.DEVNULL)
 deadline=time.monotonic()+100
 while time.monotonic()<deadline:
  try:
   d=metadata()
   if d.get('simulation',{}).get('fault'):raise RuntimeError(d['simulation']['fault'])
   if d.get('simulation',{}).get('ready'):break
  except (OSError,ConnectionError):pass
  time.sleep(.3)
 else:raise RuntimeError('diagnostic simulation startup deadline')
 subprocess.run(['docker','cp',str(RUN/'ros_capture.py'),name+':/tmp/ros_capture.py'],check=True)
 with (case/'capture.log').open('w') as log:
  rec=subprocess.Popen(['docker','exec',name,'bash','-c','source /opt/ros/noetic/setup.bash; python3 /tmp/ros_capture.py /tmp/diagnostic.jsonl 38'],stdout=log,stderr=subprocess.STDOUT)
 time.sleep(1.5)
 phases=[('forward-short',2.16,2.,0.),('forward-long',2.16,5.,0.),('backward-long',-2.16,5.,0.),('forward-five',5.,5.,0.)]
 if os.environ.get('SDK_DIAGNOSTIC_SEQUENCE')=='low-speed-turns':
  phases=[('forward-long',2.16,5.,0.),('forward-max-app',3.6,5.,0.),('positive-yaw',0.,3.,.15),('negative-yaw',0.,3.,-.15)]
 (case/'stimuli.json').write_text(json.dumps(phases,indent=2))
 for phase,v,seconds,yaw_rate in phases:
  sock=socket.create_connection(('127.0.0.1',18879),timeout=1);sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
  epoch=uuid.uuid4().hex;mark(phase+'-before');command({'op':'arm','epoch':epoch});seq=0;end=time.monotonic()+seconds
  if phase=='forward-long' and os.environ.get('SDK_CAPTURE_CONTACTS')=='1':
   contacts=subprocess.Popen(['docker','exec',name,'gz','topic','-e','/gazebo/authored_room/physics/contacts','-d','3'],stdout=(case/'contacts.txt').open('w'),stderr=(case/'contacts-error.log').open('w'))
  while time.monotonic()<end:
   t=time.monotonic();seq+=1;command({'op':'drive','epoch':epoch,'sequence':seq,'velocity_fields':{'x':v,'y':0,'yaw_rate':yaw_rate}});time.sleep(max(0,.04-(time.monotonic()-t)))
  mark(phase+'-held');seq+=1;command({'op':'drive','epoch':epoch,'sequence':seq,'velocity_fields':{'x':0,'y':0,'yaw_rate':0}});command({'op':'halt'});sock.close();sock=None;time.sleep(2);mark(phase+'-stopped')
 rec.wait(timeout=20);assert rec.returncode==0
 subprocess.run(['docker','cp',name+':/tmp/diagnostic.jsonl',str(case/'ros.jsonl')],check=True)
 (case/'events.json').write_text(json.dumps(events,indent=2));print('CAPTURE COMPLETE',flush=True)
except BaseException as e:
 try:terminal=metadata()
 except Exception as m:terminal={'metadata_error':repr(m)}
 (case/'failure.json').write_text(json.dumps({'error':repr(e),'events':events,'terminal_metadata':terminal},indent=2));raise
finally:
 if sock:
  try:command({'op':'halt'})
  except Exception:pass
  sock.close()
 if contacts and contacts.poll() is None:contacts.wait(timeout=10)
 if rec and rec.poll() is None:rec.wait(timeout=45)
 for dest,cmd in [('container.log',['docker','logs',name]),('physics.json',['docker','exec',name,'bash','-c','source /opt/ros/noetic/setup.bash; rosservice call /gazebo/get_physics_properties'])]:
  with (case/dest).open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,timeout=10)
 if not (case/'ros.jsonl').exists():subprocess.run(['docker','cp',name+':/tmp/diagnostic.jsonl',str(case/'ros.jsonl')],capture_output=True)
 subprocess.run(['docker','stop','--time','8',name],capture_output=True);subprocess.run(['docker','rm',name],capture_output=True)
 if guest:stop_guest(guest,case)
 (case/'cleanup.json').write_text(json.dumps({'gazebo_container':name,'sdk_container':guest,'checked_absent':subprocess.run(['docker','inspect',name],capture_output=True).returncode!=0 and (not guest or subprocess.run(['docker','inspect',guest],capture_output=True).returncode!=0)},indent=2))
