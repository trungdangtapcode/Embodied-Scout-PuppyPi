"""Private Unix-socket adapter around the unchanged vendor ARM controller.

Only virtual servo recording is selected. No board, serial, GPIO or real robot.
Original stance, velocity callback and joint conversion come from pinned source.
"""

import argparse
import ast
import fcntl
import hashlib
import json
import math
import os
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
from sdk_wire import read_frame

from probe_vendor_sdk import SDK_CALLBACK_NAMES, SDK_GAIT_PROFILES, original_profile, original_geometry, original_joint_conversion, original_velocity_callback


def mark(timing, stage):
    if timing is not None:
        timing[stage] = (time.monotonic(), time.thread_time())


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
        self.last_motion_stop = None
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

    def heartbeat_expired(self):
        return self.moving and time.monotonic() - self.last_refresh > .3

    def halt(self):
        with self.lock:
            if self.heartbeat_expired():
                self.fault = "SDK_HEARTBEAT_EXPIRED"
            started_ns = time.time_ns() if self.moving else None
            self.velocity(self.holder, SimpleNamespace(x=0., y=0., yaw_rate=0.))
            returned = (time.time_ns(), time.monotonic()) if started_ns is not None else None
            self.moving = False
            self.last_source = None
            self.record_zero_callback(started_ns, returned, "halt")

    def record_zero_callback(self, started_ns, returned, cause):
        self.stop_count += 1
        if returned is not None:
            returned_ns, returned_monotonic = returned
            self.last_motion_stop = {
                "stop_count": self.stop_count,
                "command_count": self.command_count,
                "cause": cause,
                "callback_entered_unix_ns": started_ns,
                "callback_returned_unix_ns": returned_ns,
                "callback_returned_monotonic": returned_monotonic,
            }

    def snapshot(self, timing=None, *, diagnostics=True):
        if self.errors:
            raise RuntimeError("Original SDK worker failed: " + repr(self.errors))
        mark(timing, "snapshot_enter")
        coords = self.puppy.get_coord().copy() if diagnostics else None
        mark(timing, "coords_read")
        stopped_transition = not self.moving and self.last_motion_stop is not None
        pulse_angles, pulse_record = self.servo_policy.read(
            diagnostics=diagnostics, include_accepted_times=stopped_transition,
        )
        mark(timing, "pulse_read")
        if (self.moving and time.monotonic() - max(pulse_record["source_monotonic"], self.motion_started)
                > self.active_output_max_age_s):
            raise RuntimeError("ORIGINAL_SDK_ACTIVE_PULSE_OUTPUT_STALE")
        targets = self.joint_conversion(pulse_angles)
        if len(targets) != 8 or not self.np.isfinite(targets).all():
            raise RuntimeError("Invalid original joint output")
        self.sequence += 1
        sample = {"session": self.session, "sequence": self.sequence,
                "snapshot_monotonic": time.monotonic(),
                "timestamp_basis": "read_of_held_original_sdk_virtual_target_not_physical_feedback",
                "sequence_basis": "snapshot_read_counter_not_sdk_internal_generation",
                "positions": dict(zip(self.names, map(float, targets))),
                "command_count": self.command_count, "stop_count": self.stop_count,
                "last_motion_stop": self.last_motion_stop,
                "servo_policy": {k: pulse_record[k] for k in ("method", "pulse_sequence", "source_monotonic", "clamps", "rejections")},
                "fault": self.fault}
        if stopped_transition:
            pulse_times = pulse_record["per_servo_monotonic"]
            pulse_durations = pulse_record["per_servo_duration_s"]
            sample["accepted_pulse_monotonic_by_joint"] = {
                name: pulse_times[servo]
                for name, (servo, _, _) in zip(self.names, self.servo_policy.mapping)
            }
            sample["accepted_pulse_duration_s_by_joint"] = {
                name: pulse_durations[servo]
                for name, (servo, _, _) in zip(self.names, self.servo_policy.mapping)
            }
        if diagnostics:
            with self.pulse_lock:
                sample.update(coords_cm=coords.tolist(), virtual_servo_calls=self.pulses,
                              last_virtual_servo_monotonic=self.last_pulse_at)
        return sample

    def request(self, payload, timing=None):
        with self.lock:
            mark(timing, "request_lock_enter")
            if payload.get("version") != 3:
                raise ValueError("Unsupported SDK protocol")
            # A delayed request can reach this lock before the watchdog runs.
            if self.heartbeat_expired():
                self.halt()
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
            admitted_at = time.monotonic()
            if (type(deadline) not in (int, float) or not math.isfinite(deadline)
                    or admitted_at > deadline):
                raise RuntimeError("SDK_REQUEST_EXPIRED_BEFORE_EXECUTION")
            active = payload.get("active")
            if type(active) is not bool:
                raise ValueError("Explicit motion activity required")
            force_halt = payload.get("force_halt")
            if type(force_halt) is not bool:
                raise ValueError("Explicit halt-generation flag required")
            diagnostics = payload.get("include_diagnostics", True)
            if type(diagnostics) is not bool:
                raise ValueError("Invalid diagnostics selection")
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
                # While the SDK is idle, browser neutral heartbeats only
                # renew the lease. Calling the vendor zero callback again
                # can restart its 100 ms stance request.
                if source != self.last_source and (self.moving or any(values)):
                    was_moving = self.moving
                    started_ns = time.time_ns() if was_moving and not any(values) else None
                    mark(timing, "velocity_enter")
                    self.velocity(self.holder, SimpleNamespace(x=values[0], y=0., yaw_rate=values[1]))
                    mark(timing, "velocity_returned")
                    returned = (time.time_ns(), time.monotonic()) if started_ns is not None else None
                    self.last_source = source
                    self.command_count += 1
                    self.moving = bool(any(values))
                    if self.moving and not was_moving:
                        self.motion_started = time.monotonic()
                    if not self.moving:
                        self.record_zero_callback(started_ns, returned, "zero_command")
            if not active and self.moving:
                self.halt()
            if active and not self.moving:
                raise RuntimeError("Active motion lacks a newly admitted original command")
            # A paused vendor callback cannot grant a new heartbeat on return.
            self.last_refresh = admitted_at
            if self.heartbeat_expired():
                self.halt()
                raise RuntimeError(self.fault)
            return self.snapshot(timing, diagnostics=diagnostics)


