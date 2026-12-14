"""Evaluation through the SUPPORTED code path (no adapter patches): joystick-autogait
profile with an explicitly selected physical model. Diagnostic evidence only.
Usage: physical_model_eval.py {vendor_cad_v1|puppypi_published_specs_v1}
"""
from pathlib import Path
import sys, json, subprocess, time, socket, struct, uuid, hashlib, math
from dataclasses import asdict, replace

ROOT = Path(__file__).resolve().parents[2]
R = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
from teach_and_find.config import Settings, VendorSdkSettings
from vendor_sdk_runtime import start_guest, stop_guest
from gazebo_session import container_run_command, capture_scene_artifacts

PHYS = sys.argv[1]
J = math.radians(20)
CASES = [('fwd_15', 15, 0, 2), ('back_15', -15, 0, 2), ('fwd_5', 5, 0, 3), ('back_5', -5, 0, 3),
         ('left_20deg', 0, J, 3), ('right_20deg', 0, -J, 3),
         ('fwd15_left20', 15, J, 3), ('fwd15_right20', 15, -J, 3),
         ('back15_left20', -15, J, 3), ('fwd5_left20', 5, J, 3), ('fwd5_right20', 5, -J, 3)]
case = R / (PHYS + '-' + uuid.uuid4().hex[:8]); case.mkdir()
name = 'puppypi-gazebo-' + case.name; guest = 'puppypi-vendor-sdk-' + case.name
sdk = VendorSdkSettings()
profile = asdict(replace(Settings().gazebo, relay_port=18979, app_port=18282, physical_model=PHYS,
                         vendor_sdk_profile='joystick-autogait', vendor_sdk_callback='VelocityAutogaitFun',
                         maximum_forward_m_s=sdk.joystick_forward_max_cm_s / 100))
(case / 'profile.json').write_text(json.dumps(profile, indent=2))
(case / 'manifest.json').write_text(json.dumps({'scope': 'supported path evaluation; NOT deployed', 'physical_model': PHYS, 'cases': CASES,
    'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=2))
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
    start_guest(case, 'joystick-autogait')
    image = json.loads(subprocess.check_output(['docker', 'image', 'inspect', Settings().gazebo.image]))[0]['Id']
    launch = container_run_command(profile, name, case, image)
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
                send({'op': 'drive', 'epoch': epoch, 'sequence': seq, 'velocity_fields': {'x': x, 'y': 0, 'yaw_rate': yaw}})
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
