import json,sys,subprocess,shutil,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from teach_and_find.config import VendorSdkSettings
from vendor_sdk_runtime import runtime_command,stop_guest,original_servo_limits
cfg=VendorSdkSettings();r=Path(__file__).resolve().parent/'sdk-semantics-v2';r.mkdir()
(r/'inputs.json').write_text(json.dumps({'limits':original_servo_limits(cfg),'board_sha256':cfg.pwm_servo_control_sha256,'driver_sha256':cfg.driver_sha256}))
name='puppypi-research-sdk-semantics-v2-20261117';cmd=runtime_command(cfg,json.load(open(ROOT/cfg.lock_path)),r,name,'vendor_sdk_guest.py',[])
shutil.copy2(r.parent/'sdk_semantics_v2.py',r/'sdk-adapters/vendor_sdk_guest.py')
(r/'manifest.json').write_text(json.dumps({'command':cmd,'source_sha256':hashlib.sha256((r/'sdk-adapters/vendor_sdk_guest.py').read_bytes()).hexdigest(),'scope':'passive/static and original virtual-I/O gait research only'},indent=2))
try:
 with (r/'execution.log').open('wb') as log:subprocess.run(cmd,check=True,stdout=log,stderr=subprocess.STDOUT,timeout=60)
finally:stop_guest(name,r)
