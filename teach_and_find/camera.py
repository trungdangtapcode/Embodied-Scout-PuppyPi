"""Project-owned camera evidence records, independent of transport and UI."""

from __future__ import annotations

from dataclasses import dataclass
import time

import numpy as np


def camera_identity(provenance: dict) -> tuple:
    return provenance.get("camera_id"), provenance.get("session_id")


def source_clock_tokens(provenance: dict) -> dict:
    """Source-owned clocks, excluding estimates made on the host receiver."""
    return {
        "source_sequence": provenance.get("sequence"),
        "capture_unix_ns": provenance.get("capture_unix_ns"),
        "sim_stamp_ns": provenance.get("sim_stamp_ns"),
    }


@dataclass(frozen=True)
class CameraFrame:
    image: np.ndarray
    frame_id: str
    captured_at: str
    received_monotonic: float
    age_at_receipt_s: float
    freshness_verified: bool
    provenance: dict

    def age(self, now: float | None = None) -> float:
        return self.age_at_receipt_s + max(
            0.0, (time.monotonic() if now is None else now) - self.received_monotonic
        )
