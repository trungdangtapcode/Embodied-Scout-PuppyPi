"""SQLite frame inbox adapter; separate bootstrap history and live pending slot."""

import json
import time

from teach_and_find.camera import source_clock_tokens
from teach_and_find.storage import AssistantError
from teach_and_find.tracking.schedule import select_frame, select_handoff
from teach_and_find.tracking.profile import POLICIES


class FrameInbox:
    def __init__(self, store, cfg):
        self.store, self.db, self.cfg = store, store.db, cfg

    @staticmethod
    def source_fingerprint(record):
        # Receipt-derived capture estimates can jitter when polling the same
        # immutable source. Preserve pixels and original source clock tokens.
        return json.dumps(
            {
                "image_sha": record.get("image_sha"),
                **source_clock_tokens(record.get("provenance", {})),
            },
            sort_keys=True,
        )

    def create(self, sid):
        anchor = json.loads(
            self.db.execute(
                "SELECT anchor_json FROM tracking_sessions WHERE id=?", (sid,)
            ).fetchone()[0]
        )
        self.db.execute(
            "INSERT INTO tracking_streams(session_id,phase,last_source_frame_id,last_source_fingerprint) VALUES(?,?,?,?)",
            (
                sid,
                "seed" if self.cfg.profile_version == 3 else "bootstrap",
                anchor["frame_id"],
                self.source_fingerprint(anchor),
            ),
        )

    def phase(self, sid):
        row = self.db.execute(
            "SELECT phase FROM tracking_streams WHERE session_id=?", (sid,)
        ).fetchone()
        return row[0] if row is not None else None

    def snapshot(self, sid):
        row = self.db.execute(
            "SELECT * FROM tracking_streams WHERE session_id=?", (sid,)
        ).fetchone()
        if not row:
            return None  # Historical v1 sessions retain their actual method.
        result = dict(row)
        result["pending"] = (
            0
            if row["phase"] == "closed"
            else self.db.execute(
                "SELECT COUNT(*) FROM tracking_frames WHERE session_id=? AND sequence>?",
                (sid, row["claimed_sequence"]),
            ).fetchone()[0]
        )
        profile = json.loads(
            self.db.execute(
                "SELECT profile_json FROM tracking_sessions WHERE id=?", (sid,)
            ).fetchone()[0]
        )
        result["policy"] = POLICIES.get(profile.get("profile_version"), "unsupported")
        result["pending_capacity"] = (
            1
            if profile.get("profile_version") == 3 or row["phase"] == "live"
            else profile.get("frame_limit")
        )
        return result

    def publish(self, sid, generation, record, size, producer_replacements):
        """Publish only to the same active generation; one live pending row."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute(
                "SELECT s.status,s.generation,s.evidence_bytes,s.profile_json,q.* FROM tracking_sessions s JOIN tracking_streams q ON q.session_id=s.id WHERE s.id=?",
                (sid,),
            ).fetchone()
            if not row or row["generation"] != generation or row["phase"] == "closed":
                return False
            fingerprint = self.source_fingerprint(record)
            if row["last_source_frame_id"] == record["frame_id"]:
                if row["last_source_fingerprint"] != fingerprint:
                    raise AssistantError(
                        "TRACKING_FRAME_ID_COLLISION",
                        "One source frame ID has conflicting pixels or source clock metadata.",
                    )
                self.db.execute(
                    "UPDATE tracking_streams SET duplicate_source_frames=duplicate_source_frames+1,producer_replacements=producer_replacements+? WHERE session_id=?",
                    (producer_replacements, sid),
                )
                self.db.execute(
                    "UPDATE tracking_sessions SET dropped_frames=dropped_frames+? WHERE id=?",
                    (producer_replacements, sid),
                )
                return False
            previous = (
                json.loads(row["last_source_fingerprint"])
                if row["last_source_fingerprint"]
                else {}
            )
            old_sequence = previous.get("source_sequence")
            new_sequence = record.get("provenance", {}).get("sequence")
            if (
                type(old_sequence) is int
                and type(new_sequence) is int
                and new_sequence <= old_sequence
            ):
                raise AssistantError(
                    "TRACKING_SOURCE_ORDER",
                    "A distinct source frame did not advance the camera sequence; pending evidence is unchanged.",
                )
            if row["evidence_bytes"] + size > self.cfg.evidence_limit_bytes:
                raise AssistantError(
                    "TRACKING_STORAGE_LIMIT",
                    "Source evidence exceeds session byte budget.",
                )
            replaced = 0
            version = json.loads(row["profile_json"])["profile_version"]
            if row["phase"] == "live" or version == 3:
                replaced = self.db.execute(
                    "DELETE FROM tracking_frames WHERE session_id=? AND sequence>0",
                    (sid,),
                ).rowcount
            sequence = row["next_sequence"]
            admitted = {**record, "inbox_admitted_unix_ms": time.time() * 1000}
            self.db.execute(
                "INSERT INTO tracking_frames VALUES(?,?,?,?)",
                (sid, sequence, record["frame_id"], json.dumps(admitted)),
            )
            self.db.execute(
                "UPDATE tracking_streams SET next_sequence=next_sequence+1,offered_frames=offered_frames+1,producer_replacements=producer_replacements+?,pending_replacements=pending_replacements+?,peak_live_pending=MAX(peak_live_pending,?),last_source_frame_id=?,last_source_fingerprint=? WHERE session_id=?",
                (
                    producer_replacements,
                    replaced,
                    int(row["phase"] == "live"),
                    record["frame_id"],
                    fingerprint,
                    sid,
                ),
            )
            self.db.execute(
                "UPDATE tracking_sessions SET evidence_bytes=evidence_bytes+?,dropped_frames=dropped_frames+? WHERE id=?",
                (size, producer_replacements, sid),
            )
            if row["phase"] == "bootstrap":
                self.db.execute(
                    "DELETE FROM tracking_frames WHERE session_id=? AND sequence>0 AND sequence<?",
                    (sid, sequence - self.cfg.frame_limit + 1),
                )
        return True

    def claim(self, sid, generation, previous_sequence, previous_capture, *, now=None):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            state = self.db.execute(
                "SELECT q.*,s.generation FROM tracking_streams q JOIN tracking_sessions s ON s.id=q.session_id WHERE q.session_id=?",
                (sid,),
            ).fetchone()
            if (
                not state
                or state["generation"] != generation
                or state["phase"] == "closed"
            ):
                return None
            if state["in_flight_sequence"] is not None:
                raise AssistantError(
                    "TRACKING_CLAIM_CONFLICT",
                    "Another model call owns a source snapshot.",
                )
            frames = [
                (r["sequence"], json.loads(r["record_json"]))
                for r in self.db.execute(
                    "SELECT sequence,record_json FROM tracking_frames WHERE session_id=? AND sequence>? ORDER BY sequence",
                    (sid, previous_sequence),
                )
            ]
            if state["phase"] == "seed":
                raise AssistantError(
                    "TRACKING_PHASE_INVALID",
                    "Initialize the approved anchor before claiming future inputs.",
                )
            choose = select_handoff if state["phase"] == "handoff" else select_frame
            arguments = {} if state["phase"] == "handoff" else {"phase": state["phase"]}
            selected = choose(
                frames,
                **arguments,
                previous_sequence=previous_sequence,
                previous_capture=previous_capture,
                now=time.time() if now is None else now,
                max_gap=self.cfg.experimental_initial_gap_s
                if state["phase"] == "handoff"
                else self.cfg.max_frame_gap_s,
                max_age=self.cfg.max_result_age_s,
            )
            if selected is None:
                return None
            self.db.execute(
                "UPDATE tracking_streams SET claimed_sequence=?,in_flight_sequence=?,skipped_frames=skipped_frames+? WHERE session_id=?",
                (selected.sequence, selected.sequence, selected.skipped, sid),
            )
            if state["phase"] in {"live", "handoff"}:
                self.db.execute(
                    "DELETE FROM tracking_frames WHERE session_id=? AND sequence>0",
                    (sid,),
                )
            return selected

    def completed(self, sid, sequence, was_head, fresh):
        """Called in the same transaction as generation-guarded publication."""
        phase = self.phase(sid)
        if phase is None:
            raise AssistantError("TRACKING_PROFILE_UNSUPPORTED", "No v2 stream state.")
        if phase == "seed":
            if sequence != 0:
                raise AssistantError(
                    "TRACKING_PHASE_INVALID",
                    "Only the original anchor can initialize this profile.",
                )
            phase = "handoff"
        elif phase == "handoff" and sequence > 0 and fresh:
            phase = "live"
        if phase == "bootstrap" and was_head and fresh:
            pending = self.db.execute(
                "SELECT MAX(sequence) FROM tracking_frames WHERE session_id=? AND sequence>?",
                (sid, sequence),
            ).fetchone()[0]
            self.db.execute(
                "DELETE FROM tracking_frames WHERE session_id=? AND sequence>0 AND (? IS NULL OR sequence<>?)",
                (sid, pending, pending),
            )
            phase = "live"
        self.db.execute(
            "UPDATE tracking_streams SET phase=?,in_flight_sequence=NULL,processed_frames=processed_frames+1,claimed_sequence=?,peak_live_pending=MAX(peak_live_pending,?) WHERE session_id=?",
            (
                phase,
                sequence,
                int(
                    phase == "live"
                    and self.db.execute(
                        "SELECT COUNT(*) FROM tracking_frames WHERE session_id=? AND sequence>?",
                        (sid, sequence),
                    ).fetchone()[0]
                    > 0
                ),
                sid,
            ),
        )
        return phase

    def close(self, sid):
        self.db.execute(
            "UPDATE tracking_streams SET phase='closed',in_flight_sequence=NULL WHERE session_id=?",
            (sid,),
        )
