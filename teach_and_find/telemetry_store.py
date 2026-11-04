"""Durable bounded telemetry history. No motion or model dependencies."""

from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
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
    def __init__(self, directory, cfg):
        self.cfg = cfg
        self.path = Path(directory) / "telemetry.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(f"PRAGMA max_page_count={cfg.database_max_bytes // 4096}")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > len(MIGRATIONS):
                raise AssistantError("TELEMETRY_SCHEMA", "Telemetry database needs a newer app.")
            for index in range(version, len(MIGRATIONS)):
                for statement in MIGRATIONS[index]:
                    db.execute(statement)
                db.execute(f"PRAGMA user_version={index + 1}")

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=0.1)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute(f"PRAGMA max_page_count={self.cfg.database_max_bytes // 4096}")
        db.execute("PRAGMA journal_size_limit=1048576")
        try:
            with db:
                yield db
        finally:
            db.close()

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

    def finish(self, ident, status, reason, dropped):
        with self.db() as db:
            db.execute("UPDATE sessions SET ended_ns=?,status=?,reason=?,dropped=? WHERE id=?",
                       (time.time_ns(), status, reason, dropped, ident))

    def sessions(self, summary=False):
        with self.db() as db:
            rows = [dict(row) for row in db.execute(
                "SELECT * FROM sessions ORDER BY started_ns DESC LIMIT ?", (self.cfg.max_sessions,))]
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
        return rows

    def detail(self, ident):
        with self.db() as db:
            row = db.execute("SELECT * FROM sessions WHERE id=?", (ident,)).fetchone()
            if not row:
                raise AssistantError("TELEMETRY_NOT_FOUND", "Telemetry session does not exist.")
            return dict(row) | {"manifest": json.loads(row["manifest"])}

    def page(self, ident, after=-1, limit=500, start_ns=0, end_ns=0, kind=None):
        self.detail(ident)
        if not 1 <= limit <= 1000 or after < -1 or start_ns < 0 or end_ns < 0:
            raise AssistantError("TELEMETRY_RANGE", "Invalid bounded telemetry query.")
        if start_ns and end_ns and (end_ns < start_ns or end_ns - start_ns > 3600 * 10**9):
            raise AssistantError("TELEMETRY_RANGE", "Choose an ordered range of at most one hour.")
        with self.db() as db:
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
                raise AssistantError("TELEMETRY_IMAGE_NOT_RECORDED", "Original frame not recorded.")
            return bytes(row[0])

    def tail(self, ident, after=-1, limit=1000):
        """Disposable live delivery jumps to the latest bounded page, never catches up."""
        with self.db() as db:
            maximum = db.execute("SELECT COALESCE(MAX(ordinal),-1) FROM records WHERE session_id=?", (ident,)).fetchone()[0]
        effective = max(after, maximum-limit)
        return {**self.page(ident, effective, limit), "skipped_in_live_view": max(0, effective-after)}

    def delete(self, ident):
        row = self.detail(ident)
        if row["status"] == "recording":
            raise AssistantError("TELEMETRY_ACTIVE", "The active host session cannot be deleted.")
        with self.db() as db:
            db.execute("DELETE FROM sessions WHERE id=?", (ident,))
