import sys,json,subprocess,shutil,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from vendor_sdk_runtime import runtime_command,stop_guest
from teach_and_find.config import VendorSdkSettings
r=Path(__file__).resolve().parent/'sdk-probe';r.mkdir()
cfg=VendorSdkSettings();name='puppypi-research-sdk-probe-20261117'
cmd=runtime_command(cfg,json.load(open(ROOT/cfg.lock_path)),r,name,'vendor_sdk_guest.py',[])
shutil.copy2(r.parent/'sdk_probe.py',r/'sdk-adapters/vendor_sdk_guest.py')
(r/'manifest.json').write_text(json.dumps({'command':cmd,'adapter_sha256':hashlib.sha256((r/'sdk-adapters/vendor_sdk_guest.py').read_bytes()).hexdigest(),'scope':'passive actual SDK mode diagnostics; no supported-path replacement'},indent=2))
try:
 with (r/'execution.log').open('wb') as log:subprocess.run(cmd,check=True,stdout=log,stderr=subprocess.STDOUT,timeout=60)
finally:stop_guest(name,r)
