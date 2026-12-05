"""Durable bounded telemetry history. No motion or model dependencies."""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import threading
import time
from uuid import uuid4

from teach_and_find.errors import AssistantError


MIGRATIONS = ((
    """CREATE TABLE sessions(id TEXT PRIMARY KEY, started_ns INTEGER NOT NULL,
    ended_ns INTEGER, status TEXT NOT NULL, origin TEXT NOT NULL, manifest TEXT NOT NULL,
    dropped INTEGER NOT NULL DEFAULT 0, reason TEXT, bytes INTEGER NOT NULL DEFAULT 0)""",
    """CREATE TABLE records(session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    ordinal INTEGER NOT NULL, received_ns INTEGER NOT NULL, kind TEXT NOT NULL,
    payload TEXT NOT NULL, frame_id TEXT, PRIMARY KEY(session_id,ordinal))""",
    "CREATE INDEX record_time ON records(session_id,received_ns,ordinal)",
    """CREATE TABLE frames(session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    frame_id TEXT NOT NULL, sha256 TEXT NOT NULL, jpeg BLOB NOT NULL,
    PRIMARY KEY(session_id,frame_id))""",
),)


def encode(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False)


class TelemetryStore:
    def __init__(self, directory, cfg, *, read_only=False):
        self.cfg = cfg
        self.path = Path(directory) / "telemetry.sqlite3"
        self.read_only = read_only
        self.lock = threading.RLock()
        self.retained_path = self.path.parent / "telemetry-retained" / self.path.name
        if not read_only:
            self._initialize()

    def _initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as db:
            db.execute("PRAGMA journal_mode=WAL")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > len(MIGRATIONS):
                raise AssistantError("TELEMETRY_SCHEMA", "Telemetry database needs a newer app.")
            for index in range(version, len(MIGRATIONS)):
                for statement in MIGRATIONS[index]:
                    db.execute(statement)
                db.execute(f"PRAGMA user_version={index + 1}")

    @contextmanager
    def db(self):
        with self.lock:
            path = self.path.as_uri() + "?mode=ro" if self.read_only else self.path
            db = sqlite3.connect(path, timeout=0.1, uri=self.read_only)
            try:
                db.row_factory = sqlite3.Row
                if not self.read_only:
                    db.execute("PRAGMA foreign_keys=ON")
                    db.execute(f"PRAGMA max_page_count={self.cfg.database_max_bytes // 4096}")
                    db.execute("PRAGMA journal_size_limit=1048576")
                with db:
                    yield db
            finally:
                db.close()

    def _retained(self):
        if not self.read_only and self.retained_path.is_file():
            return TelemetryStore(self.retained_path.parent.resolve(), self.cfg, read_only=True)
        return None

    def retain_archive(self):
        """Move a closed archive out of the active slot exactly once."""
        with self.lock:
            if self.retained_path.exists():
                raise AssistantError("TELEMETRY_RETAINED_SLOT_FULL", "The retained archive slot is already in use.")
            with self.db() as db:
                if db.execute("SELECT 1 FROM sessions WHERE status IN ('recording','importing') LIMIT 1").fetchone():
                    raise AssistantError("TELEMETRY_ARCHIVE_BUSY", "Wait for recording or import to finish.")
                if db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
                    raise AssistantError("TELEMETRY_ARCHIVE_BUSY", "Telemetry archive is busy. Try again.")
                if db.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
                    raise AssistantError("TELEMETRY_ARCHIVE_BUSY", "Could not close the active archive journal.")
            self.retained_path.parent.mkdir(mode=0o700, exist_ok=True)
            os.rename(self.path, self.retained_path)
            self._initialize()

    def require_archive_space(self):
        with self.db() as db:
            count, used = db.execute("SELECT COUNT(*), COALESCE(SUM(bytes),0) FROM sessions").fetchone()
        if count >= self.cfg.max_sessions:
            raise AssistantError("TELEMETRY_SESSION_QUOTA", "Telemetry session limit reached.")
        reserve = min(self.cfg.max_bytes // 8, self.cfg.max_image_bytes + self.cfg.max_item_bytes + 1024)
        if used + reserve > self.cfg.max_bytes:
            raise AssistantError("TELEMETRY_STORAGE_QUOTA", "Telemetry storage is full; recording cannot start.")

    def recover(self):
        with self.db() as db:
            db.execute("UPDATE sessions SET status='interrupted',reason='host_restart',ended_ns=? WHERE status='recording'", (time.time_ns(),))

    def create(self, manifest, origin="host", status="recording", ident=None):
        ident = ident or str(uuid4())
        encoded = encode(manifest)
        if len(encoded.encode()) > self.cfg.max_item_bytes:
            raise AssistantError("TELEMETRY_MANIFEST_LIMIT", "Source manifest exceeds its bounded size.")
        with self.db() as db:
            if db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] >= self.cfg.max_sessions:
                raise AssistantError("TELEMETRY_SESSION_QUOTA", "Delete an inactive telemetry session before recording another.")
            size = len(encoded.encode()) + 256
            used = db.execute("SELECT COALESCE(SUM(bytes),0) FROM sessions").fetchone()[0]
            if used + size > self.cfg.max_bytes:
                raise AssistantError("TELEMETRY_STORAGE_QUOTA", "Telemetry storage is full.")
            db.execute("INSERT INTO sessions(id,started_ns,status,origin,manifest,bytes) VALUES(?,?,?,?,?,?)",
                       (ident, time.time_ns(), status, origin, encoded, size))
        return ident

    def append(self, ident, items, dropped=0):
        with self.db() as db:
            row = db.execute("SELECT COALESCE(MAX(ordinal),-1)+1 FROM records WHERE session_id=?", (ident,)).fetchone()
            ordinal = row[0]
            size = 0
            for item in items:
                payload = encode(item["payload"])
                if len(payload.encode()) > self.cfg.max_item_bytes:
                    raise AssistantError("TELEMETRY_ITEM_LIMIT", "Telemetry record exceeds its size bound.")
                frame_id = item.get("frame_id")
                jpeg = item.get("jpeg")
                if jpeg:
                    if len(jpeg) > self.cfg.max_image_bytes:
                        raise AssistantError("TELEMETRY_IMAGE_LIMIT", "Telemetry image exceeds its size bound.")
                    inserted = db.execute("INSERT OR IGNORE INTO frames VALUES(?,?,?,?)",
                        (ident, frame_id, hashlib.sha256(jpeg).hexdigest(), jpeg)).rowcount
                    if inserted:
                        size += len(jpeg)
                db.execute("INSERT INTO records VALUES(?,?,?,?,?,?)", (
                    ident, ordinal, item["received_ns"], item["kind"], payload, frame_id))
                size += len(payload.encode()) + 256
                ordinal += 1
            used = db.execute("SELECT COALESCE(SUM(bytes),0) FROM sessions").fetchone()[0]
            if used + size > self.cfg.max_bytes:
                raise AssistantError("TELEMETRY_STORAGE_QUOTA", "Telemetry storage is full; recording is incomplete.")
            db.execute("UPDATE sessions SET bytes=bytes+?,dropped=? WHERE id=?", (size, dropped, ident))

    def finish(self, ident, status, reason, dropped, *, ended_ns=None):
        ended = time.time_ns() if ended_ns is None else ended_ns
        with self.db() as db:
            db.execute("UPDATE sessions SET ended_ns=?,status=?,reason=?,dropped=? WHERE id=?",
                       (ended, status, reason, dropped, ident))

    def sessions(self, summary=False):
        with self.db() as db:
            rows = [dict(row) for row in db.execute(
                "SELECT * FROM sessions ORDER BY started_ns DESC LIMIT ?", (self.cfg.max_sessions,))]
            retained = self._retained()
        for row in rows:
            manifest = json.loads(row["manifest"])
            if summary:
                original = manifest.get("original", {}).get("session", {})
                manifest = {key: manifest[key] for key in (
                    "schema_version", "mode", "method", "clock", "period_s", "resource_period_s",
                    "mcap_version", "psutil_version") if key in manifest}
                manifest["original_session_started_ns"] = original.get("started_ns")
                manifest["summary_only"] = True
            row["manifest"] = manifest
            if self.read_only:
                row["retained"] = True
        if retained:
            rows.extend(retained.sessions(summary))
        return rows

    def detail(self, ident):
        with self.db() as db:
            row = db.execute("SELECT * FROM sessions WHERE id=?", (ident,)).fetchone()
            if not row:
                if retained := self._retained():
                    return retained.detail(ident)
                raise AssistantError("TELEMETRY_NOT_FOUND", "Telemetry session does not exist.")
            return dict(row) | {"manifest": json.loads(row["manifest"]), "retained": self.read_only}

    def page(self, ident, after=-1, limit=500, start_ns=0, end_ns=0, kind=None):
        if not 1 <= limit <= 1000 or after < -1 or start_ns < 0 or end_ns < 0:
            raise AssistantError("TELEMETRY_RANGE", "Invalid bounded telemetry query.")
        if start_ns and end_ns and (end_ns < start_ns or end_ns - start_ns > 3600 * 10**9):
            raise AssistantError("TELEMETRY_RANGE", "Choose an ordered range of at most one hour.")
        with self.db() as db:
            if self.detail(ident)["retained"] and not self.read_only:
                return self._retained().page(ident, after, limit, start_ns, end_ns, kind)
            rows = db.execute("""SELECT r.*,f.sha256 FROM records r LEFT JOIN frames f
                ON r.session_id=f.session_id AND r.frame_id=f.frame_id
                WHERE r.session_id=? AND r.ordinal>? AND r.received_ns>=?
                AND (?=0 OR r.received_ns<=?) AND (? IS NULL OR r.kind=?)
                ORDER BY r.ordinal LIMIT ?""", (ident, after, start_ns, end_ns, end_ns, kind, kind, limit + 1))
            result, size, more = [], 0, False
            for row in rows:
                value = dict(row)
                value["payload"] = json.loads(value["payload"])
                row_size = len(encode(value).encode())
                if len(result) >= limit or size + row_size > 2 * 1024 * 1024 - 1024:
                    more = True
                    break
                size += row_size
                result.append(value)
        return {"records": result, "has_more": more, "next_after": result[-1]["ordinal"] if result else after,
                "sampling": "raw ordinal page; no averaging; host receipt time axis"}

    def image(self, ident, frame_id):
        with self.db() as db:
            row = db.execute("SELECT jpeg FROM frames WHERE session_id=? AND frame_id=?", (ident, frame_id)).fetchone()
            if not row:
                if retained := self._retained():
                    return retained.image(ident, frame_id)
                raise AssistantError("TELEMETRY_IMAGE_NOT_RECORDED", "Original frame not recorded.")
            return bytes(row[0])

    def tail(self, ident, after=-1, limit=1000):
        """Disposable live delivery jumps to the latest bounded page, never catches up."""
        with self.db() as db:
            if self.detail(ident)["retained"] and not self.read_only:
                return self._retained().tail(ident, after, limit)
            maximum = db.execute("SELECT COALESCE(MAX(ordinal),-1) FROM records WHERE session_id=?", (ident,)).fetchone()[0]
        effective = max(after, maximum-limit)
        return {**self.page(ident, effective, limit), "skipped_in_live_view": max(0, effective-after)}

    def delete(self, ident):
        with self.db() as db:
            row = self.detail(ident)
            if row["retained"]:
                raise AssistantError("TELEMETRY_RETAINED", "The retained archive is read-only.")
            if row["status"] == "recording":
                raise AssistantError("TELEMETRY_ACTIVE", "The active host session cannot be deleted.")
            db.execute("DELETE FROM sessions WHERE id=?", (ident,))
