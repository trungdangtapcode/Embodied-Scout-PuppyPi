"""Create research-only copies. No source checkout is modified."""
import difflib,textwrap,os,hashlib
from pathlib import Path
r=Path(os.environ['RUN'])
f=Path('teach_and_find/waypoints.py')
code=f.read_text()
start=code.index('                self.runtime.drive(\n',code.index('    def _follow_loop'))
end=code.index('                with self._follow_lock:',start)
assert code.count('self.runtime.drive(')==1
for variant in ('digital','turnonly'):
    d=r/variant;d.mkdir()
    prefix="""if self.runtime.device.mode != "simulation" or self.runtime.settings.mobile.drive_mode != "vendor_joystick":
    raise RuntimeError("Isolated Gazebo joystick profile required")
from joystick import original_joystick
_x, _w, _publications = original_joystick(forward, turn)
print("[PROBE] " + json.dumps(dict(frame=frame_id, seq=seq, job=job_id, axes=[forward, turn], joystick_end=[_x,_w], t=time.time())),flush=True)
turn = float(round(_w / self.runtime.settings.mobile.manual_yaw_rate_rad_s))
"""
    if variant=='digital':
        prefix+='forward = _x / self.runtime.settings.mobile.manual_speed_cm_s\n'
    prefix+='''print("[SUBMIT] " + json.dumps(dict(frame=frame_id, seq=seq, job=job_id, axes=[forward, turn], t=time.time())),flush=True)
if forward == turn == 0:
    self.runtime.release(vla_owner, {"epoch": epoch, "sequence": seq})
else:
'''
    modified=code[:start]+textwrap.indent(prefix,' '*16)+textwrap.indent(code[start:end],' '*4)+'                print("[ACCEPT] " + json.dumps(dict(job=job_id, t=time.time())),flush=True)\n'+code[end:]
    compile(modified,str(d/'waypoints.py'),'exec')
    (d/'waypoints.py').write_text(modified)
    (d/'diff.patch').write_text(''.join(difflib.unified_diff(code.splitlines(True),modified.splitlines(True),fromfile=str(f),tofile=variant+'/waypoints.py')))
    print(variant,hashlib.sha256(modified.encode()).hexdigest())