def record_rpc_timing(timing, payload, error=None, result=None):
    if timing is None:
        return
    end = time.monotonic()
    deadline = payload.get("deadline_monotonic") if payload else None
    first = timing.get("header_read", (end, None))[0]
    event = {"event": "sdk_rpc_timing", "op": payload.get("op") if payload else None,
             "active": payload.get("active") if payload else None,
             "force_halt": bool(payload and payload.get("force_halt") is True),
             "new_command": bool(payload.get("command")) if payload else False,
             "deadline_monotonic": deadline,
             "result_command_count": result.get("command_count") if isinstance(result, dict) else None,
             "result_stop_count": result.get("stop_count") if isinstance(result, dict) else None,
             "result_sequence": result.get("sequence") if isinstance(result, dict) else None,
             "times": {**{k: v[0] for k, v in timing.items()}, "end": end},
             "thread_cpu": {**{k: v[1] for k, v in timing.items()}, "end": time.thread_time()},
             "error": repr(error) if error else None}
    if (error is None and not event["force_halt"] and end - first < .02
            and (not isinstance(deadline, (int, float)) or deadline - end > .01)):
        return event
    print(json.dumps(event), flush=True)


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
    parser.add_argument("--python-switch-s", type=float,
                        help="Explicit CPython thread-switch interval for the compatibility worker")
    args = parser.parse_args()
    if args.python_switch_s is not None:
        if not .0005 <= args.python_switch_s <= .005:
            parser.error("Python thread-switch interval must be between 0.5 and 5 ms")
        sys.setswitchinterval(args.python_switch_s)
    with args.socket.with_suffix(".lock").open("a") as ownership:
        fcntl.flock(ownership, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.socket.is_socket():
            args.socket.unlink()
        serve(args)


def serve(args):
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
                if control.heartbeat_expired():
                    control.halt()
    worker = threading.Thread(target=watchdog, daemon=True)
    worker.start()
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(str(args.socket))
    args.socket.chmod(0o600)
    server.listen(1)
    server.settimeout(.2)
    trace_rpc = os.environ.get("PUPPYPI_SDK_RPC_TRACE") == "1"
    print(json.dumps({"event": "original_sdk_ready", "python_switch_s": sys.getswitchinterval(), **metadata}), flush=True)
    try:
        while not done.is_set():
            try:
                peer, _ = server.accept()
            except socket.timeout:
                continue
            peer.settimeout(.2)
            with peer:
                previous_response = None
                while not done.is_set():
                    timing, payload, result = ({} if trace_rpc else None), None, None
                    try:
                        observe_header = (lambda: mark(timing, "header_read")) if timing is not None else None
                        frame = read_frame(peer, on_header=observe_header)
                        mark(timing, "request_frame_read")
                        payload = json.loads(frame)
                        mark(timing, "payload_read")
                        result = control.request(payload, timing)
                        mark(timing, "request_done")
                        body = json.dumps({"ok": True, "value": result}, allow_nan=False, separators=(",", ":")).encode()
                        mark(timing, "response_encoded")
                        reply = struct.pack("!I", len(body)) + body
                        mark(timing, "response_send_started")
                        peer.sendall(reply)
                        mark(timing, "response_send_completed")
                        previous_response = record_rpc_timing(timing, payload, result=result)
                    except (OSError, ValueError, KeyError, RuntimeError) as error:
                        if previous_response is not None:
                            previous_response["event"] = "sdk_rpc_previous_response"
                            print(json.dumps(previous_response), flush=True)
                        record_rpc_timing(timing, payload, error, result)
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
