"""Durable target selection and tracking session lifecycle.

No model is imported here. Custom lifecycle/empty-mask rules are operational
heuristics; they do not establish target presence or physical identity.
"""

import json
import logging
import sqlite3
import time
from traceback import extract_tb
from uuid import uuid4

from teach_and_find.camera import camera_identity
from teach_and_find.config import Settings
from teach_and_find.tracking.evidence import frame_record
from teach_and_find.tracking.frames import FrameInbox
from teach_and_find.tracking.schedule import TrackingFrameGap
from teach_and_find.tracking.profile import profile_record, validate_profile
from teach_and_find.storage import AssistantError, EvidenceStore, owner_key

ACTIVE = ("selecting", "preview_pending", "preview_ready", "start_pending", "running")
logger = logging.getLogger(__name__)


def record_tracking_fault(settings, target, error, *, default_code):
    """Close the affected generation after releasing its live I/O connection."""
    details = {"type": type(error).__name__, "message": str(error)[:1000]}
    code = getattr(error, "code", default_code)
    if isinstance(error, sqlite3.OperationalError):
        sqlite_code = (getattr(error, "sqlite_errorcode", 0) or 0) & 0xFF
        if sqlite_code in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED}:
            code = "TRACKING_STORAGE_BUSY"
            details["sqlite_error"] = error.sqlite_errorname
            details["origin"] = default_code
            site = extract_tb(error.__traceback__, limit=-1)
            if site:
                details["operation"] = site[-1].name
            logger.warning("Tracking SQLite contention: %s", details)
    if target is None:
        if code != "TRACKING_STORAGE_BUSY":
            raise error
        return
    if isinstance(error, TrackingFrameGap):
        details["frame_gap"] = error.measurement
    sid, generation = target
    with EvidenceStore(settings.assistant.data_dir) as store:
        TrackingService(store, settings, limit_live_storage_wait=False).finish(
            sid, "failed", code, details, expected_generation=generation
        )


