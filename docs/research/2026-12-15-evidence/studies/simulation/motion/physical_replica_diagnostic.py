"""DIAGNOSTIC ONLY: replay the exact 2026-11-12 physical command sequences in Gazebo.

Never changes supported code or the live session. Uses the original ARM SDK
(QEMU), original VelocityFun, vendor model/launch. Private adapter copies are
patched only to select the controller *state* the physical robot had:

  lie-fast   : puppy.py boot state -- PuppyPose = LieDown, GaitConfig = Fast.
               The 17:25/17:26 on-Pi probes sent no pose/go_home (go_home first
               ran at 18:53), so this is the most likely physical state.
  stand-fast : same probes if the robot had been in Stand (counterfactual).
  demo-trot  : official first-run puppy_demo.py: its pose (x_shift -0.6) and
               Trot gait (0.2/0.3/0/8), then x=5 via /velocity.

All pose/gait values are extracted from the acquired vendor files at runtime.
Usage: physical_replica_diagnostic.py {lie-fast|stand-fast|demo-trot}
"""
from pathlib import Path
import sys, json, subprocess, time, socket, struct, uuid, hashlib, difflib, math
from dataclasses import asdict, replace

ROOT = Path(__file__).resolve().parents[2]
R = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
from teach_and_find.config import Settings, VendorSdkSettings
from vendor_sdk_runtime import runtime_command, stop_guest
from gazebo_session import container_run_command, capture_scene_artifacts
from probe_vendor_sdk import original_constants

DEVICE = ROOT / '.upstream/puppypi-device-20261112/noetic/files/home/ubuntu/puppypi/src/puppy_control/scripts'
DRIVER, DEMO = DEVICE / 'puppy.py', DEVICE / 'puppy_demo.py'
MODE = sys.argv[1]
drv = original_constants(DRIVER)
if MODE == 'lie-fast':
    POSE, GAIT = drv['LieDown'], drv['GaitConfigFast']
    CASES = [('probe_0.6s_x2', 2.0, 0.6), ('probe_2.5s_x2', 2.0, 2.5)]
elif MODE == 'stand-fast':
    POSE, GAIT = drv['Stand'], drv['GaitConfigFast']
    CASES = [('probe_0.6s_x2', 2.0, 0.6), ('probe_2.5s_x2', 2.0, 2.5)]
elif MODE == 'demo-trot':
    demo = original_constants(DEMO)
    POSE, GAIT = demo['PuppyPose'], demo['GaitConfig']
    CASES = [('demo_0.8s_x5', float(demo['PuppyMove']['x']), 0.8), ('demo_3s_x5', float(demo['PuppyMove']['x']), 3.0)]
else:
    raise SystemExit('unknown mode')
POSE = {k: float(v) for k, v in POSE.items()}; GAIT = {k: float(v) for k, v in GAIT.items()}

case = R / (MODE + '-' + uuid.uuid4().hex[:8]); case.mkdir()
name = 'puppypi-gazebo-diag-' + case.name; guest = 'puppypi-vendor-sdk-diag-' + case.name
profile = asdict(replace(Settings().gazebo, relay_port=18979, app_port=18282, vendor_sdk_profile='stand-fast'))
(case / 'profile.json').write_text(json.dumps(profile, indent=2))
cfg = VendorSdkSettings(); lock = json.loads((ROOT / cfg.lock_path).read_text())
args = ['--sdk', '/vendor/HiwonderPuppy.so', '--driver', '/original/puppy.py', '--socket', '/out/vendor-sdk.sock',
        '--initial-output', '/out/vendor-sdk-initial.json', '--expected-sdk', cfg.sdk_sha256,
        '--expected-driver', cfg.driver_sha256, '--profile', 'stand-fast']
cmd = runtime_command(cfg, lock, case, guest, 'vendor_sdk_guest.py', args, detached=True)
g = case / 'sdk-adapters/vendor_sdk_guest.py'; before = g.read_text()
old = 'self.pose, self.gait, self.profile_name = original_profile(driver, np, profile)'
assert old in before
after = before.replace(old, old + '\n        # DIAGNOSTIC_ONLY controller state replica (values from acquired vendor files)\n'
                       '        self.pose, self.gait = %r, %r\n        self.profile_name = "DIAGNOSTIC_%s"' % (POSE, GAIT, MODE))
g.write_text(after)
(case / 'diagnostic.patch').write_text(''.join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), 'vendor_sdk_guest.py', 'DIAGNOSTIC_ONLY')))
(case / 'manifest.json').write_text(json.dumps({
    'scope': 'DIAGNOSTIC ONLY; replica of physical command sequences; NOT deployed', 'mode': MODE,
    'pose': POSE, 'gait': GAIT, 'cases': CASES, 'guest_command': cmd,
    'vendor_sources': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (DRIVER, DEMO)},
    'sources': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [*case.glob('sdk-adapters/*.py'), Path(__file__)]}}, indent=2))
