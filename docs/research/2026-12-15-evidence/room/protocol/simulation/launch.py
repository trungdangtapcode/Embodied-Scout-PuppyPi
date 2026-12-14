"""Diagnostic process isolation for an explicit simulator-only branch."""
import json,os,runpy,sys,hashlib
from pathlib import Path
root=Path.cwd()
r=Path(os.environ['RUN'])
variant=os.environ.get("SCOUT_PROBE") or sys.argv.pop(1)
os.environ["SCOUT_PROBE"]=variant
assert variant in ('digital','turnonly')
assert sys.argv[1]=='run'
for flag,value in (('--backend','hiwonder_sdk_qemu_v1'),('--sdk-profile','joystick-autogait'),('--relay-port','18794'),('--app-port','18093')):
    if "--serve" in sys.argv and flag in ("--backend","--sdk-profile"):continue
    assert sys.argv[sys.argv.index(flag)+1]==value
assert Path(sys.argv[sys.argv.index('--data-dir')+1]).parent.resolve()==r
sys.path.insert(0,str(root))
import teach_and_find
teach_and_find.__path__.insert(0,str(r/variant))
from teach_and_find import waypoints
origin=Path(waypoints.__file__).resolve()
assert origin==r/variant/'waypoints.py'
from deployment.simulation import native_session
native_session.LAUNCHER=Path(__file__).resolve()
print("Gazebo study",variant,"app" if "--serve" in sys.argv else "parent",os.getpid(),str(origin),hashlib.sha256(origin.read_bytes()).hexdigest(),flush=True)
runpy.run_path(str(root/'scripts/gazebo_session.py'),run_name='__main__')
