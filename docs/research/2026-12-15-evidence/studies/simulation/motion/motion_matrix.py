"""DIAGNOSTIC ONLY: motion matrix (straight, in-place yaw, combined arcs, lateral) plus
optional mass-model variants. Derived from the vendor joystick envelope diagnostic.
Usage: motion_matrix.py {autogait|velocityfun} {vendor|body720|body720-lightfeet} [cases]

Original header: vendor joystick envelope through original SDK callbacks in Gazebo.

Never changes supported code or the live session. Private copies of adapters are
patched only to (a) select an original callback named on the command line and
(b) widen the project envelope to the vendor joystick range (5..25 cm/s,
+/-20 deg/s). SDK binary, vendor source, model, PID and contact stay unchanged.

Usage: joystick_envelope_diagnostic.py {autogait|velocityfun}
  autogait    -> original VelocityAutogaitFun (official remote_control_joystick
                 topic /puppy_control/velocity/autogait), initial GaitConfig =
                 vendor default GaitConfigFast (puppy.py: GaitConfig = GaitConfigFast.copy()).
  velocityfun -> original VelocityFun with currently deployed GaitConfigSlow.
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

MODE = sys.argv[1]
CALLBACK, PROFILE = {'autogait': ('VelocityAutogaitFun', 'stand-fast'),
                     'velocityfun': ('VelocityFun', 'stand-slow')}[MODE]
# (label, x_cm_s, yaw_rad_s, hold_s). Forward/back pairs keep the body near its start.
ALL_CASES = [('fwd_0.72', .72, 0, 5), ('fwd_5', 5, 0, 3), ('back_5', -5, 0, 3),
         ('fwd_10', 10, 0, 3), ('back_10', -10, 0, 3), ('fwd_15', 15, 0, 2), ('back_15', -15, 0, 2),
         ('left_20deg', 0, math.radians(20), 3), ('right_20deg', 0, -math.radians(20), 3),
         ('left_7deg', 0, .126, 3), ('right_7deg', 0, -.126, 3)]
MASS = sys.argv[2]
assert MASS in ('vendor', 'body720', 'body720-lightfeet')
J = math.radians(20)
ALL_CASES = [('fwd_15', 15, 0, 2), ('back_15', -15, 0, 2), ('fwd_5', 5, 0, 3), ('back_5', -5, 0, 3),
             ('left_20deg', 0, J, 3), ('right_20deg', 0, -J, 3),
             ('fwd15_left20', 15, J, 3), ('fwd15_right20', 15, -J, 3),
             ('back15_left20', -15, J, 3), ('back15_right20', -15, -J, 3),
             ('fwd5_left20', 5, J, 3), ('fwd5_right20', 5, -J, 3),
             ('lateral_right_y', 0, 0, 2)]
CASES = [c for c in ALL_CASES if len(sys.argv) < 4 or c[0] in sys.argv[3].split(',')]

case = R / (MODE + '-' + MASS + '-' + uuid.uuid4().hex[:8]); case.mkdir()
name = 'puppypi-gazebo-diag-' + case.name; guest = 'puppypi-vendor-sdk-diag-' + case.name
profile = asdict(replace(Settings().gazebo, relay_port=18979, app_port=18282, maximum_forward_m_s=.25, vendor_sdk_profile=PROFILE))
(case / 'profile.json').write_text(json.dumps(profile, indent=2))
cfg = VendorSdkSettings(); lock = json.loads((ROOT / cfg.lock_path).read_text())
args = ['--sdk', '/vendor/HiwonderPuppy.so', '--driver', '/original/puppy.py', '--socket', '/out/vendor-sdk.sock',
        '--initial-output', '/out/vendor-sdk-initial.json', '--expected-sdk', cfg.sdk_sha256,
        '--expected-driver', cfg.driver_sha256, '--profile', PROFILE]
cmd = runtime_command(cfg, lock, case, guest, 'vendor_sdk_guest.py', args, detached=True)
patches = []
def patch(path, pairs):
    before = path.read_text(); after = before
    for old, new in pairs:
        assert old in after, (path, old); after = after.replace(old, new)
    path.write_text(after)
    patches.append(''.join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                                fromfile=path.name, tofile='DIAGNOSTIC_ONLY/' + path.name)))
if CALLBACK != 'VelocityFun':
    patch(case / 'sdk-adapters/probe_vendor_sdk.py',
          [('n.name == "VelocityFun"', 'n.name == "%s"' % CALLBACK), ('return ns["VelocityFun"]', 'return ns["%s"]' % CALLBACK)])
gpairs = [('abs(values[0]) > 6', 'abs(values[0]) > 25')]
if CALLBACK != 'VelocityFun':
    gpairs += [('"callback": "VelocityFun"', '"callback": "%s"' % CALLBACK),
               # VelocityAutogaitFun mutates the module-level GaitConfig dict of
               # puppy.py; seed it with the selected original constants.
               ('self.velocity = original_velocity_callback(driver, np, self.pose)',
                'self.velocity = original_velocity_callback(driver, np, self.pose)\n'
                '        self.velocity.__globals__["GaitConfig"] = dict(self.gait)')]
patch(case / 'sdk-adapters/vendor_sdk_guest.py', gpairs)
b = ROOT / 'robot_runtime/puppypi_sim/vendor_sdk.py'; s = ROOT / 'robot_runtime/puppypi_sim/scene.py'
(case / 'diagnostic_bridge.py').write_text(b.read_text().replace('!= "VelocityFun"', '!= "%s"' % CALLBACK))
scene_src = s.read_text().replace('!= "VelocityFun"', '!= "%s"' % CALLBACK)
if MASS != 'vendor':
    anchor = '    ET.ElementTree(model).write(str(output / "robot.urdf"), encoding="unicode")'
    assert anchor in scene_src
    # DIAGNOSTIC mass model. Total 0.720 kg is the vendor-published product weight
    # (probots listing of Hiwonder spec: "Product Weight: 720g"). Missing mass is
    # added to the body link, inertia scaled with mass (same geometry). The
    # light-feet variant ALSO assumes 0.005 kg feet (an unmeasured assumption).
    feet = 0.005 if MASS == 'body720-lightfeet' else None
    mod = '''    _links = {l.get("name"): l for l in model.findall("link")}
    _feet = %r
    if _feet is not None:
        for _n in ("lf_link3", "rf_link3", "lb_link3", "rb_link3"):
            _i = _links[_n].find("inertial"); _m = float(_i.find("mass").get("value"))
            _i.find("mass").set("value", repr(_feet))
            for _k, _v in list(_i.find("inertia").attrib.items()): _i.find("inertia").set(_k, repr(float(_v) * _feet / _m))
    _total = sum(float(l.find("inertial/mass").get("value")) for l in _links.values() if l.find("inertial") is not None)
    _b = _links["base_dummy"].find("inertial"); _m0 = float(_b.find("mass").get("value")); _m1 = _m0 + 0.720 - _total
    _b.find("mass").set("value", repr(_m1))
    for _k, _v in list(_b.find("inertia").attrib.items()): _b.find("inertia").set(_k, repr(float(_v) * _m1 / _m0))
    print(json.dumps({"event": "DIAGNOSTIC_mass_model", "body_kg": _m1, "feet_kg": _feet, "total_kg": 0.720}), flush=True)
''' % (feet,)
    scene_src = scene_src.replace(anchor, mod + anchor)
(case / 'diagnostic_scene.py').write_text(scene_src)
(case / 'diagnostic.patch').write_text('\n'.join(patches))
(case / 'manifest.json').write_text(json.dumps({
    'scope': 'DIAGNOSTIC ONLY; motion matrix; NOT deployed', 'mass_model': MASS, 'callback': CALLBACK, 'profile': PROFILE,
    'cases': CASES, 'guest_command': cmd,
    'sources': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [*case.glob('*.py'), *case.glob('sdk-adapters/*.py'), Path(__file__)]}}, indent=2))
print('CASE', case, flush=True)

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
    m = d['simulation']['diagnostic_motion']['pose']; return m['x_m'], m['y_m'], m['yaw_rad']
def rel(a, b):
    (x0, y0, t0), (x1, y1, t1) = pose(a), pose(b); dx, dy = x1 - x0, y1 - y0
    return {'forward_cm': 100 * (dx * math.cos(t0) + dy * math.sin(t0)),
            'left_cm': 100 * (-dx * math.sin(t0) + dy * math.cos(t0)),
            'yaw_deg': math.degrees(math.atan2(math.sin(t1 - t0), math.cos(t1 - t0)))}
try:
    subprocess.run(cmd, check=True, capture_output=True); deadline = time.monotonic() + 60
    while not (case / 'vendor-sdk-initial.json').exists():
        if time.monotonic() > deadline: raise RuntimeError('SDK startup deadline')
        time.sleep(.1)
    image = json.loads(subprocess.check_output(['docker', 'image', 'inspect', Settings().gazebo.image]))[0]['Id']
    launch = container_run_command(profile, name, case, image)
    launch[-1:-1] = ['--mount', 'type=bind,source=' + str(case / 'diagnostic_bridge.py') + ',target=/opt/puppypi/puppypi_sim/vendor_sdk.py,readonly',
                     '--mount', 'type=bind,source=' + str(case / 'diagnostic_scene.py') + ',target=/opt/puppypi/puppypi_sim/scene.py,readonly']
    subprocess.run(launch, check=True, stdout=subprocess.DEVNULL); deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            d = meta()
            if d['simulation']['fault']: raise RuntimeError(d['simulation']['fault'])
            if d['simulation']['ready']: break
        except (OSError, ConnectionError): pass
        time.sleep(.3)
    else: raise RuntimeError('diagnostic Gazebo startup deadline')
    time.sleep(2)
    for label, x, yaw, hold in CASES:
        sock = socket.create_connection(('127.0.0.1', profile['relay_port']), timeout=1)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1); epoch = uuid.uuid4().hex
        a = meta(); send({'op': 'arm', 'epoch': epoch}); end = time.monotonic() + hold; seq = 0
        drive_error = None
        while time.monotonic() < end:
            t = time.monotonic(); seq += 1
            try:
                send({'op': 'drive', 'epoch': epoch, 'sequence': seq, 'velocity_fields': {'x': x, 'y': (-5 if label.startswith('lateral') else 0), 'yaw_rate': yaw}})
            except (OSError, ConnectionError, AssertionError) as error:
                drive_error = {'error': repr(error), 'after_s': hold - (end - time.monotonic()), 'sequence': seq}
                sock.close(); sock = socket.create_connection(('127.0.0.1', profile['relay_port']), timeout=1)
                break
            time.sleep(max(0, .04 - (time.monotonic() - t)))
        held = meta(); send({'op': 'halt'}); sock.close(); sock = None; time.sleep(1.5); after = meta()
        fault = after['simulation']['fault'] or after['simulation']['backend_status']['fault']
        ev = {'label': label, 'x_cm_s': x, 'yaw_rad_s': yaw, 'hold_s': hold,
              'nominal_forward_cm': x * hold, 'nominal_yaw_deg': math.degrees(yaw * hold),
              'held': rel(a, held), 'net_after_stop': rel(a, after),
              'z_before_m': pose(a) and a['simulation']['diagnostic_motion']['pose']['z_m'],
              'z_after_m': after['simulation']['diagnostic_motion']['pose']['z_m'],
              'callback': after['simulation']['backend_status'].get('callback'),
              'profile': after['simulation']['backend_status'].get('profile'),
              'sdk_commands': after['simulation']['backend_status']['latest_sdk_target']['command_count'],
              'fault': fault, 'drive_error': drive_error}
        events.append({**ev, 'raw': {'before': a['simulation'], 'held': held['simulation'], 'after': after['simulation']}})
        print(json.dumps(ev), flush=True)
        if fault: raise RuntimeError('fault: ' + str(fault))
        if drive_error: print('DRIVE_ERROR_RAW_STATUS', json.dumps(after['simulation'])[:1500], flush=True)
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
