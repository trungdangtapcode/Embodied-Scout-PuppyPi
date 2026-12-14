"""Bounded live camera evidence shared by Capture, Drive and Telemetry."""

from __future__ import annotations

from _thread import RLock
from collections import OrderedDict
from dataclasses import replace
import logging
import math

import cv2
import numpy as np

from teach_and_find.camera import CameraFrame, camera_identity, source_clock_tokens
from teach_and_find.config import MobileSettings
from teach_and_find.errors import AssistantError


class ConcurrentFrameReads:
    """Suppress an overlapping request only for the same authenticated viewer and exposure."""

    def __init__(self):
        self._sent: OrderedDict[tuple[str, str], str] = OrderedDict()
        self._lock = RLock()

    def overlaps(self, session: str, token: str, peer: str | None, frame_id: str) -> bool:
        current = (session, token)
        with self._lock:
            if self._sent.get(current) == frame_id or (peer and self._sent.get((session, peer)) == frame_id):
                return True
            self._sent[current] = frame_id
            if peer:
                # The second read can arrive first. Only reserve this exposure
                # for that specific in-flight peer. A retry has a fresh token.
                self._sent.setdefault((session, peer), frame_id)
            while len(self._sent) > 256:
                self._sent.popitem(last=False)
        return False


class CameraFrameBuffer:
    """One camera producer. Publication shares the runtime's authority lock."""

    def __init__(self, settings: MobileSettings, lock: RLock):
        self._settings = settings
        self._lock = lock
        # Drive sends the ID of the painted image. Retain that exact evidence
        # across its full acceptance window even when capture is much faster
        # than the browser. The producer admits at most one image per poll.
        self.capacity = max(settings.frame_buffer_size, 1 + math.ceil(settings.max_frame_age_s / settings.frame_poll_s))
        self._frames: OrderedDict[str, tuple[CameraFrame, bytes]] = OrderedDict()
        self._conflicted: set[str] = set()
        self.latest: CameraFrame | None = None

    def prepare(self, sample: CameraFrame) -> tuple[CameraFrame, bytes]:
        with self._lock:
            stored = self._frames.get(sample.frame_id)
            conflicted = sample.frame_id in self._conflicted
        if stored is not None:
            original, _ = stored
            # Repeated relay reads can change host receipt time and delay.
            # Preserve the first timestamp and JPEG for the source identity.
            if (conflicted
                    or original.freshness_verified != sample.freshness_verified
                    or camera_identity(original.provenance) != camera_identity(sample.provenance)
                    or source_clock_tokens(original.provenance) != source_clock_tokens(sample.provenance)
                    or original.provenance.get("intrinsics") != sample.provenance.get("intrinsics")
                    or original.provenance.get("ros_stamp_ns") != sample.provenance.get("ros_stamp_ns")
                    or not np.array_equal(original.image, sample.image)):
                with self._lock:
                    self._conflicted.add(sample.frame_id)
                raise AssistantError(
                    "CAMERA_SOURCE_CONFLICT", "The camera reused a frame ID with different evidence."
                )
            return stored

        quality = self._settings.jpeg_quality
        ok, encoded = cv2.imencode(".jpg", sample.image, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
        if not ok:
            raise ValueError("Cannot encode camera frame.")
        sample = replace(sample, provenance={**sample.provenance, "operator_encoding": {
            "codec": "jpeg", "quality": quality,
            "width": sample.image.shape[1], "height": sample.image.shape[0],
        }})
        return sample, encoded.tobytes()

    def publish(self, sample: CameraFrame, jpeg: bytes) -> None:
        with self._lock:
            self._frames[sample.frame_id] = (sample, jpeg)
            while len(self._frames) > self.capacity:
                evicted, _ = self._frames.popitem(last=False)
                self._conflicted.discard(evicted)
            self.latest = sample

    def jpeg(self, frame_id: str | None) -> bytes | None:
        if frame_id is None:
            return None
        with self._lock:
            stored = self._frames.get(frame_id)
            return stored[1] if stored else None

    def is_fresh(self, sample: CameraFrame | None) -> bool:
        with self._lock:
            return bool(sample and sample.freshness_verified and sample.frame_id not in self._conflicted
                        and sample.age() <= self._settings.max_frame_age_s)

    def frame(
        self, frame_id: str | None = None, *, require_fresh: bool = False,
    ) -> tuple[CameraFrame, bytes]:
        with self._lock:
            frame_id = frame_id or (self.latest.frame_id if self.latest else None)
            result = self._frames.get(frame_id) if frame_id is not None else None
            if result is None:
                raise AssistantError("FRAME_UNAVAILABLE", "The camera frame is no longer available.")
            if require_fresh:
                self._require_fresh(result[0])
            return result

    def _require_fresh(self, sample: CameraFrame) -> None:
        if sample.frame_id in self._conflicted:
            raise AssistantError("CAPTURE_CONFLICT", "The camera provided contradictory evidence for this frame.")
        if self.latest and sample.provenance.get("session_id") != self.latest.provenance.get("session_id"):
            raise AssistantError("STALE_FRAME", "The camera source restarted. Wait for a current frame.")
        if not self.is_fresh(sample):
            logging.getLogger(__name__).warning(
                "frame_rejected code=STALE_FRAME frame_id=%s age_s=%.3f max_age_s=%.3f verified=%s",
                sample.frame_id, sample.age(), self._settings.max_frame_age_s, sample.freshness_verified,
            )
            raise AssistantError("STALE_FRAME", "A fresh, timestamped displayed frame is required.")

    def window(self, frame_id: str, limit: int) -> list[CameraFrame]:
        """Freeze a bounded same-session window ending at the displayed fresh frame."""
        with self._lock:
            end, _ = self.frame(frame_id, require_fresh=True)
            identity = camera_identity(end.provenance)
            candidates = []
            for sample, _ in self._frames.values():
                if camera_identity(sample.provenance) == identity:
                    candidates.append(sample)
                if sample.frame_id == frame_id:
                    break
            selected = candidates[-limit:]
            if any(sample.frame_id in self._conflicted for sample in selected):
                raise AssistantError(
                    "CAPTURE_CONFLICT",
                    "A frame in this camera window has conflicting source data. Wait for newer frames and retry.",
                )
            return selected
