"""Offline lifecycle/failure tests. Model doubles do not establish model quality."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError
from dataclasses import replace
from datetime import datetime, timezone
import json
import sqlite3
from threading import Event
import time

import numpy as np
import pytest

from teach_and_find.camera import CameraFrame
from teach_and_find.config import Settings
from teach_and_find.inference.recorded_memory.budget import reserve_call
from teach_and_find.storage import AssistantError, EvidenceStore
from teach_and_find.tracking.evidence import frame_record, mask_bytes, save_mask
from teach_and_find.tracking.runner import TrackingRunner
from teach_and_find.tracking.service import TrackingService, record_tracking_fault


@pytest.fixture
def cfg(tmp_path):
    settings = Settings()
    return replace(
        settings,
        assistant=replace(settings.assistant, data_dir=str(tmp_path)),
        tracking=replace(settings.tracking, enabled=True),
    )


def frame(name="anchor"):
    return CameraFrame(
        np.full((48, 64, 3), 80, np.uint8),
        name,
        datetime.now(timezone.utc).isoformat(),
        time.monotonic(),
        0,
        True,
        {"camera_id": "explicit-offline-fixture", "session_id": "test-session"},
    )


def ready(store):
    with store.db:
        store.db.execute(
            "INSERT OR REPLACE INTO tracking_worker VALUES(1,?,?,?,?)",
            (0, time.time(), "ready", "null"),
        )


def test_missing_worker_owner_mode_revision_and_invalid_prompts(cfg):
    with EvidenceStore(cfg.assistant.data_dir) as store:
        svc = TrackingService(store, cfg)
        with pytest.raises(AssistantError) as exc:
            svc.pin(frame(), "synthetic", "owner", "pin")
        assert exc.value.code == "TRACKING_WORKER_UNAVAILABLE"
        assert (
            store.db.execute("SELECT COUNT(*) FROM tracking_sessions").fetchone()[0]
            == 0
        )
        ready(store)
        anchor = frame()
        selected = svc.pin(anchor, "synthetic", "owner", "pin")
        assert svc.pin(anchor, "synthetic", "owner", "pin")["id"] == selected["id"]
        with pytest.raises(AssistantError) as exc:
            svc.stop(selected["id"], "synthetic", "other-owner")
        assert exc.value.code == "TRACKING_OWNERSHIP"
        with pytest.raises(AssistantError):
            svc.get(selected["id"], "physical")
        with pytest.raises(AssistantError) as exc:
            svc.prompt(selected["id"], "synthetic", "owner", 0, [[64, 20]], [1], None)
        assert exc.value.code == "PROMPT_INVALID"
        prompted = svc.prompt(
            selected["id"], "synthetic", "owner", 0, [[20, 20]], [1], None
        )
        assert prompted["revision"] == 1
        with pytest.raises(AssistantError) as exc:
            svc.prompt(selected["id"], "synthetic", "owner", 0, [[21, 20]], [1], None)
        assert exc.value.code == "TRACKING_REVISION_CONFLICT"


def test_tracking_records_lock_contention_after_the_writer_releases(cfg):
    directory = cfg.assistant.data_dir
    with EvidenceStore(directory) as writer, ThreadPoolExecutor(max_workers=1) as workers:
        ready(writer)
        service = TrackingService(writer, cfg)
        selected = service.pin(frame(), "synthetic", "owner", "pin")
        target = (selected["id"], selected["generation"])
        writer.db.execute("BEGIN IMMEDIATE")
        try:
            with EvidenceStore(directory) as live:
                TrackingService(live, cfg)
                with pytest.raises(sqlite3.OperationalError) as caught:
                    live.db.execute("BEGIN IMMEDIATE")
            assert caught.value.sqlite_errorcode == sqlite3.SQLITE_BUSY
            terminal = workers.submit(
                record_tracking_fault,
                cfg,
                target,
                caught.value,
                default_code="TRACKING_INFERENCE_FAILED",
            )
            with pytest.raises(TimeoutError):
                terminal.result(timeout=0.2)
        finally:
            writer.db.rollback()
        terminal.result(timeout=2)
        result = service.get(selected["id"], "synthetic")
        assert result["status"] == "failed"
        assert result["error_code"] == "TRACKING_STORAGE_BUSY"
        assert result["observations"] == []
        stored_error = json.loads(service.row(selected["id"], "synthetic")["error_json"])
        assert stored_error["origin"] == "TRACKING_INFERENCE_FAILED"
        assert stored_error["operation"] == "test_tracking_records_lock_contention_after_the_writer_releases"


def test_poll_reads_with_a_healthy_lease_and_renews_only_when_due(cfg):
    directory = cfg.assistant.data_dir
    with EvidenceStore(directory) as writer:
        ready(writer)
        service = TrackingService(writer, cfg)
        selection = service.pin(frame(), "synthetic", "owner", "pin")
        sid = selection["id"]
        initial = service.row(sid, "synthetic")["lease_until"]
        writer.db.execute("BEGIN IMMEDIATE")
        try:
            with EvidenceStore(directory) as reader:
                polled = TrackingService(reader, cfg)
                assert polled.poll_session(sid, "synthetic", "owner")["status"] == "selecting"
                assert polled.row(sid, "synthetic")["lease_until"] == initial
        finally:
            writer.db.rollback()

        for remaining, renew_lease, should_renew in [(1, False, False), (1, True, True), (-1, True, False)]:
            before = time.time() + remaining
            with writer.db:
                writer.db.execute("UPDATE tracking_sessions SET lease_until=? WHERE id=?", (before, sid))
            service.poll_session(sid, "synthetic", "owner", renew_lease=renew_lease)
            after = service.row(sid, "synthetic")["lease_until"]
            if should_renew:
                assert after > before
            else:
                assert after == before


def test_due_poll_waiting_on_a_writer_cannot_extend_an_expired_lease(cfg):
    directory = cfg.assistant.data_dir
    attempting_write = Event()

    def poll(sid):
        with EvidenceStore(directory) as reader:
            reader.db.set_trace_callback(
                lambda statement: attempting_write.set() if statement == "BEGIN IMMEDIATE" else None
            )
            return TrackingService(reader, cfg, limit_live_storage_wait=False).poll_session(
                sid, "synthetic", "owner"
            )

    with EvidenceStore(directory) as writer, ThreadPoolExecutor(max_workers=1) as workers:
        ready(writer)
        svc = TrackingService(writer, cfg)
        sid = svc.pin(frame(), "synthetic", "owner", "pin")["id"]
        expires = time.time() + 0.5
        with writer.db:
            writer.db.execute("UPDATE tracking_sessions SET lease_until=? WHERE id=?", (expires, sid))
        writer.db.execute("BEGIN IMMEDIATE")
        try:
            pending = workers.submit(poll, sid)
            assert attempting_write.wait(1)
            time.sleep(max(0, expires - time.time()) + 0.02)
        finally:
            writer.db.rollback()
        pending.result(timeout=2)
        assert svc.row(sid, "synthetic")["lease_until"] == expires


def test_stop_during_upstream_preview_discards_late_publication(cfg):
    with EvidenceStore(cfg.assistant.data_dir) as store:
        ready(store)
        svc = TrackingService(store, cfg)
        selected = svc.pin(frame(), "synthetic", "owner", "pin")
        svc.prompt(selected["id"], "synthetic", "owner", 0, [[20, 20]], [1], None)

        class ExplicitTestDouble:
            provenance = {"source": "offline_orchestration_test_double"}

            def preview(self, image, prompt):
                svc.stop(selected["id"], "synthetic", "owner")
                return [(np.ones(image.shape[:2], np.uint8), 0.5)], 0.01

        TrackingRunner(cfg, ExplicitTestDouble()).tick(store)
        result = svc.get(selected["id"], "synthetic")
        assert result["status"] == "stopped" and result["generation"] == 2
        assert result["preview"] is None and result["latest"] is None
        assert (
            store.db.execute(
                "SELECT COUNT(*) FROM tracking_events WHERE kind='preview_discarded'"
            ).fetchone()[0]
            == 1
        )


def test_stop_during_model_step_does_not_publish_or_resurrect(cfg):
    with EvidenceStore(cfg.assistant.data_dir) as store:
        ready(store)
        svc = TrackingService(store, cfg)
        selected = svc.pin(frame(), "synthetic", "owner", "pin")
        mask = np.ones((48, 64), np.uint8)
        preview = {"selected": 0, "candidates": [{"mask_sha": save_mask(store, mask)}]}
        with store.db:
            store.db.execute(
                "UPDATE tracking_sessions SET status='preview_ready',preview_json=? WHERE id=?",
                (json.dumps(preview), selected["id"]),
            )
        svc.start(
            selected["id"],
            "synthetic",
            "owner",
            0,
            0,
            current_provenance=selected["anchor"]["provenance"],
        )

        class ExplicitTestDouble:
            def reset(self):
                pass

            def step(self, image, seed):
                svc.stop(selected["id"], "synthetic", "owner")
                return mask, 0.01

        TrackingRunner(cfg, ExplicitTestDouble()).tick(store)
        assert svc.get(selected["id"], "synthetic")["status"] == "stopped"
        assert (
            store.db.execute("SELECT COUNT(*) FROM tracking_observations").fetchone()[0]
            == 0
        )


def test_approval_cannot_use_preview_from_replaced_camera_session(cfg):
    with EvidenceStore(cfg.assistant.data_dir) as store:
        ready(store)
        svc = TrackingService(store, cfg)
        anchor = frame()
        selected = svc.pin(anchor, "synthetic", "owner", "pin")
        digest = save_mask(store, np.ones(anchor.image.shape[:2], np.uint8))
        preview = {"selected": 0, "candidates": [{"mask_sha": digest}]}
        with store.db:
            store.db.execute(
                "UPDATE tracking_sessions SET status='preview_ready',preview_json=? WHERE id=?",
                (json.dumps(preview), selected["id"]),
            )

        with pytest.raises(AssistantError) as exc:
            svc.start(
                selected["id"],
                "synthetic",
                "owner",
                0,
                0,
                current_provenance={**anchor.provenance, "session_id": "replacement"},
            )
        assert exc.value.code == "CAMERA_SESSION_CHANGED"
        terminal = svc.get(selected["id"], "synthetic")
        assert terminal["status"] == "failed"
        assert terminal["preview"] == preview
        assert terminal["observations"] == []


def test_mask_corruption_fails_without_replacement(cfg):
    with EvidenceStore(cfg.assistant.data_dir) as store:
        with pytest.raises(AssistantError) as exc:
            save_mask(store, np.array([[0, 255]], dtype=np.uint8))
        assert exc.value.code == "TRACKING_MASK_INVALID"
        digest = save_mask(store, np.ones((10, 10), np.uint8))
        (store.root / "tracking-masks" / f"{digest}.png").write_bytes(b"corrupt")
        with pytest.raises(AssistantError) as exc:
            mask_bytes(store, digest)
        assert exc.value.code == "TRACKING_MASK_CORRUPT"
        bad = replace(frame(), freshness_verified=False)
        with pytest.raises(AssistantError):
            frame_record(store, bad)


def test_paid_attempt_cap_is_global_concurrent_and_persistent(tmp_path):
    cfg = replace(
        Settings().memory,
        global_call_budget_file=str(tmp_path / "paid.json"),
        global_call_budget=15,
    )

    def attempt(_):
        try:
            reserve_call(cfg)
            return True
        except AssistantError as exc:
            assert exc.code == "MODEL_GLOBAL_BUDGET_EXHAUSTED"
            return False

    with ThreadPoolExecutor(max_workers=8) as executor:
        assert sum(executor.map(attempt, range(35))) == 15
    assert json.loads((tmp_path / "paid.json").read_text())["attempts"] == 15
    with pytest.raises(AssistantError) as exc:
        reserve_call(cfg)
    assert exc.value.code == "MODEL_GLOBAL_BUDGET_EXHAUSTED"
    with pytest.raises(AssistantError) as exc:
        reserve_call(replace(cfg, global_call_budget=16))
    assert exc.value.code == "MODEL_GLOBAL_BUDGET_CONFLICT"


def test_preview_bytes_cannot_exceed_session_budget(cfg):
    with EvidenceStore(cfg.assistant.data_dir) as store:
        source = frame()
        anchor_size = len(store.image_bytes(store.save_image(source.image)))
        cfg = replace(
            cfg, tracking=replace(cfg.tracking, evidence_limit_bytes=anchor_size + 1)
        )
        ready(store)
        svc = TrackingService(store, cfg)
        session = svc.pin(source, "synthetic", "owner", "pin")
        svc.prompt(session["id"], "synthetic", "owner", 0, [[20, 20]], [1], None)

        class ExplicitTestDouble:
            provenance = {"source": "offline_orchestration_test_double"}

            def preview(self, image, prompt):
                return [(np.ones(image.shape[:2], np.uint8), 0.5)], 0.01

        TrackingRunner(cfg, ExplicitTestDouble()).tick(store)
        result = svc.get(session["id"], "synthetic")
        assert result["status"] == "failed"
        assert result["error_code"] == "TRACKING_STORAGE_LIMIT"
        assert result["preview"] is None and result["latest"] is None
