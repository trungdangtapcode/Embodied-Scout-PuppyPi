"""One independent phone camera mailbox; never a robot-control camera source."""

import io
import threading
import time
from uuid import uuid4

from PIL import Image

from teach_and_find.library import utc_now
from teach_and_find.storage import AssistantError


class PhoneObserver:
    def __init__(self, settings):
        self.cfg = settings.mobile
        self.lock = threading.Lock()
        self.upload = threading.Lock()
        self.session = None
        self.jpeg = None

    def start(self, owner):
        with self.lock:
            if (
                self.session
                and time.monotonic() - self.session["received_monotonic"]
                < self.cfg.observer_expiry_s
            ):
                raise AssistantError(
                    "OBSERVER_BUSY",
                    "The phone observer is already owned; stop it first.",
                )
            self.session = {
                "id": str(uuid4()),
                "owner": owner,
                "sequence": -1,
                "started_at": utc_now(),
                "received_at": None,
                "received_monotonic": time.monotonic(),
                "capture_unix_ms": None,
                "width": None,
                "height": None,
            }
            self.jpeg = None
            return self.status()

    def status(self):
        # Callers of this method may already own the lock.
        s = self.session
        if not s:
            return {"session": None}
        age = time.monotonic() - s["received_monotonic"]
        return {
            "session": {
                k: v for k, v in s.items() if k not in {"owner", "received_monotonic"}
            },
            "available": self.jpeg is not None and age < self.cfg.observer_expiry_s,
            "receipt_age_s": age,
            "capture_clock": "phone_wall_clock",
            "capture_clock_uncertainty_s": None,
            "calibration_revision": None,
            "source_age_s": None,
            "method": "Browser camera; unsynchronized external viewpoint, no localization or identity fusion",
        }

    def _owned(self, ident, owner):
        if (
            not self.session
            or self.session["id"] != ident
            or self.session["owner"] != owner
        ):
            raise AssistantError(
                "OBSERVER_OWNER",
                "This phone camera session is not owned by this device.",
            )
        if (
            time.monotonic() - self.session["received_monotonic"]
            >= self.cfg.observer_expiry_s
        ):
            raise AssistantError(
                "OBSERVER_EXPIRED", "Start a new phone session after camera timeout."
            )

    def receive(self, ident, owner, sequence, captured, jpeg):
        if not self.upload.acquire(blocking=False):
            raise AssistantError(
                "OBSERVER_BUSY", "One phone image upload may be processed at a time."
            )
        try:
            with self.lock:
                self._owned(ident, owner)
                if sequence <= self.session["sequence"]:
                    raise AssistantError(
                        "OBSERVER_SEQUENCE",
                        "Replayed or reordered phone frame rejected.",
                    )
            if not jpeg or len(jpeg) > self.cfg.observer_max_bytes:
                raise AssistantError(
                    "OBSERVER_SIZE", "Phone image exceeds the byte limit."
                )
            try:
                with Image.open(io.BytesIO(jpeg)) as image:
                    width, height = image.size
                    if (
                        image.format != "JPEG"
                        or width * height > self.cfg.observer_max_pixels
                    ):
                        raise ValueError("Image must be a bounded JPEG")
                    image.verify()
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                raise AssistantError(
                    "OBSERVER_IMAGE", "Invalid or oversized phone JPEG."
                ) from error
            with self.lock:
                self._owned(ident, owner)
                self.session.update(
                    sequence=sequence,
                    capture_unix_ms=captured,
                    received_at=utc_now(),
                    received_monotonic=time.monotonic(),
                    width=width,
                    height=height,
                )
                self.jpeg = jpeg
                return self.status()
        finally:
            self.upload.release()

    def image(self, ident, sequence):
        with self.lock:
            if (
                not self.session
                or self.session["id"] != ident
                or self.session["sequence"] != sequence
                or not self.status()["available"]
            ):
                raise AssistantError(
                    "OBSERVER_FRAME_NOT_FOUND", "Phone frame expired or was replaced."
                )
            return self.jpeg

    def stop(self, ident, owner):
        with self.lock:
            if self.session and self.session["id"] == ident:
                if self.session["owner"] != owner:
                    raise AssistantError(
                        "OBSERVER_OWNER", "Only this phone may stop its camera session."
                    )
                self.session = None
                self.jpeg = None
