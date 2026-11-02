"""Bounded, read-only session evidence; recording never owns motion authority."""

from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import queue
import sqlite3
import threading
import time
from uuid import UUID, uuid4

from teach_and_find.library import utc_now
from teach_and_find.storage import AssistantError


class Recordings:
    def __init__(self, settings, runtime):
        self.cfg = settings.mobile
        self.runtime = runtime
        self.path = Path(settings.assistant.data_dir) / "console-recordings.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.active = None
        self.failure = None
        self.events = queue.Queue(maxsize=self.cfg.recording_event_capacity)
        self.shutdown = threading.Event()
        self.thread = None
        with self.db() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1):
                raise RuntimeError("Unsupported console recording schema")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, owner TEXT, kind TEXT, started_at TEXT,
                    ended_at TEXT, status TEXT, reason TEXT, dropped_events INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS samples (
                    session_id TEXT, ordinal INTEGER, metadata TEXT, jpeg BLOB,
                    size INTEGER, PRIMARY KEY(session_id, ordinal));
                PRAGMA user_version=1;
            """)
            db.execute(
                "UPDATE sessions SET status='interrupted', reason='host_restart', ended_at=? WHERE status='recording'",
                (utc_now(),),
            )

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=0.2)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def start_worker(self):
        self.thread = threading.Thread(
            target=self._run, name="console-recorder", daemon=True
        )
        self.thread.start()

    def offer(self, kind, value):
        """Called from control: no disk, no blocking lock, never wait for admission."""
        active = self.active
        if active is None or active["stop"]:
            return
        try:
            self.events.put_nowait(
                (active["id"], {"kind": kind, "at": utc_now(), **value})
            )
        except queue.Full:
            active["dropped"] += 1

    @staticmethod
    def owner(value):
        return hashlib.sha256(value.encode()).hexdigest()

    def _admit(self, db):
        if (
            db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            >= self.cfg.recording_max_sessions
        ):
            raise AssistantError(
                "RECORDING_CAPACITY",
                "Delete an old recording before capturing another.",
            )
        self._quota(db, 0)

    def _quota(self, db, size):
        used = db.execute("SELECT COALESCE(SUM(size),0) FROM samples").fetchone()[0]
        if used + size >= self.cfg.recording_max_bytes:
            raise AssistantError(
                "RECORDING_QUOTA", "Recording storage is full; delete an old recording."
            )

    def start(self, owner):
        with self.lock:
            if self.active:
                raise AssistantError("RECORDING_BUSY", "A recording is already active.")
            ident = str(uuid4())
            with self.db() as db:
                self._admit(db)
                db.execute(
                    "INSERT INTO sessions(id,owner,kind,started_at,status) VALUES (?,?,?,?,?)",
                    (ident, self.owner(owner), "session", utc_now(), "recording"),
                )
            self.failure = None
            self.active = {
                "id": ident,
                "owner": self.owner(owner),
                "start": time.monotonic(),
                "stop": None,
                "dropped": 0,
                "ordinal": 0,
                "previous_frame": None,
            }
            return {"id": ident}

    def stop(self, ident, owner):
        with self.lock:
            active = self.active
            if not active or active["id"] != ident:
                return self.detail(ident)
            if active["owner"] != self.owner(owner):
                raise AssistantError(
                    "RECORDING_OWNER",
                    "Only the recording owner may finish this recording.",
                )
            active["stop"] = "operator_finished"
            return {"id": ident, "status": "stopping"}

    def _sample(self, frame_id=None, fresh=False):
        # Snapshot immutable references under the runtime lock; disk I/O is outside it.
        with self.runtime.lock:
            frame, jpeg = self.runtime.frame(frame_id, require_fresh=fresh)
            status = self.runtime.status()
            status["control"].pop("challenge", None)
            status["control"]["command"].pop("description", None)
            metadata = {
                "schema_version": 1,
                "sampled_at": utc_now(),
                "frame_id": frame.frame_id,
                "captured_at": frame.captured_at,
                "provenance": frame.provenance,
                "source_age_at_sample_s": frame.age(),
                "freshness_verified": frame.freshness_verified,
                "mode": self.runtime.device.mode,
                "status": status,
            }
        return metadata, jpeg

    def _write(self, ident, ordinal, metadata, jpeg):
        encoded = json.dumps(metadata)
        size = len(encoded.encode()) + len(jpeg or b"")
        with self.db() as db:
            self._quota(db, size)
            db.execute(
                "INSERT INTO samples VALUES (?,?,?,?,?)",
                (ident, ordinal, encoded, jpeg, size),
            )

    def capture(self, frame_id, owner):
        metadata, jpeg = self._sample(frame_id, fresh=True)
        ident = str(uuid4())
        with self.lock, self.db() as db:
            self._admit(db)
            encoded = json.dumps(metadata)
            size = len(encoded.encode()) + len(jpeg)
            self._quota(db, size)
            db.execute(
                "INSERT INTO sessions(id,owner,kind,started_at,ended_at,status,reason) VALUES (?,?,?,?,?,?,?)",
                (
                    ident,
                    self.owner(owner),
                    "capture",
                    utc_now(),
                    utc_now(),
                    "completed",
                    "operator_capture",
                ),
            )
            db.execute(
                "INSERT INTO samples VALUES (?,?,?,?,?)",
                (ident, 0, encoded, jpeg, size),
            )
        return {
            "id": ident,
            "frame_id": frame_id,
            "captured_at": metadata["captured_at"],
        }

    def _drain(self, active):
        events = []
        for _ in range(self.cfg.recording_event_capacity):
            try:
                ident, event = self.events.get_nowait()
            except queue.Empty:
                break
            if ident == active["id"]:
                events.append(event)
        return events

    def _finish(self, active, status, reason):
        with self.db() as db:
            db.execute(
                "UPDATE sessions SET status=?,reason=?,ended_at=?,dropped_events=? WHERE id=?",
                (status, reason, utc_now(), active["dropped"], active["id"]),
            )
        with self.lock:
            if self.active is active:
                self.active = None

    def _tick(self, active):
        # Close admission before the final drain, including automatic limits.
        if time.monotonic() - active["start"] >= self.cfg.recording_max_seconds:
            active["stop"] = active["stop"] or "duration_limit"
        if active["ordinal"] + 1 >= self.cfg.recording_max_samples:
            active["stop"] = active["stop"] or "sample_limit"
        finish_requested = active["stop"]
        events = self._drain(active)
        try:
            metadata, jpeg = self._sample()
        except AssistantError as error:
            metadata, jpeg = {"sampled_at": utc_now(), "camera_error": error.code}, None
        metadata["accepted_events"] = events
        metadata["dropped_events"] = active["dropped"]
        if metadata.get("frame_id") == active["previous_frame"]:
            jpeg = None
        elif jpeg:
            active["previous_frame"] = metadata["frame_id"]
        metadata["has_image"] = jpeg is not None
        self._write(active["id"], active["ordinal"], metadata, jpeg)
        active["ordinal"] += 1
        if finish_requested:
            self._finish(active, "completed", finish_requested)

    def _run(self):
        while not self.shutdown.is_set():
            started = time.monotonic()
            active = self.active
            if active:
                try:
                    self._tick(active)
                except (OSError, sqlite3.Error, AssistantError) as error:
                    self.failure = str(error)
                    try:
                        self._finish(
                            active,
                            "failed",
                            getattr(error, "code", type(error).__name__),
                        )
                    except (OSError, sqlite3.Error):
                        with self.lock:
                            self.active = None
            self.shutdown.wait(
                max(0, self.cfg.recording_period_s - (time.monotonic() - started))
            )

    def overview(self):
        with self.db() as db:
            rows = [
                dict(r)
                for r in db.execute(
                    "SELECT id,kind,started_at,ended_at,status,reason,dropped_events FROM sessions ORDER BY started_at DESC LIMIT ?",
                    (self.cfg.recording_max_sessions,),
                )
            ]
            used = db.execute("SELECT COALESCE(SUM(size),0) FROM samples").fetchone()[0]
        return {
            "sessions": rows,
            "active_id": self.active["id"] if self.active else None,
            "error": self.failure,
            "used_bytes": used,
            "max_bytes": self.cfg.recording_max_bytes,
            "sample_period_s": self.cfg.recording_period_s,
            "max_seconds": self.cfg.recording_max_seconds,
        }

    def detail(self, ident):
        try:
            UUID(ident)
        except ValueError:
            raise AssistantError(
                "RECORDING_NOT_FOUND", "Recording does not exist."
            ) from None
        with self.db() as db:
            row = db.execute(
                "SELECT id,kind,started_at,ended_at,status,reason,dropped_events FROM sessions WHERE id=?",
                (ident,),
            ).fetchone()
            if not row:
                raise AssistantError("RECORDING_NOT_FOUND", "Recording does not exist.")
            samples = [
                {"ordinal": r["ordinal"], **json.loads(r["metadata"])}
                for r in db.execute(
                    "SELECT ordinal,metadata FROM samples WHERE session_id=? ORDER BY ordinal LIMIT ?",
                    (ident, self.cfg.recording_max_samples),
                )
            ]
        return {
            **dict(row),
            "schema_version": 1,
            "method": "Sampled host frames and bounded accepted-command events; not continuous video or measured motion",
            "samples": samples,
        }

    def image(self, ident, ordinal):
        with self.db() as db:
            row = db.execute(
                "SELECT jpeg FROM samples WHERE session_id=? AND ordinal<=? AND jpeg IS NOT NULL ORDER BY ordinal DESC LIMIT 1",
                (ident, ordinal),
            ).fetchone()
        if not row:
            raise AssistantError(
                "RECORDING_IMAGE_NOT_FOUND", "No recorded image for this sample."
            )
        return row[0]

    def delete(self, ident):
        with self.lock:
            if self.active and self.active["id"] == ident:
                raise AssistantError(
                    "RECORDING_BUSY", "Finish the active recording first."
                )
            with self.db() as db:
                db.execute("DELETE FROM samples WHERE session_id=?", (ident,))
                db.execute("DELETE FROM sessions WHERE id=?", (ident,))

    def close(self):
        if self.active:
            self.active["stop"] = "host_shutdown"
            # Let the normal writer finalize; no disk write on the control thread.
            deadline = time.monotonic() + 2
            while self.active and time.monotonic() < deadline:
                time.sleep(0.02)
        self.shutdown.set()
        if self.thread:
            self.thread.join(timeout=1)
