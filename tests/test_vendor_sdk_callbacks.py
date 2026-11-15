"""The joystick profile executes the robot-backup VelocityAutogaitFun unchanged."""

from pathlib import Path
import math
import sys

import numpy as np
import pytest

from teach_and_find.config import VENDOR_SDK_CALLBACKS, VendorSdkSettings

ROOT = Path(__file__).resolve().parents[1]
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