print('CASE', case, 'POSE', POSE, 'GAIT', GAIT, flush=True)

def exact(s, n):
    v = bytearray()
    while len(v) < n:
        x = s.recv(n - len(v))
        if not x: raise ConnectionError('closed')
        v.extend(x)
    return bytes(v)
def meta():
    with socket.create_connection(('127.0.0.1', profile['relay_port']), timeout=2) as s:
        s.sendall(b'M'); d = json.loads(exact(s, struct.unpack('!I', exact(s, 4))[0])); exact(s, struct.unpack('!I', exact(s, 4))[0]); return d
sock = None; events = []
def send(p):
    data = json.dumps({'profile': profile['profile'], **p}).encode(); sock.sendall(b'C' + struct.pack('!I', len(data)) + data); assert exact(sock, 1) == b'O'
def pose(d):
    m = d['simulation']['diagnostic_motion']['pose']; return m['x_m'], m['y_m'], m['yaw_rad'], m['z_m']
def rel(a, b):
    (x0, y0, t0, _), (x1, y1, t1, z1) = pose(a), pose(b); dx, dy = x1 - x0, y1 - y0
    return {'forward_cm': 100 * (dx * math.cos(t0) + dy * math.sin(t0)),
            'left_cm': 100 * (-dx * math.sin(t0) + dy * math.cos(t0)),
            'yaw_deg': math.degrees(math.atan2(math.sin(t1 - t0), math.cos(t1 - t0))), 'z_m': z1}
try:
    subprocess.run(cmd, check=True, capture_output=True); deadline = time.monotonic() + 60
    while not (case / 'vendor-sdk-initial.json').exists():
        if time.monotonic() > deadline: raise RuntimeError('SDK startup deadline')
        time.sleep(.1)
    image = json.loads(subprocess.check_output(['docker', 'image', 'inspect', Settings().gazebo.image]))[0]['Id']
    subprocess.run(container_run_command(profile, name, case, image), check=True, stdout=subprocess.DEVNULL)
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            d = meta()
            if d['simulation']['fault']: raise RuntimeError(d['simulation']['fault'])
            if d['simulation']['ready']: break
        except (OSError, ConnectionError): pass
        time.sleep(.3)
    else: raise RuntimeError('diagnostic Gazebo startup deadline')
    time.sleep(2)
    for label, x, hold in CASES:
        sock = socket.create_connection(('127.0.0.1', profile['relay_port']), timeout=1)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1); epoch = uuid.uuid4().hex
        a = meta(); send({'op': 'arm', 'epoch': epoch}); end = time.monotonic() + hold; seq = 0; trace = []
        while time.monotonic() < end:
            t = time.monotonic(); seq += 1
            send({'op': 'drive', 'epoch': epoch, 'sequence': seq, 'velocity_fields': {'x': x, 'y': 0, 'yaw_rate': 0}})
            if seq % 5 == 0: trace.append({'t': hold - (end - time.monotonic()), **rel(a, meta())})
            time.sleep(max(0, .04 - (time.monotonic() - t)))
        held = meta(); send({'op': 'halt'}); sock.close(); sock = None; time.sleep(1.5); after = meta()
        fault = after['simulation']['fault'] or after['simulation']['backend_status']['fault']
        ev = {'label': label, 'x_cm_s': x, 'hold_s': hold, 'nominal_forward_cm': x * hold,
              'held': rel(a, held), 'net_after_stop': rel(a, after), 'z_start_m': pose(a)[3],
              'profile': after['simulation']['backend_status'].get('profile'), 'fault': fault}
        events.append({**ev, 'trace': trace, 'raw': {'before': a['simulation'], 'after': after['simulation']}})
        print(json.dumps(ev), flush=True)
        if fault: raise RuntimeError('fault: ' + str(fault))
finally:
    (case / 'result.json').write_text(json.dumps(events, indent=2))
    if sock:
        try: send({'op': 'halt'})
        except Exception: pass
        sock.close()
    try: capture_scene_artifacts(name, case)
    except Exception as e: print('capture failed', e)
    with (case / 'container.log').open('w') as f: subprocess.run(['docker', 'logs', name], stdout=f, stderr=subprocess.STDOUT)
    subprocess.run(['docker', 'stop', '--time', '8', name], capture_output=True); subprocess.run(['docker', 'rm', name], capture_output=True); stop_guest(guest, case)
    absent = all(subprocess.run(['docker', 'inspect', n], capture_output=True).returncode != 0 for n in (name, guest))
    (case / 'cleanup.json').write_text(json.dumps({'gazebo': name, 'sdk': guest, 'absent': absent}))
    print('CLEANUP absent=', absent, flush=True)
