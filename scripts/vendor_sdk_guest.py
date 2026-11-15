"""Private Unix-socket adapter around the unchanged vendor ARM controller.

Only virtual servo recording is selected. No board, serial, GPIO or real robot.
Original stance, velocity callback and joint conversion come from pinned source.
"""

import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
import signal
import socket
import struct
import sys
import threading
import time
from types import SimpleNamespace
from uuid import uuid4

from vendor_servo_policy import ServoPulsePolicy

from probe_vendor_sdk import SDK_CALLBACK_NAMES, SDK_GAIT_PROFILES, original_profile, original_geometry, original_joint_conversion, original_velocity_callback


def receive(sock, count):
    value = bytearray()
    while len(value) < count:
        data = sock.recv(count - len(value))
        if not data:
            raise ConnectionError("SDK client closed")
        value.extend(data)
    return bytes(value)


class VendorController:
    def __init__(self, sdk_path, driver, expected_sdk, expected_driver, profile, callback="VelocityFun",
                 servo_limits=None, board_path=None, board_hash=None, active_output_max_age_s=None):
        if active_output_max_age_s is None or not 0 < active_output_max_age_s <= .08:
            raise ValueError("Invalid active SDK pulse deadline")
        self.active_output_max_age_s = active_output_max_age_s
        self.motion_started = None
        self.sdk_hash = hashlib.sha256(sdk_path.read_bytes()).hexdigest()
        self.board_hash = board_hash
        self.driver_hash = hashlib.sha256(driver.read_bytes()).hexdigest()
        if self.sdk_hash != expected_sdk or self.driver_hash != expected_driver:
            raise RuntimeError("Original SDK/source hash mismatch")
        sys.path.insert(0, str(sdk_path.parent))
        import numpy as np
        import HiwonderPuppy
        if Path(HiwonderPuppy.__file__).resolve() != sdk_path.resolve():
            raise RuntimeError("Imported SDK path mismatch")
        self.np = np
        self.lock = threading.RLock()
        self.pulse_lock = threading.Lock()
        self.latest_pulse = {}
        self.pulses = 0
        self.last_pulse_at = None
        self.errors = []
        threading.excepthook = lambda info: self.errors.append(repr(info.exc_value)) if not self.errors else None
        self.puppy = HiwonderPuppy.HiwonderPuppy(
            setServoPulse=self.servo_sink, servoParams=HiwonderPuppy.PWMServoParams(), dof="8")
        self.puppy.imu = None
        self.profile_key = profile
        self.pose, self.gait, self.profile_name = original_profile(driver, np, profile)
        self.servo_policy = ServoPulsePolicy(self.puppy.servo_params, servo_limits, board_path, board_hash)
        stance, self.unfiltered_joint_targets = original_geometry(driver, np)
        self.joint_conversion = original_joint_conversion(driver)
        self.holder = type("VendorInputs", (), {"puppy": self.puppy, "stance": stance})()
        self.callback = callback
        self.velocity = original_velocity_callback(driver, np, self.pose, callback, self.gait)
        # Project envelope: the joystick path accepts the original 25 cm/s maximum.
        self.max_forward_cm_s = 25. if callback == "VelocityAutogaitFun" else 6.
        tree = ast.parse(driver.read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PUPPY")
        init = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "__init__")
        names = next(n.value for n in init.body if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Attribute) and t.attr == "name"
                             and isinstance(t.value, ast.Attribute) and t.value.attr == "joint_state"
                             for t in n.targets))
        self.names = ast.literal_eval(names)
        reset = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "go_home")
        ns = {"Stand": self.pose, "rospy": SimpleNamespace(logdebug=lambda msg: None, sleep=time.sleep)}
        exec(compile(ast.Module(body=[reset], type_ignores=[]), str(driver), "exec"), ns)
        self.puppy.gait_config(**self.gait)
        self.puppy.start()
        ns["go_home"](self.holder)
        deadline = time.monotonic() + 1.0
        while len(self.servo_policy.accepted) != 8 and not self.errors and time.monotonic() < deadline:
            time.sleep(0.01)
        self.session = str(uuid4())
        self.moving = False
        self.last_refresh = 0.
        self.last_source = None
        self.command_count = 0
        self.stop_count = 0
        self.sequence = 0
        self.fault = None
        self.initial = self.snapshot()

    def servo_sink(self, id, pulse, use_time):
        if not all(math.isfinite(float(v)) for v in (id, pulse, use_time)):
            raise RuntimeError("Nonfinite original servo output")
        with self.pulse_lock:
            self.pulses += 1
            self.last_pulse_at = time.monotonic()
            self.latest_pulse[int(id)] = float(pulse)
        self.servo_policy.receive(id, pulse, use_time)

    def halt(self):
        with self.lock:
            self.velocity(self.holder, SimpleNamespace(x=0., y=0., yaw_rate=0.))
            self.moving = False
            self.last_source = None
            self.stop_count += 1

    def snapshot(self):
        if self.errors:
            raise RuntimeError("Original SDK worker failed: " + repr(self.errors))
        coords = self.puppy.get_coord().copy()
        pulse_angles, pulse_record = self.servo_policy.read()
        if (self.moving and time.monotonic() - max(pulse_record["source_monotonic"], self.motion_started)
                > self.active_output_max_age_s):
            raise RuntimeError("ORIGINAL_SDK_ACTIVE_PULSE_OUTPUT_STALE")
        targets = self.joint_conversion(pulse_angles)
        if len(targets) != 8 or not self.np.isfinite(targets).all():
            raise RuntimeError("Invalid original joint output")
        self.sequence += 1
        with self.pulse_lock:
            pulses, pulse_at = self.pulses, self.last_pulse_at
        return {"session": self.session, "sequence": self.sequence,
                "snapshot_monotonic": time.monotonic(),
                "timestamp_basis": "read_of_held_original_sdk_virtual_target_not_physical_feedback",
                "sequence_basis": "snapshot_read_counter_not_sdk_internal_generation",
                "positions": dict(zip(self.names, map(float, targets))),
                "coords_cm": coords.tolist(), "virtual_servo_calls": pulses,
                "last_virtual_servo_monotonic": pulse_at,
                "command_count": self.command_count, "stop_count": self.stop_count,
                "servo_policy": {k: pulse_record[k] for k in ("method", "pulse_sequence", "source_monotonic", "clamps", "rejections")},
                "fault": self.fault}

    def request(self, payload):
        with self.lock:
            if payload.get("version") != 3:
                raise ValueError("Unsupported SDK protocol")
            op = payload.get("op")
            if op == "metadata":
                return {"protocol_version": 3, "sdk_sha256": self.sdk_hash, "driver_sha256": self.driver_hash,
                        "method": "original_hiwonder_arm_sdk_and_original_joint_mapping_qemu_v1",
                        "profile": self.profile_name, "profile_key": self.profile_key,
                        "callback": self.callback, "native_x86_port": False,
                        "pose": self.pose, "gait": self.gait, "initial": self.initial,
                        "servo_policy": self.servo_policy.read()[1],
                        "board_sha256": self.board_hash,
                        "python": sys.version, "numpy": self.np.__version__}
            if op == "halt":
                self.halt()
                return self.snapshot()
            if op == "verify_conversion":
                if self.moving:
                    raise ValueError("Conversion inspection requires stopped controller")
                coords = self.np.asarray(payload["coords_cm"], dtype=float)
                if coords.shape != (3, 4) or not self.np.isfinite(coords).all():
                    raise ValueError("Invalid comparison coordinates")
                return {"positions": dict(zip(self.names, map(float, self.unfiltered_joint_targets(self.holder, coords)))),
                        "scope": "unfiltered original geometry diagnostic; not board-policy target"}
            if op != "sample" or self.fault:
                raise RuntimeError(self.fault or "Unsupported SDK operation")
            deadline = payload.get("deadline_monotonic")
            if (type(deadline) not in (int, float) or not math.isfinite(deadline)
                    or time.monotonic() > deadline):
                raise RuntimeError("SDK_REQUEST_EXPIRED_BEFORE_EXECUTION")
            active = payload.get("active")
            if type(active) is not bool:
                raise ValueError("Explicit motion activity required")
            force_halt = payload.get("force_halt")
            if type(force_halt) is not bool:
                raise ValueError("Explicit halt-generation flag required")
            if force_halt:
                self.halt()
            command = payload.get("command")
            if command is not None:
                values = (command["x_cm_s"], command["yaw_rad_s"])
                if any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
                    raise ValueError("Invalid SDK velocity")
                if abs(values[0]) > self.max_forward_cm_s or abs(values[1]) > .6:
                    raise ValueError("SDK command outside experimental simulation envelope")
                source = command["source_id"]
                if not isinstance(source, str) or not 1 <= len(source) <= 200:
                    raise ValueError("Invalid command source identity")
                if not active and any(values):
                    raise ValueError("Inactive request cannot carry nonzero intent")
                if source != self.last_source:
                    self.velocity(self.holder, SimpleNamespace(x=values[0], y=0., yaw_rate=values[1]))
                    self.last_source = source
                    self.command_count += 1
                    was_moving = self.moving
                    self.moving = bool(any(values))
                    if self.moving and not was_moving:
                        self.motion_started = time.monotonic()
                    if not self.moving:
                        self.stop_count += 1
            if not active and self.moving:
                self.halt()
            if active and not self.moving:
                raise RuntimeError("Active motion lacks a newly admitted original command")
            self.last_refresh = time.monotonic()
            return self.snapshot()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sdk", "driver", "socket", "initial-output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-sdk", required=True)
    parser.add_argument("--expected-driver", required=True)
    parser.add_argument("--profile", choices=SDK_GAIT_PROFILES, required=True)
    parser.add_argument("--callback", choices=SDK_CALLBACK_NAMES, required=True)
    parser.add_argument("--servo-limits", type=json.loads, required=True,
                        help="Real board pulse limits per servo id, JSON {id: [min, max]}")
    parser.add_argument("--board-source", type=Path, required=True)
    parser.add_argument("--expected-board", required=True)
    parser.add_argument("--active-output-max-age-s", type=float, required=True)
    args = parser.parse_args()
    done = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: done.set())
    signal.signal(signal.SIGINT, lambda *_: done.set())
    control = VendorController(args.sdk, args.driver, args.expected_sdk, args.expected_driver, args.profile, args.callback,
                               args.servo_limits, args.board_source, args.expected_board, args.active_output_max_age_s)
    metadata = control.request({"version": 3, "op": "metadata"})
    pending = args.initial_output.with_suffix(".partial")
    pending.write_text(json.dumps(metadata, indent=2) + "\n")
    pending.replace(args.initial_output)

    def watchdog():
        while not done.wait(.025):
            with control.lock:
                if control.moving and time.monotonic() - control.last_refresh > .3:
                    control.fault = "SDK_HEARTBEAT_EXPIRED"
                    control.halt()
    worker = threading.Thread(target=watchdog, daemon=True)
    worker.start()
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(str(args.socket))
    args.socket.chmod(0o600)
    server.listen(1)
    server.settimeout(.2)
    print(json.dumps({"event": "original_sdk_ready", **metadata}), flush=True)
    try:
        while not done.is_set():
            try:
                peer, _ = server.accept()
            except socket.timeout:
                continue
            peer.settimeout(.2)
            with peer:
                while not done.is_set():
                    try:
                        size = struct.unpack("!I", receive(peer, 4))[0]
                        if not 0 < size <= 32768:
                            raise ValueError("Invalid SDK request size")
                        result = control.request(json.loads(receive(peer, size)))
                        body = json.dumps({"ok": True, "value": result}, allow_nan=False).encode()
                        peer.sendall(struct.pack("!I", len(body)) + body)
                    except (OSError, ValueError, KeyError, RuntimeError) as error:
                        print(json.dumps({"event": "sdk_request_failed", "error": repr(error)}), flush=True)
                        control.halt()
                        break
    finally:
        done.set()
        control.halt()
        control.puppy.end()
        server.close()
        args.socket.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
