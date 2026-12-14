"""Reject an actual Fast SDK worker when the host requires Slow; no simulator motion."""
from pathlib import Path
import json,sys,socket,struct
from dataclasses import asdict
sys.path[:0]=['scripts','.']
from vendor_sdk_runtime import start_guest,stop_guest
from robot_runtime.puppypi_sim.vendor_sdk import VendorSdkBackend
from robot_runtime.puppypi_sim.gait import LocomotionFault
from teach_and_find.config import Settings
R=Path(__file__).resolve().parent;case=R/'mismatched-fast-worker';case.mkdir(exist_ok=True);name=None;result={'scope':'Actual unchanged SDK Fast worker rejected by Slow host; no Gazebo or physical actuation'}
try:
 name=start_guest(case,'stand-fast');cfg=asdict(Settings().gazebo);cfg['vendor_sdk_socket']=str(case/'vendor-sdk.sock')
 try:
  VendorSdkBackend(cfg,(R/'robot.urdf').read_text())
  raise RuntimeError('Wrong-profile worker unexpectedly admitted')
 except LocomotionFault as e:
  result['error']=str(e);assert 'IDENTITY_MISMATCH' in str(e)
 initial=json.loads((case/'vendor-sdk-initial.json').read_text());result['actual_profile']=initial['profile_key'];result['required_profile']=cfg['vendor_sdk_profile'];result['initial_command_count']=initial['initial']['command_count'];result['pass']=True
finally:
 if name:stop_guest(name,case)
 (R/'profile-rejection.json').write_text(json.dumps(result,indent=2))
 print(json.dumps(result))
