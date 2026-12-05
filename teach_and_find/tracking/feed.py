"""Bounded camera-to-storage ingestion for a live tracking session."""

import json
import logging
import threading
import time

from teach_and_find.camera import camera_identity
from teach_and_find.storage import AssistantError, EvidenceStore
from teach_and_find.tracking.evidence import frame_record
from teach_and_find.tracking.frames import FrameInbox
from teach_and_find.tracking.profile import FIXED_ADMISSION_SLOTS, validate_profile
from teach_and_find.tracking.schedule import LatestMailbox
from teach_and_find.tracking.service import (
    ACTIVE,
    TrackingService,
    record_tracking_fault,
)

logger = logging.getLogger(__name__)


class TrackingFeed:
    """The camera offers nonblockingly; PNG/SQLite work runs off its thread."""

    def __init__(self, settings):
        self.settings = settings
        validate_profile(settings.tracking)
        self.worker_ownership = None
        self.interest_lock = threading.Lock()
        self.watched_session = None
        if settings.tracking.producer_capacity != 1:
            raise AssistantError(
                "TRACKING_CAPACITY_INVALID",
                "The latest-value policy requires exactly one pending producer frame.",
            )
        self.pending = LatestMailbox()
        self.closed = threading.Event()
        self.thread = None
        self.reported_replacements = 0
        self.last_offer = 0.0

    def start(self):
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def watch(self, session_id):
        with self.interest_lock:
            self.watched_session = session_id

    def unwatch(self, session_id):
        with self.interest_lock:
            if self.watched_session == session_id:
                self.watched_session = None

    def offer(self, frame):
        if self.worker_ownership and self.watched_session is None:
            return
        if self.settings.tracking.profile_version == 3:
            # Keep the newest raw capture even just before the writer is due.
            # Rejecting arrivals by elapsed time aliases two nearly equal clocks.
            self.pending.offer(frame)
            return
        now = time.monotonic()
        if now - self.last_offer < 1 / self.settings.tracking.offer_hz:
            return
        self.last_offer = now
        self.pending.offer(frame)

    def loop(self):
        cfg = self.settings.tracking
        fixed_slots = cfg.admission_schedule == FIXED_ADMISSION_SLOTS
        period = 1 / cfg.offer_hz
        slot_ns = round(period * 1_000_000_000) if fixed_slots else None
        next_take = 0.0
        while not self.closed.is_set():
            if slot_ns is not None:
                # Find the next future boundary after persistence. An overrun
                # skips past boundaries instead of dispatching catch-up work.
                wait_ns = slot_ns - time.monotonic_ns() % slot_ns
                if self.closed.wait(wait_ns / 1_000_000_000):
                    return
            elif cfg.profile_version == 3:
                if self.closed.wait(max(0.0, next_take - time.monotonic())):
                    return
            frame = self.pending.take(wait=not fixed_slots)
            if frame is None:
                if fixed_slots:
                    continue
                return
            watched = self.watched_session
            if self.worker_ownership and watched is None:
                continue
            if not fixed_slots:
                # The minimum interval includes time spent persisting the frame.
                next_take = time.monotonic() + period
            target = None
            try:
                with EvidenceStore(self.settings.assistant.data_dir) as store:
                    row = store.db.execute(
                        "SELECT * FROM tracking_sessions WHERE status IN (?,?,?,?,?)",
                        ACTIVE,
                    ).fetchone()
                    if not row or (self.worker_ownership and row["id"] != watched):
                        if self.worker_ownership:
                            self.unwatch(watched)
                        self.reported_replacements = self.pending.snapshot()[
                            "replacements"
                        ]
                        continue
                    target = (row["id"], row["generation"])
                    ownership = (
                        self.worker_ownership() if self.worker_ownership else None
                    )
                    svc = TrackingService(store, self.settings, ownership)
                    if not svc.check_worker(row):
                        if self.worker_ownership:
                            self.unwatch(watched)
                        continue
                    if time.time() > min(row["expires_at"], row["lease_until"]):
                        svc.finish(row["id"], "failed", "TRACKING_EXPIRED")
                        continue
                    anchor = json.loads(row["anchor_json"])
                    if camera_identity(frame.provenance) != camera_identity(
                        anchor["provenance"]
                    ):
                        svc.finish(row["id"], "failed", "CAMERA_SESSION_CHANGED")
                        continue
                    if frame.captured_at <= anchor["captured_at"]:
                        continue
                    # Stream admission owns source identity across queued,
                    # claimed and completed work; a disposable-row lookup
                    # cannot establish that a source has never been accepted.
                    record = frame_record(store, frame)
                    size = len(store.image_bytes(record["image_sha"]))
                    replacements = self.pending.snapshot()["replacements"]
                    FrameInbox(store, self.settings.tracking).publish(
                        row["id"],
                        row["generation"],
                        record,
                        size,
                        replacements - self.reported_replacements,
                    )
                    self.reported_replacements = replacements
            except Exception as error:
                try:
                    record_tracking_fault(
                        self.settings, target, error, default_code="TRACKING_FEED_FAILED"
                    )
                except Exception:
                    logger.exception("Could not persist the tracking feed fault")

    def close(self):
        self.closed.set()
        self.pending.close()
        if self.thread:
            self.thread.join(timeout=3)
