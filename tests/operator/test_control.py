"""Manual motion requires a live, exclusive, replay-resistant lease."""

import math
from dataclasses import replace

import pytest

from teach_and_find.config import Settings
from teach_and_find.control import ControlGate
from teach_and_find.storage import AssistantError


def test_lease_expiry_and_stop_reject_old_session_and_queued_arm():
    now = [0.0]
    gate = ControlGate(Settings(), lambda: now[0])
    challenge = gate.challenge()
    epoch = gate.arm("alice", challenge, ready=True)
    assert gate.drive("alice", epoch, 1, challenge, 0.5, 0, ready=True).vx_cm_s == 3
    now[0] = 0.46
    assert gate.tick(ready=True).vx_cm_s == 0
    assert gate.reason == "command_expired"
    with pytest.raises(AssistantError, match="Arm a new"):
        gate.drive("alice", epoch, 2, gate.challenge(), 1, 0, ready=True)
    challenge = gate.challenge()
    gate.stop()
    with pytest.raises(AssistantError, match="expired"):
        gate.arm("alice", challenge, ready=True)


def test_exclusive_owner_and_repeated_sequence_disarm():
    gate = ControlGate(Settings())
    challenge = gate.challenge()
    epoch = gate.arm("alice", challenge, ready=True)
    with pytest.raises(AssistantError, match="already active"):
        gate.arm("bob", challenge, ready=True)
    gate.disconnect("bob")
    assert gate.owner == "alice"
    gate.drive("alice", epoch, 1, challenge, 1, -1, ready=True)
    with pytest.raises(AssistantError, match="repeated"):
        gate.drive("alice", epoch, 1, challenge, 1, -1, ready=True)
    assert gate.owner is None and gate.command.vx_cm_s == 0


def test_continuous_drive_leases_only_motion_and_never_replays_stale_input():
    now = [0.0]
    cfg = Settings()
    cfg = replace(cfg, mobile=replace(cfg.mobile, continuous_drive=True, control_challenge_s=2.5))
    gate = ControlGate(cfg, lambda: now[0])
    epoch = gate.arm("operator", gate.challenge(), ready=True)
    now[0] = 5.0
    assert gate.tick(ready=True).vx_cm_s == 0 and gate.owner == "operator"
    for sequence in range(1, 14):
        now[0] += 0.10
        gate.drive("operator", epoch, sequence, gate.challenge(), 1, 0, ready=True)
    with pytest.raises(AssistantError, match="out-of-order"):
        gate.release("operator", epoch, 12)
    gate.release("operator", epoch, 14)
    assert gate.tick(ready=True).vx_cm_s == 0 and gate.owner == "operator"
    old = gate.challenge()
    now[0] += 0.46
    with pytest.raises(AssistantError, match="Delayed"):
        gate.drive("operator", epoch, 15, old, 1, 0, ready=True)
    assert gate.owner is None and gate.command.vx_cm_s == 0
    epoch = gate.arm("operator", gate.challenge(), ready=True)
    gate.drive("operator", epoch, 1, gate.challenge(), 1, 0, ready=True)
    now[0] += 0.46
    assert gate.tick(ready=True).vx_cm_s == 0 and gate.reason == "command_expired"
    with pytest.raises(AssistantError, match="Arm a new"):
        gate.drive("operator", epoch, 2, gate.challenge(), 1, 0, ready=True)


@pytest.mark.parametrize("value", [math.nan, math.inf, -1.1, 1.1])
def test_invalid_motion_never_reaches_execution(value):
    gate = ControlGate(Settings())
    challenge = gate.challenge()
    epoch = gate.arm("alice", challenge, ready=True)
    with pytest.raises(AssistantError):
        gate.drive("alice", epoch, 0, challenge, value, 0, ready=True)
    assert gate.owner is None and gate.command.vx_cm_s == 0


def test_camera_loss_and_expired_challenge_stop_even_with_recent_lease():
    now = [0.0]
    gate = ControlGate(Settings(), lambda: now[0])
    old = gate.challenge()
    epoch = gate.arm("alice", old, ready=True)
    now[0] = 0.3
    gate.drive("alice", epoch, 0, gate.challenge(), 1, 0, ready=True)
    now[0] = 0.5
    with pytest.raises(AssistantError, match="Delayed"):
        gate.drive("alice", epoch, 1, old, 1, 0, ready=True)
    epoch = gate.arm("alice", gate.challenge(), ready=True)
    gate.drive("alice", epoch, 0, gate.challenge(), 1, 0, ready=True)
    assert gate.tick(ready=False).vx_cm_s == 0
    assert gate.owner is None


def test_each_status_challenge_has_its_own_unchanged_network_budget():
    now = [0.0]
    gate = ControlGate(Settings(), lambda: now[0])
    old = gate.challenge()
    now[0] = 0.07
    fresh = gate.challenge()
    assert fresh != old
    now[0] = 0.50
    assert not gate._fresh(old)
    assert gate._fresh(fresh)
    now[0] = 0.53
    assert not gate._fresh(fresh)


def _joystick_settings():
    from dataclasses import replace

    cfg = Settings()
    return replace(
        cfg,
        motion=replace(cfg.motion, max_vx_cm_s=25.0),
        mobile=replace(cfg.mobile, drive_mode="vendor_joystick", manual_speed_cm_s=25.0,
                       manual_yaw_rate_rad_s=math.radians(20), manual_forward_min_cm_s=5.0,
                       manual_forward_default_cm_s=15.0),
    )


def test_vendor_joystick_mode_sends_original_fixed_turn_and_speed_envelope():
    gate = ControlGate(_joystick_settings())
    challenge = gate.challenge()
    epoch = gate.arm("alice", challenge, ready=True)
    command = gate.drive("alice", epoch, 1, challenge, 15 / 25, 1, ready=True)
    assert command.vx_cm_s == pytest.approx(15) and command.yaw_rate_rad_s == pytest.approx(math.radians(20))
    assert gate.drive("alice", epoch, 2, challenge, -1, -1, ready=True).vx_cm_s == pytest.approx(-25)
    assert gate.drive("alice", epoch, 3, challenge, 0, 0, ready=True).vx_cm_s == 0


@pytest.mark.parametrize("forward,turn", [(0.1, 0), (-0.19, 0), (0.6, 0.5), (0, -0.3)])
def test_vendor_joystick_mode_rejects_speeds_and_turns_no_vendor_client_sends(forward, turn):
    gate = ControlGate(_joystick_settings())
    challenge = gate.challenge()
    epoch = gate.arm("alice", challenge, ready=True)
    with pytest.raises(AssistantError, match="original joystick envelope"):
        gate.drive("alice", epoch, 1, challenge, forward, turn, ready=True)
    assert gate.owner is None and gate.command.vx_cm_s == 0 and gate.reason == "invalid_command"
