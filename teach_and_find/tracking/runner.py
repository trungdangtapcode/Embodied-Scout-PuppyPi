"""Execute one claimed tracking observation through the original model."""

import io
import json
import time

import cv2
import numpy as np
from PIL import Image

from teach_and_find.storage import AssistantError
from teach_and_find.tracking.evidence import mask_bytes, save_mask
from teach_and_find.tracking.frames import FrameInbox
from teach_and_find.tracking.profile import POLICIES, canonical_profile, profile_record
from teach_and_find.tracking.schedule import ScheduledFrame
from teach_and_find.tracking.service import ACTIVE, TrackingService


class TrackingRunner:
    """Single-owner state machine; scheduler/storage/model responsibilities differ."""

    def __init__(self, settings, models):
        self.settings, self.models = settings, models
        self.identity = None
        self.sequence = -1
        self.previous_capture = None
        self.last_good = None
        self.catchup_started = None
        self.active_session = None

    def tick(self, store) -> bool:
        """Return whether an observation was published and the stream is live."""
        self.active_session = None
        svc = TrackingService(store, self.settings)
        row = store.db.execute(
            "SELECT * FROM tracking_sessions WHERE status IN (?,?,?,?,?)", ACTIVE
        ).fetchone()
        if row is None:
            self.identity = None
            self.models.processor = None
            return False
        self.active_session = (row["id"], row["generation"])
        cfg = self.settings.tracking
        if time.time() > min(row["expires_at"], row["lease_until"]):
            svc.finish(row["id"], "failed", "TRACKING_EXPIRED")
        elif canonical_profile(json.loads(row["profile_json"])) != profile_record(cfg):
            svc.finish(row["id"], "failed", "TRACKING_PROFILE_MISMATCH")
        elif cfg.profile_version not in POLICIES:
            svc.finish(row["id"], "failed", "TRACKING_PROFILE_UNSUPPORTED")
        else:
            return self._tick_stream(store, svc, row)
        return False

    def _tick_stream(self, store, svc, row) -> bool:
        inbox = FrameInbox(store, svc.cfg)
        phase = inbox.phase(row["id"])
        if phase is None:
            svc.finish(row["id"], "failed", "TRACKING_PROFILE_UNSUPPORTED")
        elif row["status"] == "preview_pending":
            self._preview(store, svc, row)
        elif row["status"] == "start_pending":
            self._initialize(store, svc, row)
        elif row["status"] == "running":
            return self._advance(store, svc, row, inbox, phase)
        return False

    def _preview(self, store, svc, row):
        anchor = json.loads(row["anchor_json"])
        masks, elapsed = self.models.preview(
            store.load_image(anchor["image_sha"]), json.loads(row["prompt_json"])
        )
        if not masks or any(
            m.shape != (anchor["height"], anchor["width"]) or not np.isfinite(score)
            for m, score in masks
        ):
            raise AssistantError(
                "TRACKING_MASK_INVALID", "Invalid preview shape or score."
            )
        candidates = [
            {
                "mask_sha": save_mask(store, m),
                "model_mask_quality_score": score,
                "foreground_pixels": int(m.sum()),
            }
            for m, score in masks
        ]
        preview = {
            "candidates": candidates,
            "selected": int(
                np.argmax([c["model_mask_quality_score"] for c in candidates])
            ),
            "elapsed_s": elapsed,
            "provenance": self.models.provenance,
            "anchor_image_sha": anchor["image_sha"],
        }
        size = sum(len(mask_bytes(store, c["mask_sha"])) for c in candidates)
        with store.db:
            changed = store.db.execute(
                "UPDATE tracking_sessions SET status='preview_ready',preview_json=?,evidence_bytes=evidence_bytes+? WHERE id=? AND generation=? AND revision=? AND status='preview_pending' AND evidence_bytes+?<=?",
                (
                    json.dumps(preview),
                    size,
                    row["id"],
                    row["generation"],
                    row["revision"],
                    size,
                    svc.cfg.evidence_limit_bytes,
                ),
            ).rowcount
            svc.event(
                row,
                "preview_completed" if changed else "preview_discarded",
                {"elapsed_s": elapsed},
            )
        if not changed:
            current = svc.row(row["id"], row["mode"])
            if (
                current["status"] == "preview_pending"
                and current["generation"] == row["generation"]
            ):
                svc.finish(row["id"], "failed", "TRACKING_STORAGE_LIMIT")

    def _initialize(self, store, svc, row):
        identity = (row["id"], row["generation"])
        if self.identity != identity:
            self.models.reset()
            self.identity = identity
            self.sequence = -1
            self.previous_capture = self.last_good = None
            self.catchup_started = time.monotonic()
        source = store.db.execute(
            "SELECT record_json FROM tracking_frames WHERE session_id=? AND sequence=0",
            (row["id"],),
        ).fetchone()
        if source is None:
            raise AssistantError(
                "TRACKING_ANCHOR_MISSING", "The approved source is unavailable."
            )
        preview = json.loads(row["preview_json"])
        candidate = preview["candidates"][preview["selected"]]
        seed = (
            np.asarray(Image.open(io.BytesIO(mask_bytes(store, candidate["mask_sha"]))))
            > 0
        ).astype(np.uint8)
        if not seed.any():
            raise AssistantError(
                "TRACKING_EMPTY_SEED", "Actual model seed mask is empty."
            )
        head = store.db.execute(
            "SELECT MAX(sequence) FROM tracking_frames WHERE session_id=?", (row["id"],)
        ).fetchone()[0]
        phase = "seed" if svc.cfg.profile_version == 3 else "bootstrap"
        selected = ScheduledFrame(0, json.loads(source[0]), head == 0, 0, phase)
        self._infer(store, svc, row, selected, seed)

    def _advance(self, store, svc, row, inbox, phase) -> bool:
        if self.identity != (row["id"], row["generation"]):
            svc.finish(row["id"], "interrupted", "TRACKING_PROCESSOR_LOST")
            return False
        if (
            phase in {"bootstrap", "handoff"}
            and time.monotonic() - self.catchup_started > svc.cfg.max_catchup_s
        ):
            code = (
                "TRACKING_HANDOFF_TIMEOUT"
                if phase == "handoff"
                else "TRACKING_CATCHUP_EXCEEDED"
            )
            svc.finish(row["id"], "failed", code)
            return False
        selected = inbox.claim(
            row["id"], row["generation"], self.sequence, self.previous_capture
        )
        if selected is None:
            return False
        return self._infer(store, svc, row, selected, None)

    def _infer(self, store, svc, row, selected, seed) -> bool:
        frame = selected.record
        captured = frame["capture_unix_ms"] / 1000
        claim_completed_ms = time.time() * 1000
        load_began = time.monotonic()
        image = store.load_image(frame["image_sha"])
        load_s = time.monotonic() - load_began
        began = time.time()
        cpu_began = time.process_time()
        mask, elapsed = self.models.step(image, seed)
        step_process_cpu_s = time.process_time() - cpu_began
        finished = time.time()
        if mask.shape != (frame["height"], frame["width"]):
            raise AssistantError(
                "TRACKING_MASK_INVALID",
                "Output dimensions differ from the processed source.",
            )
        gap = (
            None if self.previous_capture is None else captured - self.previous_capture
        )
        self.sequence, self.previous_capture = selected.sequence, captured
        pixels = int(mask.sum())
        self.last_good = captured if pixels else self.last_good
        if (
            not pixels
            and self.last_good is not None
            and captured - self.last_good >= svc.cfg.empty_grace_s
        ):
            svc.finish(row["id"], "failed", "TRACKING_LOST")
            return False
        encoding_began = time.monotonic()
        mask_sha = save_mask(store, mask)
        encoding_s = time.monotonic() - encoding_began
        record = {
            **frame,
            "sequence": selected.sequence,
            "generation": row["generation"],
            "mask_sha": mask_sha,
            "foreground_pixels": pixels,
            "observation_state": "initialization_only"
            if selected.phase == "seed"
            else ("tracked_unverified" if pixels else "uncertain"),
            "inference_started_unix_ms": began * 1000,
            "inference_finished_unix_ms": finished * 1000,
            "step_s": elapsed,
            "step_process_cpu_s": step_process_cpu_s,
            "image_load_s": load_s,
            "mask_persist_s": encoding_s,
            "mask_encoding": "binary_0_255_png_original_raster",
            "identity": "unverified",
            "source": "actual_original_cutie_inference",
            "scheduling_policy": POLICIES[svc.cfg.profile_version],
            "stream_phase_at_claim": selected.phase,
            "skipped_admitted_frames": selected.skipped,
            "capture_gap_s": gap,
        }
        if selected.sequence > 0:
            record["claim_completed_unix_ms"] = claim_completed_ms
        if pixels:
            x, y, width, height = cv2.boundingRect(mask)
            record["xyxy"] = [x, y, x + width, y + height]
        else:
            record["xyxy"] = None
        return self._publish(store, svc, row, selected, record)

    def _publish(self, store, svc, row, selected, record) -> bool:
        sid = row["id"]
        size = len(mask_bytes(store, record["mask_sha"]))
        wait_began = time.monotonic()
        with store.db:
            # Take the writer lock before the check; stop can never interleave
            # between a stale generation check and an observation commit.
            store.db.execute("BEGIN IMMEDIATE")
            record["publication_lock_wait_s"] = time.monotonic() - wait_began
            record["published_unix_ms"] = time.time() * 1000
            age = (record["published_unix_ms"] - record["capture_unix_ms"]) / 1000
            fresh = 0 <= age <= svc.cfg.max_result_age_s
            current = store.db.execute(
                "SELECT status,generation,evidence_bytes,expires_at,lease_until FROM tracking_sessions WHERE id=?",
                (sid,),
            ).fetchone()
            if (
                current["status"] not in ("start_pending", "running")
                or current["generation"] != row["generation"]
            ):
                svc.event(row, "observation_discarded", {"sequence": selected.sequence})
                return False
            if time.time() > min(current["expires_at"], current["lease_until"]):
                svc.finish(sid, "failed", "TRACKING_EXPIRED")
                return False
            if current["evidence_bytes"] + size > svc.cfg.evidence_limit_bytes:
                svc.finish(sid, "failed", "TRACKING_STORAGE_LIMIT")
                return False
            record["stream_phase_after"] = FrameInbox(store, svc.cfg).completed(
                sid, selected.sequence, selected.was_head, fresh
            )
            store.db.execute(
                "INSERT INTO tracking_observations VALUES(?,?,?,?)",
                (sid, row["generation"], selected.sequence, json.dumps(record)),
            )
            store.db.execute(
                "UPDATE tracking_sessions SET status='running',evidence_bytes=evidence_bytes+? WHERE id=?",
                (size, sid),
            )
        # Commit itself can stall; a pre-commit age check cannot certify delivery.
        post_commit_age = time.time() - record["capture_unix_ms"] / 1000
        fresh_after_commit = 0 <= post_commit_age <= svc.cfg.max_result_age_s
        if selected.phase in {"live", "handoff"} and not (fresh and fresh_after_commit):
            svc.finish(
                sid,
                "failed",
                "TRACKING_RESULT_STALE",
                {
                    "result_age": {
                        "stage": "after_commit" if fresh else "before_commit",
                        "observed_s": post_commit_age if fresh else age,
                        "limit_s": svc.cfg.max_result_age_s,
                    }
                },
            )
            return False
        elif (
            record["stream_phase_after"] == "bootstrap"
            and time.monotonic() - self.catchup_started > svc.cfg.max_catchup_s
        ):
            svc.finish(sid, "failed", "TRACKING_CATCHUP_EXCEEDED")
            return False
        return record["stream_phase_after"] == "live"
