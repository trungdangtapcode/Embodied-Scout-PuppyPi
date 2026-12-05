"""Monotonic motion authority; expired/replayed epochs require explicit re-arm."""

import math


class MotionAuthority:
    def __init__(self, lease_s, max_forward_m_s, max_yaw_rad_s):
        if not all(math.isfinite(v) and v > 0 for v in (lease_s, max_forward_m_s, max_yaw_rad_s)):
            raise ValueError("Positive finite lease and motion limits are required")
        self.lease_s = lease_s
        self.max_forward = max_forward_m_s
        self.max_yaw = max_yaw_rad_s
        self.epoch = None
        self.sequence = -1
        self.received_at = None
        self.velocity = (0.0, 0.0)
        self.reason = "disarmed"

    def revoke(self, reason):
        self.epoch = None
        self.sequence = -1
        self.received_at = None
        self.velocity = (0.0, 0.0)
        self.reason = reason

    def arm(self, epoch, now, ready):
        if not math.isfinite(now):
            raise ValueError("Invalid monotonic arm clock")
        if not ready or self.epoch is not None:
            raise ValueError("Simulation is unavailable or already armed")
        if not isinstance(epoch, str) or not 12 <= len(epoch) <= 128:
            raise ValueError("Invalid explicit arm epoch")
        self.epoch, self.sequence, self.received_at = epoch, -1, now
        self.reason = "armed"

    def drive(self, epoch, sequence, forward, yaw, now):
        self.tick(now)
        if epoch != self.epoch or self.epoch is None:
            raise ValueError("Arm a fresh simulation epoch before sending commands")
        if not isinstance(sequence, int) or isinstance(sequence, bool) or sequence <= self.sequence:
            self.revoke("replayed_command")
            raise ValueError("Delayed/replayed simulation command rejected")
        if not all(math.isfinite(v) for v in (forward, yaw, now)):
            self.revoke("invalid_command")
            raise ValueError("Nonfinite simulation command")
        if abs(forward) > self.max_forward or abs(yaw) > self.max_yaw:
            self.revoke("out_of_range")
            raise ValueError("Simulation command exceeds the selected profile")
        self.sequence, self.received_at = sequence, now
        self.velocity = (forward, yaw)
        self.reason = "moving" if forward or yaw else "armed"

    def tick(self, now):
        if self.epoch is not None and (now < self.received_at or now - self.received_at > self.lease_s):
            self.revoke("lease_expired")
        return self.velocity

    def can_publish_targets(self, sampled_epoch, targets):
        # An SDK-confirmed halt still takes priority when a fresh Arm arrives during the sample.
        return self.epoch == sampled_epoch or (targets.halt_confirmed and not targets.moving)
