"""Bounded pairing of real Gazebo RGB messages and native capture-clock metadata."""

import math


class CameraMailbox:
    def __init__(self, capacity=2):
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 1:
            raise ValueError("Positive finite mailbox capacity is required")
        self.capacity = capacity
        self.images = {}
        self.clocks = {}
        self.latest = None
        self.sequence = 0
        self.replaced = 0
        self.last_stamp = None

    def _bound(self, values):
        while len(values) > self.capacity:
            values.pop(next(iter(values)))
            self.replaced += 1

    def image(self, stamp_ns, image):
        self.images[stamp_ns] = image
        self._bound(self.images)
        return self._match(stamp_ns)

    def clock(self, metadata):
        if (metadata.get("schema_version") != 1 or
                metadata.get("clock_basis") != "gazebo_render_callback_wall_clock" or
                not isinstance(metadata.get("capture_unix_ns"), int) or
                not isinstance(metadata.get("sim_stamp_ns"), int)):
            raise ValueError("Missing/invalid native camera capture-clock metadata")
        stamp_ns = metadata["sim_stamp_ns"]
        self.clocks[stamp_ns] = metadata
        self._bound(self.clocks)
        return self._match(stamp_ns)

    def _match(self, stamp_ns):
        if stamp_ns not in self.images or stamp_ns not in self.clocks:
            return None
        image, clock = self.images.pop(stamp_ns), self.clocks.pop(stamp_ns)
        if self.last_stamp is not None and stamp_ns <= self.last_stamp:
            raise ValueError("Camera simulation clock reset/replay; restart the session")
        self.last_stamp = stamp_ns
        self.sequence += 1
        self.latest = (self.sequence, image, clock)
        return self.latest

    def age(self, now_unix_ns):
        if self.latest is None:
            return None
        value = (now_unix_ns - self.latest[2]["capture_unix_ns"]) / 1e9
        return value if math.isfinite(value) and value >= 0 else None
