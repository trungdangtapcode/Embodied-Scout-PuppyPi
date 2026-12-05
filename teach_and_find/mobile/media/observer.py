"""One independent phone camera mailbox; never a robot-control camera source."""

from collections.abc import Callable
import io
import threading
import time
from uuid import uuid4

from PIL import Image

from teach_and_find.library import utc_now
from teach_and_find.storage import AssistantError


class PhoneObserver:
    def __init__(self, settings, paired: Callable[[str], bool]):
        self.cfg = settings.mobile
        self.paired = paired
        self.lock = threading.Lock()
        self.upload = threading.Lock()
        self.session = None
        self.jpeg = None

    def _current_session(self):
        # All callers hold the mailbox lock. Authorization may have changed
        # since the route admitted a request or began decoding its JPEG.
        if self.session and not self.paired(self.session["owner"]):
            self.session = None
            self.jpeg = None
        return self.session

    def start(self, owner):
        with self.lock:
            if not self.paired(owner):
                raise AssistantError("OBSERVER_OWNER", "Pair this device again before sharing its camera.")
            current = self._current_session()
            if (
                current
                and time.monotonic() - current["received_monotonic"]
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
        s = self._current_session()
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
        current = self._current_session()
        if (
            not current
            or current["id"] != ident
            or current["owner"] != owner
        ):
            raise AssistantError(
                "OBSERVER_OWNER",
                "This phone camera session is not owned by this device.",
            )
        if (
            time.monotonic() - current["received_monotonic"]
            >= self.cfg.observer_expiry_s
        ):
            raise AssistantError(
                "OBSERVER_EXPIRED", "Start a new phone session after camera timeout."
            )
        return current

    def receive(self, ident, owner, sequence, captured, jpeg):
        if not self.upload.acquire(blocking=False):
            raise AssistantError(
                "OBSERVER_BUSY", "One phone image upload may be processed at a time."
            )
        try:
            with self.lock:
                current = self._owned(ident, owner)
                if sequence <= current["sequence"]:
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
                current = self._owned(ident, owner)
                current.update(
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
            session = self._current_session()
            receipt_age = (
                time.monotonic() - session["received_monotonic"] if session else float("inf")
            )
            if (
                not session
                or session["id"] != ident
                or session["sequence"] != sequence
                or self.jpeg is None
                or receipt_age >= self.cfg.observer_expiry_s
            ):
                raise AssistantError(
                    "OBSERVER_FRAME_NOT_FOUND", "Phone frame expired or was replaced."
                )
            return self.jpeg, receipt_age * 1000

    def stop(self, ident, owner):
        with self.lock:
            if self.session and self.session["id"] == ident:
                if self.session["owner"] != owner:
                    raise AssistantError(
                        "OBSERVER_OWNER", "Only this phone may stop its camera session."
                    )
                self.session = None
                self.jpeg = None
