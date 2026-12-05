"""Execute acquired board pulse policy on actual SDK virtual actuator output.

The unchanged SDK emits pulses into original PWMServoControl.setPulse. Latched per-servo targets are decoded using SDK PWMServoParams for puppy.py's original
Gazebo conversion. This is target evidence, never measured servo feedback.
"""

import ast
import hashlib
import math
import threading
import time
from types import SimpleNamespace

POLICY = "original_sdk_output_and_board_setPulse_v1"


def original_set_pulse(path, expected_hash):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected_hash:
        raise RuntimeError("Original PWM board source hash mismatch")
    tree = ast.parse(path.read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PWMServoControl")
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "setPulse")
    namespace = {}
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(path), "exec"), namespace)
    return namespace["setPulse"]


class ServoPulsePolicy:
    def __init__(self, params, limits, board_path, board_hash):
        self.limits = {int(k): list(v) for k, v in limits.items()}
        if set(self.limits) != set(range(1, 9)) or any(
                len(v) != 2 or not all(math.isfinite(x) for x in v)
                or not 500 <= v[0] < v[1] <= 2500 for v in self.limits.values()):
            raise ValueError("Invalid original board thresholds")
        self.set_pulse = original_set_pulse(board_path, board_hash)
        self.accepted = {}
        self.raw = {}
        self.pulse_sequence = 0
        self.servo_timestamps = {}
        self.servo_durations_s = {}
        self.source_monotonic = None
        self.lock = threading.RLock()
        self.clamps = {i: 0 for i in self.limits}
        self.rejections = {i: 0 for i in self.limits}
        self.board = SimpleNamespace(
            pwm_servo_threshold={i: dict(zip(("min", "max"), v)) for i, v in self.limits.items()},
            pwm_servo_duty_now={},
            board=SimpleNamespace(pwm_servo_set_position=self.record))
        self.mapping = []
        for row in (1, 2):
            for col in range(4):
                servo = int(params.ids[row, col])
                sign = float(params.servo_multipliers[row, col])
                neutral = float(params.neutral_angle_degrees[row, col])
                self.mapping.append((servo, sign, math.radians(neutral)))
        if {s for s, _, _ in self.mapping} != set(self.limits):
            raise RuntimeError("SDK PWM servo layout differs from board policy")
        self.scale = float(params.micros_per_rad)
        self.center = float(params.neutral_position_value)
        if (not math.isfinite(self.scale) or not self.scale > 0
                or not math.isfinite(self.center)
                or any(abs(sign) != 1 or neutral != 0 for _, sign, neutral in self.mapping)):
            raise RuntimeError("Unsupported SDK pulse parameter mapping")

    def record(self, seconds, commands):
        accepted_at = time.monotonic()
        for servo, pulse in commands:
            servo = int(servo)
            self.accepted[servo] = float(pulse)
            self.servo_timestamps[servo] = accepted_at
            self.servo_durations_s[servo] = float(seconds)
            self.pulse_sequence += 1
        if commands:
            self.source_monotonic = accepted_at

    def receive(self, servo, pulse, use_time):
        with self.lock:
            servo = int(servo)
            if servo not in self.limits or not all(math.isfinite(v) for v in (pulse, use_time)):
                raise ValueError("Invalid original SDK pulse")
            self.raw[servo] = float(pulse)
            result = self.set_pulse(self.board, servo, pulse, use_time)
            if result is False:
                self.rejections[servo] += 1
                if servo not in self.accepted:
                    raise RuntimeError("Original board rejected initial servo pulse")
            elif self.accepted[servo] != pulse:
                self.clamps[servo] += 1

    def read(self, *, diagnostics=True, include_accepted_times=False):
        with self.lock:
            if set(self.accepted) != set(self.limits):
                raise RuntimeError("Original SDK has not initialized all eight virtual servo targets")
            angles = [(self.accepted[s] - self.center) / (sign * self.scale)
                      for s, sign, _ in self.mapping]
            if diagnostics:
                return angles, self.status_unlocked()
            record = {
                "method": POLICY,
                "pulse_sequence": self.pulse_sequence,
                "source_monotonic": self.source_monotonic,
                "clamps": dict(self.clamps),
                "rejections": dict(self.rejections),
            }
            if include_accepted_times:
                record["per_servo_monotonic"] = dict(self.servo_timestamps)
                record["per_servo_duration_s"] = dict(self.servo_durations_s)
            return angles, record

    def status_unlocked(self):
        return {"method": POLICY, "limits_us": self.limits,
                "clamps": dict(self.clamps), "rejections": dict(self.rejections),
                "raw_pulses_us": dict(self.raw), "accepted_pulses_us": dict(self.accepted),
                "pulse_sequence": self.pulse_sequence, "per_servo_monotonic": dict(self.servo_timestamps), "source_monotonic": self.source_monotonic,
                "per_servo_duration_s": dict(self.servo_durations_s),
                "scope": "actual SDK latched per-servo targets; no atomic gait-frame claim; not physical feedback or servo dynamics",
                "deviation_offsets": "not applied; assembly calibration requires physical measurement"}
