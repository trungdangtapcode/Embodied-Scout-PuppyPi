"""Transport-independent manual control lease with explicit stop and expiry."""

from __future__ import annotations

from collections import deque
import math
import secrets
import time
from typing import Callable

from teach_and_find.config import Settings
from teach_and_find.mission import PuppyActionCommand
from teach_and_find.storage import AssistantError


class ControlGate:
    """One operator at a time; fresh challenges prevent replaying queued motion.

    The runtime serializes calls under its lock. This class never opens a network
    connection and never claims that a command is a measured movement.
    """

    def __init__(self, settings: Settings, clock: Callable[[], float] = time.monotonic):
        self.settings = settings
        self.clock = clock
        self.owner: str | None = None
        self.epoch: str | None = None
        self.sequence = -1
        self.expires_at = 0.0
        self.command = PuppyActionCommand.clamped(settings.motion, pitch_rad=settings.mobile.manual_pitch_rad)
        self.reason = "disarmed"
        self.challenges: deque[tuple[str, float]] = deque(maxlen=max(32, min(512,
            math.ceil(settings.mobile.control_challenge_s / settings.mobile.control_tick_s) * 8)))

    def challenge(self) -> str:
        # A status must carry a challenge issued for this snapshot. Reusing a
        # token from an earlier tick spends part of the network budget before
        # the new status even leaves the host. The ledger remains bounded.
        token = secrets.token_urlsafe(12)
        self.challenges.append((token, self.clock()))
        return token

    def challenge_age(self, challenge: str) -> float | None:
        return next((self.clock() - issued for token, issued in self.challenges
                     if token == challenge), None)

    def _fresh(self, challenge: str) -> bool:
        age = self.challenge_age(challenge)
        return age is not None and 0 <= age <= self.settings.mobile.control_challenge_s

    @property
    def drive_challenge_s(self) -> float:
        cfg = self.settings.mobile
        return min(cfg.control_challenge_s, cfg.command_lease_s) if cfg.continuous_drive else cfg.control_challenge_s

    def arm(self, owner: str, challenge: str, *, ready: bool) -> str:
        self.tick(ready=ready)
        if not ready:
            raise AssistantError(
                "CONTROL_UNAVAILABLE",
                "A fresh camera and an enabled robot connection are required.",
            )
        if not self._fresh(challenge):
            raise AssistantError(
                "STALE_CONTROL", "Control status expired. Wait for a fresh update."
            )
        if self.owner is not None:
            raise AssistantError("CONTROL_BUSY", "A control session is already active.")
        self.owner = owner
        self.epoch = secrets.token_urlsafe(18)
        self.sequence = -1
        if not self.settings.mobile.continuous_drive:
            self.expires_at = self.clock() + self.settings.mobile.command_lease_s
        self.reason = "armed"
        return self.epoch

    def drive(
        self,
        owner: str,
        epoch: str,
        sequence: int,
        challenge: str,
        forward: float,
        turn: float,
        *,
        ready: bool,
    ) -> PuppyActionCommand:
        self.tick(ready=ready)
        self._require_owner(owner, epoch)
        age = self.challenge_age(challenge)
        if age is None or not 0 <= age <= self.drive_challenge_s or sequence <= self.sequence:
            self.stop("stale_command")
            raise AssistantError(
                "STALE_CONTROL",
                "Delayed or repeated motion was rejected; controls disarmed.",
            )
        if any(
            not math.isfinite(value) or not -1 <= value <= 1
            for value in (forward, turn)
        ):
            self.stop("invalid_command")
            raise AssistantError(
                "INVALID_MOTION", "Motion values must be finite numbers from -1 to 1."
            )
        mobile = self.settings.mobile
        if mobile.continuous_drive and not (forward or turn):
            raise AssistantError("INVALID_MOTION", "Release the held input with a release message.")
        if mobile.drive_mode == "vendor_joystick" and (
            turn not in (-1, 0, 1)
            or 0 < abs(forward) * mobile.manual_speed_cm_s < mobile.manual_forward_min_cm_s - 1e-9
        ):
            # The original joystick only sends fixed turns and 5..25 cm/s.
            self.stop("invalid_command")
            raise AssistantError(
                "INVALID_MOTION", "Motion is outside the original joystick envelope."
            )
        self.sequence = sequence
        self.expires_at = self.clock() + self.settings.mobile.command_lease_s
        self.command = PuppyActionCommand.clamped(
            self.settings.motion,
            vx_cm_s=forward * self.settings.mobile.manual_speed_cm_s,
            yaw_rate_rad_s=turn * self.settings.mobile.manual_yaw_rate_rad_s,
            pitch_rad=self.settings.mobile.manual_pitch_rad,
            description="manual_operator",
        )
        self.reason = "moving" if forward or turn else "armed"
        return self.command

    def _require_owner(self, owner: str, epoch: str) -> None:
        if self.owner is None or owner != self.owner or epoch != self.epoch:
            raise AssistantError("NOT_CONTROLLER", "Arm a new control session before driving.")

    def release(self, owner: str, epoch: str, sequence: int) -> None:
        self._require_owner(owner, epoch)
        if self.expires_at and self.clock() >= self.expires_at:
            raise AssistantError("NOT_CONTROLLER", "The motion lease expired before release.")
        if sequence <= self.sequence:
            raise AssistantError("STALE_CONTROL", "An out-of-order release was ignored.")
        self.sequence = sequence
        self.expires_at = 0.0
        self.command = PuppyActionCommand.clamped(
            self.settings.motion, pitch_rad=self.settings.mobile.manual_pitch_rad,
        )
        self.reason = "armed"

    def stop(self, reason: str = "operator_stop") -> None:
        self.owner = None
        self.epoch = None
        self.expires_at = 0.0
        self.command = PuppyActionCommand.clamped(self.settings.motion, pitch_rad=self.settings.mobile.manual_pitch_rad)
        self.reason = reason
        self.challenges.clear()

    def disconnect(self, owner: str) -> None:
        if owner == self.owner:
            self.stop("operator_disconnected")

    def tick(self, *, ready: bool) -> PuppyActionCommand:
        if self.owner is not None:
            if not ready:
                self.stop("camera_or_connection_lost")
            elif self.expires_at and self.clock() >= self.expires_at:
                self.stop("command_expired")
        return self.command
