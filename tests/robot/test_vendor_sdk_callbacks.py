"""The joystick profile executes the robot-backup VelocityAutogaitFun unchanged."""

from pathlib import Path
import math
import sys

import numpy as np
import pytest

from teach_and_find.config import VENDOR_SDK_CALLBACKS, VendorSdkSettings

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from probe_vendor_sdk import SDK_GAIT_PROFILES, original_profile, original_velocity_callback  # noqa: E402

DRIVER = ROOT / VendorSdkSettings().driver_dir / "puppy.py"
pytestmark = pytest.mark.skipif(not DRIVER.is_file(), reason="private robot backup is not present")


class Recorder:
    def __init__(self):
        self.calls = []
        self.puppy = self

    def stance(self, *args):
        return args

    def __getattr__(self, name):
        return lambda *args, **kwargs: self.calls.append((name, args, kwargs))


def test_every_sdk_profile_names_an_original_callback_and_gait():
    assert set(VENDOR_SDK_CALLBACKS) == set(SDK_GAIT_PROFILES)
    assert VENDOR_SDK_CALLBACKS["joystick-autogait"] == "VelocityAutogaitFun"


def test_joystick_profile_runs_original_autogait_with_private_gait_state():
    pose, gait, name = original_profile(DRIVER, np, "joystick-autogait")
    assert name == "original_joystick_autogait_Stand_GaitConfigFast_v1"
    callback = original_velocity_callback(DRIVER, np, pose, "VelocityAutogaitFun", gait)
    holder = Recorder()
    callback(holder, type("Velocity", (), {"x": -15.0, "y": 0.0, "yaw_rate": math.radians(20)})())
    gait_call = next(c for c in holder.calls if c[0] == "gait_config")
    move_call = next(c for c in holder.calls if c[0] == "move")
    # Original speed-derived timing and the robot copy's reverse-yaw convention.
    assert gait_call[2]["overlap_time"] == pytest.approx(min(0.45 - 15 * 0.023, 0.23 - math.radians(20) * 0.37))
    assert move_call[2]["yaw_rate"] == pytest.approx(-math.radians(20))
    assert gait["overlap_time"] == pytest.approx(0.1) and gait["z_clearance"] == 5


def test_unknown_callback_is_rejected_without_substitution():
    pose, gait, _ = original_profile(DRIVER, np, "stand-slow")
    with pytest.raises(ValueError, match="Unsupported original velocity callback"):
        original_velocity_callback(DRIVER, np, pose, "VelocityMoveFun", gait)


def test_real_board_pulse_limits_are_read_from_the_robot_backup():
    from vendor_sdk_runtime import original_servo_limits

    limits = original_servo_limits(VendorSdkSettings())
    assert limits[2] == [650, 2300] and limits[6] == [650, 2300]
    assert limits[4] == [700, 2350] and limits[8] == [700, 2350]
    assert all(limits[servo] == [500, 2500] for servo in (1, 3, 5, 7))



def test_original_board_clamps_thresholds_and_rejects_global_range():
    from types import SimpleNamespace
    from vendor_servo_policy import original_set_pulse

    cfg = VendorSdkSettings()
    path = ROOT / cfg.servo_board_dir / "pwm_servo_control.py"
    method = original_set_pulse(path, cfg.pwm_servo_control_sha256)
    emitted = []
    virtual = SimpleNamespace(
        board=SimpleNamespace(pwm_servo_set_position=lambda *a: emitted.append(a)),
        pwm_servo_threshold={2: {"min": 650, "max": 2300}},
        pwm_servo_duty_now={})
    method(virtual, 2, 564, 100)
    assert emitted == [(0.1, [[2, 650]])]
    assert virtual.pwm_servo_duty_now[2] == 650
    # The original board rejects these rather than clamping to 500 or 2500.
    for rejected in (499, 2501):
        assert method(virtual, 2, rejected, 100) is False
        assert len(emitted) == 1
        assert virtual.pwm_servo_duty_now[2] == 650


def test_changed_board_source_is_rejected(tmp_path):
    from vendor_servo_policy import original_set_pulse

    path = tmp_path / "pwm_servo_control.py"
    path.write_text("raise RuntimeError('must not execute changed source')")
    with pytest.raises(RuntimeError, match="source hash mismatch"):
        original_set_pulse(path, VendorSdkSettings().pwm_servo_control_sha256)


def test_board_rejection_does_not_refresh_the_held_servo_target():
    from types import SimpleNamespace

    from vendor_sdk_runtime import original_servo_limits
    from vendor_servo_policy import ServoPulsePolicy

    cfg = VendorSdkSettings()
    params = SimpleNamespace(
        ids=np.array([[0, 0, 0, 0], [1, 2, 3, 4], [5, 6, 7, 8]]),
        servo_multipliers=np.ones((3, 4)),
        neutral_angle_degrees=np.zeros((3, 4)),
        micros_per_rad=500,
        neutral_position_value=1500,
    )
    policy = ServoPulsePolicy(
        params, original_servo_limits(cfg),
        ROOT / cfg.servo_board_dir / "pwm_servo_control.py", cfg.pwm_servo_control_sha256,
    )
    for servo in range(1, 9):
        policy.receive(servo, 1500, 100)
    angles, original = policy.read()
    assert original["per_servo_duration_s"] == dict.fromkeys(range(1, 9), 0.1)

    policy.receive(2, 499, 40_000)
    rejected_angles, rejected = policy.read()
    assert rejected_angles == angles
    assert rejected["rejections"][2] == original["rejections"][2] + 1
    assert rejected["per_servo_monotonic"] == original["per_servo_monotonic"]
    assert rejected["per_servo_duration_s"] == original["per_servo_duration_s"]
    assert rejected["source_monotonic"] == original["source_monotonic"]
    assert rejected["pulse_sequence"] == original["pulse_sequence"]

    policy.receive(2, 564, 40_000)
    accepted_angles, accepted = policy.read()
    assert accepted["accepted_pulses_us"][2] == 650
    assert accepted["clamps"][2] == original["clamps"][2] + 1
    assert accepted["per_servo_duration_s"] == {**original["per_servo_duration_s"], 2: 30.0}
    assert accepted["per_servo_monotonic"][2] > original["per_servo_monotonic"][2]
    assert accepted["pulse_sequence"] == original["pulse_sequence"] + 1
    assert accepted_angles[1] != angles[1]