class TrackingService:
    def __init__(
        self, store: EvidenceStore, settings: Settings, worker_ownership=None,
        *, limit_live_storage_wait=True,
    ):
        self.store, self.settings = store, settings
        self.cfg = settings.tracking
        self.worker_ownership = worker_ownership
        if limit_live_storage_wait:
            self.store.db.execute("PRAGMA busy_timeout=100")

    def worker(self):
        row = self.store.db.execute(
            "SELECT * FROM tracking_worker WHERE id=1"
        ).fetchone()
        if not row:
            return None
        result = dict(row)
        result["alive"] = (
            time.time() - row["seen_at"] <= self.cfg.worker_stale_s
            and row["status"] == "ready"
        )
        if self.worker_ownership is not None:
            ownership = self.worker_ownership
            matches_pid = (row["pid"] == ownership["pid"]
                           and row["seen_at"] >= (ownership.get("started_at") or 0))
            matches_profile = matches_pid and ownership["profile"] == profile_record(self.cfg)
            result["alive"] = result["alive"] and matches_profile and not ownership.get("stopping")
            if matches_pid and not matches_profile:
                result["startup_failure"] = {"code": "TRACKING_WORKER_PROFILE_MISMATCH",
                                             "message": "Scout and the host worker tracking profiles differ."}
                return result
            if not matches_pid:
                last_exit = ownership.get("last_exit")
                if not (last_exit and row["status"] == "failed" and row["pid"] == last_exit["pid"]
                        and row["seen_at"] >= last_exit["started_at"]):
                    return None
        if result["status"] == "failed":
            diagnostic = json.loads(result["error_json"] or "{}")
            if isinstance(diagnostic, dict) and isinstance(diagnostic.get("message"), str):
                result["startup_failure"] = {
                    "code": diagnostic.get("code", "TRACKING_WORKER_START_FAILED"),
                    "message": diagnostic["message"],
                }
        return result

    def require_ready(self):
        validate_profile(self.cfg)
        if not self.cfg.enabled:
            raise AssistantError(
                "TRACKING_DISABLED", "Tracking is disabled; no substitute."
            )
        if not (self.worker() or {}).get("alive"):
            raise AssistantError(
                "TRACKING_WORKER_UNAVAILABLE",
                "The required tracking worker is not ready.",
            )

    def row(self, sid, mode, owner=None):
        row = self.store.db.execute(
            "SELECT * FROM tracking_sessions WHERE id=? AND mode=?", (sid, mode)
        ).fetchone()
        if not row:
            raise AssistantError(
                "TRACKING_SESSION_NOT_FOUND", "No tracking session in this input mode."
            )
        if owner is not None and row["owner"] != owner_key(owner):
            raise AssistantError(
                "TRACKING_OWNERSHIP", "This device does not own the tracking session."
            )
        return row

    def event(self, row, kind, record):
        self.store.db.execute(
            "INSERT INTO tracking_events(session_id,generation,at,kind,record_json) VALUES(?,?,?,?,?)",
            (row["id"], row["generation"], time.time(), kind, json.dumps(record)),
        )

    def finish(self, sid, status, code=None, error=None, *, expected_generation=None):
        with self.store.db:
            row = self.store.db.execute(
                "SELECT * FROM tracking_sessions WHERE id=?", (sid,)
            ).fetchone()
            if row and row["status"] in ACTIVE and (
                expected_generation is None or row["generation"] == expected_generation
            ):
                changed = self.store.db.execute(
                    "UPDATE tracking_sessions SET status=?,generation=generation+1,error_code=?,error_json=? WHERE id=? AND generation=? AND status IN (?,?,?,?,?)",
                    (
                        status,
                        code,
                        json.dumps(error) if error else None,
                        sid,
                        row["generation"],
                        *ACTIVE,
                    ),
                ).rowcount
                if changed:
                    FrameInbox(self.store, self.cfg).close(sid)
                    self.event(row, status, {"code": code, "error": error})

    def pin(self, frame, mode, owner, key):
        self.require_ready()
        existing = self.store.db.execute(
            "SELECT * FROM tracking_sessions WHERE owner=? AND mode=? AND request_key=?",
            (owner_key(owner), mode, key),
        ).fetchone()
        if existing:
            if json.loads(existing["anchor_json"])["frame_id"] != frame.frame_id:
                raise AssistantError(
                    "IDEMPOTENCY_CONFLICT",
                    "Request key belongs to a different displayed frame.",
                )
            return self.get(existing["id"], mode)
        if frame.age() > self.settings.mobile.max_frame_age_s:
            raise AssistantError("STALE_FRAME", "Select a fresh displayed frame.")
        now = time.time()
        sid = str(uuid4())
        anchor = frame_record(self.store, frame)
        anchor_size = len(self.store.image_bytes(anchor["image_sha"]))
        if anchor_size > self.cfg.evidence_limit_bytes:
            raise AssistantError(
                "TRACKING_STORAGE_LIMIT", "Anchor exceeds the session evidence budget."
            )
        with self.store.db:
            self.store.db.execute("BEGIN IMMEDIATE")
            active = self.store.db.execute(
                "SELECT id FROM tracking_sessions WHERE status IN (?,?,?,?,?)", ACTIVE
            ).fetchone()
            if active:
                raise AssistantError(
                    "TRACKING_CAPACITY", "Stop the current target session first."
                )
            self.store.db.execute(
                "INSERT INTO tracking_sessions(id,owner,mode,request_key,generation,revision,status,created_at,expires_at,lease_until,anchor_json,profile_json) VALUES(?,?,?,?,1,0,?,?,?,?,?,?)",
                (
                    sid,
                    owner_key(owner),
                    mode,
                    key,
                    "selecting",
                    now,
                    now + self.cfg.anchor_lifetime_s,
                    now + self.cfg.owner_lease_s,
                    json.dumps(anchor),
                    json.dumps(profile_record(self.cfg)),
                ),
            )
            self.store.db.execute(
                "INSERT INTO tracking_frames VALUES(?,?,?,?)",
                (sid, 0, frame.frame_id, json.dumps(anchor)),
            )
            FrameInbox(self.store, self.cfg).create(sid)
            row = self.row(sid, mode)
            self.store.db.execute(
                "UPDATE tracking_sessions SET evidence_bytes=? WHERE id=?",
                (anchor_size, sid),
            )
            self.event(row, "anchor_pinned", {"image_sha": anchor["image_sha"]})
        return self.get(sid, mode)

    def prompt(self, sid, mode, owner, expected_revision, points, labels, box):
        self.require_ready()
        row = self.row(sid, mode, owner)
        if (
            row["status"] not in ("selecting", "preview_ready")
            or row["revision"] != expected_revision
        ):
            raise AssistantError(
                "TRACKING_REVISION_CONFLICT",
                "Selection revision changed; refresh before prompting.",
            )
        if time.time() > row["expires_at"]:
            self.finish(sid, "failed", "ANCHOR_EXPIRED")
            raise AssistantError(
                "ANCHOR_EXPIRED", "Selection expired. Choose a new current frame."
            )
        anchor = json.loads(row["anchor_json"])
        w, h = anchor["width"], anchor["height"]
        if (
            not points
            and box is None
            or len(points) != len(labels)
            or any(v not in (0, 1) for v in labels)
        ):
            raise AssistantError(
                "PROMPT_INVALID", "Supply foreground/background points or a box."
            )
        if any(not 0 <= x < w or not 0 <= y < h for x, y in points):
            raise AssistantError(
                "PROMPT_INVALID", "Prompt points must be inside the source image."
            )
        if box is not None and not (
            0 <= box[0] < box[2] <= w and 0 <= box[1] < box[3] <= h
        ):
            raise AssistantError(
                "PROMPT_INVALID", "Box must have positive area inside the source image."
            )
        prompt = {
            "points": points,
            "labels": labels,
            "box": box,
            "source": "operator_prompt_not_inferred_identity",
        }
        with self.store.db:
            count = self.store.db.execute(
                "UPDATE tracking_sessions SET prompt_json=?,status='preview_pending',revision=revision+1,preview_json=NULL WHERE id=? AND revision=? AND status IN ('selecting','preview_ready')",
                (json.dumps(prompt), sid, expected_revision),
            ).rowcount
            if count != 1:
                raise AssistantError(
                    "TRACKING_REVISION_CONFLICT", "Selection revision changed."
                )
            self.event(row, "prompt_submitted", prompt)
        return self.get(sid, mode)

    def start(self, sid, mode, owner, revision, candidate, *, current_provenance):
        self.require_ready()
        row = self.row(sid, mode, owner)
        if row["status"] != "preview_ready" or row["revision"] != revision:
            raise AssistantError(
                "TRACKING_REVISION_CONFLICT",
                "Approve an actual current model preview first.",
            )
        if time.time() > row["expires_at"]:
            self.finish(sid, "failed", "ANCHOR_EXPIRED")
            raise AssistantError(
                "ANCHOR_EXPIRED", "Preview expired; select a current frame."
            )
        if camera_identity(current_provenance) != camera_identity(
            json.loads(row["anchor_json"])["provenance"]
        ):
            self.finish(sid, "failed", "CAMERA_SESSION_CHANGED")
            raise AssistantError(
                "CAMERA_SESSION_CHANGED",
                "The camera source restarted. Select a new target.",
            )
        preview = json.loads(row["preview_json"])
        if not 0 <= candidate < len(preview["candidates"]):
            raise AssistantError(
                "PROMPT_INVALID", "Choose an actual returned model mask."
            )
        preview["selected"] = candidate
        with self.store.db:
            changed = self.store.db.execute(
                "UPDATE tracking_sessions SET status='start_pending',preview_json=?,started_at=?,expires_at=? WHERE id=? AND revision=? AND status='preview_ready'",
                (
                    json.dumps(preview),
                    time.time(),
                    time.time() + self.cfg.session_lifetime_s,
                    sid,
                    revision,
                ),
            ).rowcount
            if changed != 1:
                raise AssistantError(
                    "TRACKING_REVISION_CONFLICT", "Preview changed before start."
                )
            self.event(
                row,
                "target_approved",
                {
                    "candidate": candidate,
                    "source": "operator_selected_extent_not_identity",
                },
            )
        return self.get(sid, mode)

    def stop(self, sid, mode, owner):
        self.row(sid, mode, owner)
        self.finish(sid, "stopped", "OPERATOR_STOP")
        return self.get(sid, mode)

    def poll_session(self, sid, mode, session, after=-1, *, renew_lease=True):
        row = self.row(sid, mode)
        if self.worker_ownership is not None and row["status"] in ACTIVE and not self.check_worker(row):
            return self.get(sid, mode, after)
        now = time.time()
        renewal_period = min(self.cfg.heartbeat_s, self.cfg.owner_lease_s / 2)
        renew_before = now + self.cfg.owner_lease_s - renewal_period
        if (renew_lease and row["owner"] == owner_key(session) and row["status"] in ACTIVE
                and now < row["lease_until"] <= renew_before):
            with self.store.db:
                self.store.db.execute("BEGIN IMMEDIATE")
                # An existing writer can delay a due renewal past expiry.
                now = time.time()
                renew_before = now + self.cfg.owner_lease_s - renewal_period
                self.store.db.execute(
                    "UPDATE tracking_sessions SET lease_until=? "
                    "WHERE id=? AND generation=? AND lease_until>? AND lease_until<=?",
                    (now + self.cfg.owner_lease_s, sid, row["generation"], now, renew_before),
                )
        return self.get(sid, mode, after)

    def check_worker(self, row):
        if (self.worker() or {}).get("alive"):
            return True
        if self.worker_ownership and self.worker_ownership.get("stopping"):
            self.finish(row["id"], "interrupted", "TRACKING_WORKER_STOPPED")
        else:
            self.finish(row["id"], "failed", "TRACKING_WORKER_UNAVAILABLE")
        return False

    def get(self, sid, mode, after=-1):
        row = self.row(sid, mode)
        profile = json.loads(row["profile_json"])
        failure = (json.loads(row["error_json"]) or {}) if row["error_json"] else {}
        records = [
            json.loads(r[0])
            for r in self.store.db.execute(
                "SELECT record_json FROM tracking_observations WHERE session_id=? AND sequence>? ORDER BY sequence LIMIT 120",
                (sid, after),
            )
        ]
        latest = self.store.db.execute(
            "SELECT record_json FROM tracking_observations WHERE session_id=? ORDER BY sequence DESC LIMIT 1",
            (sid,),
        ).fetchone()
        latest = json.loads(latest[0]) if latest else None
        if latest:
            latest["display_age_s"] = time.time() - latest["capture_unix_ms"] / 1000
            latest["stale"] = (
                latest["display_age_s"] > profile["max_result_age_s"]
                or row["status"] != "running"
                or latest.get("observation_state") == "initialization_only"
            )
        return {
            k: row[k]
            for k in (
                "id",
                "mode",
                "generation",
                "revision",
                "status",
                "created_at",
                "expires_at",
                "started_at",
                "error_code",
                "dropped_frames",
                "evidence_bytes",
            )
        } | {
            "anchor": json.loads(row["anchor_json"]),
            "frame_gap": failure.get("frame_gap"),
            "result_age": failure.get("result_age"),
            "profile_version": profile.get("profile_version"),
            "temporal_contract": {
                "experimental": profile.get("profile_version") == 3,
                "initial_gap_s": profile.get("experimental_initial_gap_s"),
                "steady_gap_s": profile["max_frame_gap_s"],
                "max_result_age_s": profile["max_result_age_s"],
                "quality_qualified": False,
            },
            "preview": json.loads(row["preview_json"]) if row["preview_json"] else None,
            "latest": latest,
            "stream": FrameInbox(self.store, self.cfg).snapshot(sid),
            "observations": records,
            "server_unix_ms": time.time() * 1000,
            "method": "original_sam21_tiny_cutie_base_megamodel_identity_unverified",
            "health_method": "custom_empty_mask_and_time_gap_rules_not_a_learned_absence_model",
        }

    def overview(self, mode):
        rows = self.store.db.execute(
            "SELECT id FROM tracking_sessions WHERE mode=? ORDER BY created_at DESC LIMIT 5",
            (mode,),
        ).fetchall()
        return {
            "enabled": self.cfg.enabled,
            "worker": self.worker(),
            "device": self.cfg.device,
            "offer_hz": self.cfg.offer_hz,
            "admission_schedule": self.cfg.admission_schedule,
            "profile_version": self.cfg.profile_version,
            "sessions": [self.get(r[0], mode, 10**18) for r in rows],
        }
