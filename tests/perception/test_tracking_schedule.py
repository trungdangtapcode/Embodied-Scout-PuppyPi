"""Deterministic overload/race tests; no learned inference is claimed here."""

from dataclasses import replace
import json
import threading

import pytest

from teach_and_find.storage import AssistantError, EvidenceStore, MIGRATIONS
from teach_and_find.tracking.frames import FrameInbox
from teach_and_find.tracking.schedule import LatestMailbox, select_frame
from teach_and_find.tracking.service import TrackingService
from test_tracking import cfg, frame, ready  # Reuse explicit offline fixture.


def record(sequence, capture):
    return {"frame_id": f"fixture-{sequence}", "capture_unix_ms": capture * 1000}


def test_mailbox_replaces_old_waiting_work_and_close_wakes_consumer():
    mailbox = LatestMailbox()
    for value in range(10000):
        mailbox.offer(value)
    assert mailbox.snapshot() == {"pending": 1, "replacements": 9999}
    current = mailbox.take()
    for value in range(10000, 11000):
        mailbox.offer(value)
    assert current == 9999  # In-flight ownership is independent of new offers.
    assert mailbox.take() == 10999
    done = []
    waiting = threading.Thread(target=lambda: done.append(mailbox.take()))
    waiting.start()
    mailbox.close()
    waiting.join(timeout=1)
    assert not waiting.is_alive() and done == [None]
    assert mailbox.offer(11000) is False


def test_live_selects_newest_bootstrap_uses_bounded_temporal_hops():
    frames = [(i, record(i, i * 0.125)) for i in range(1, 21)]
    bootstrap = select_frame(
        frames,
        phase="bootstrap",
        previous_sequence=0,
        previous_capture=0,
        now=2.6,
        max_gap=0.6,
        max_age=1,
    )
    assert bootstrap.sequence == 4 and bootstrap.skipped == 3
    assert not bootstrap.was_head
    live = select_frame(
        frames[-4:],
        phase="live",
        previous_sequence=16,
        previous_capture=2,
        now=2.6,
        max_gap=0.6,
        max_age=1,
    )
    assert live.sequence == 20 and live.was_head and live.skipped == 3
    with pytest.raises(AssistantError) as exc:
        select_frame(
            frames,
            phase="live",
            previous_sequence=0,
            previous_capture=0,
            now=2.6,
            max_gap=0.6,
            max_age=1,
        )
    assert exc.value.code == "TRACKING_FRAME_GAP"
    assert exc.value.measurement == {
        "phase": "live", "reason": "source_gap", "observed_s": 2.5, "limit_s": 0.6
    }
    with pytest.raises(AssistantError) as exc:
        select_frame(
            frames[-4:],
            phase="live",
            previous_sequence=16,
            previous_capture=2,
            now=3.6,
            max_gap=0.6,
            max_age=1,
        )
    assert exc.value.code == "TRACKING_INPUT_STALE"


def test_live_inbox_bounds_pending_sequence_and_stop_publication(cfg):
    with EvidenceStore(cfg.assistant.data_dir) as store:
        ready(store)
        svc = TrackingService(store, cfg)
        session = svc.pin(frame(), "synthetic", "owner", "pin")
        sid = session["id"]
        inbox = FrameInbox(store, cfg.tracking)
        with store.db:
            store.db.execute(
                "UPDATE tracking_streams SET phase='live' WHERE session_id=?", (sid,)
            )
        for i in range(1, 101):
            assert inbox.publish(sid, 1, record(i, i * 0.005), 0, 0)
        state = inbox.snapshot(sid)
        assert state["pending"] == 1 and state["pending_replacements"] == 99
        assert state["peak_live_pending"] == 1 and state["next_sequence"] == 101
        claimed = inbox.claim(sid, 1, 0, 0, now=0.51)
        assert claimed.sequence == 100 and claimed.record["frame_id"] == "fixture-100"
        assert inbox.snapshot(sid)["pending"] == 0
        for i in range(101, 111):
            inbox.publish(sid, 1, record(i, i * 0.005), 0, 0)
        assert claimed.record["frame_id"] == "fixture-100"
        assert inbox.snapshot(sid)["pending"] == 1
        with store.db:
            inbox.completed(sid, claimed.sequence, True, True)
        next_frame = inbox.claim(sid, 1, 100, 0.5, now=0.56)
        assert next_frame.sequence == 110 and next_frame.skipped == 9
        svc.stop(sid, "synthetic", "owner")
        assert inbox.publish(sid, 1, record(111, 0.555), 0, 0) is False
        assert inbox.claim(sid, 1, 110, 0.55, now=0.56) is None
        assert inbox.snapshot(sid)["phase"] == "closed"


def test_bootstrap_keeps_bounded_history_and_transitions_to_one_pending(cfg):
    cfg = replace(cfg, tracking=replace(cfg.tracking, frame_limit=4))
    with EvidenceStore(cfg.assistant.data_dir) as store:
        ready(store)
        svc = TrackingService(store, cfg)
        sid = svc.pin(frame(), "synthetic", "owner", "pin")["id"]
        inbox = FrameInbox(store, cfg.tracking)
        for i in range(1, 7):
            inbox.publish(sid, 1, record(i, i * 0.1), 0, 0)
        assert (
            store.db.execute(
                "SELECT COUNT(*) FROM tracking_frames WHERE session_id=?", (sid,)
            ).fetchone()[0]
            == 5
        )
        selected = inbox.claim(sid, 1, 0, 0, now=0.7)
        with store.db:
            inbox.completed(sid, selected.sequence, selected.was_head, True)
        if not selected.was_head:
            selected = inbox.claim(
                sid,
                1,
                selected.sequence,
                selected.record["capture_unix_ms"] / 1000,
                now=0.7,
            )
            with store.db:
                inbox.completed(sid, selected.sequence, selected.was_head, True)
        assert inbox.snapshot(sid)["phase"] == "live"
        for i in range(7, 100):
            inbox.publish(sid, 1, record(i, i * 0.1), 0, 0)
        assert inbox.snapshot(sid)["pending"] == 1
        assert (
            store.db.execute(
                "SELECT COUNT(*) FROM tracking_frames WHERE session_id=?", (sid,)
            ).fetchone()[0]
            == 2
        )


def test_legacy_session_is_not_silently_reinterpreted(cfg):
    with EvidenceStore(cfg.assistant.data_dir) as store:
        ready(store)
        svc = TrackingService(store, cfg)
        sid = svc.pin(frame(), "synthetic", "owner", "pin")["id"]
        with store.db:
            store.db.execute("DELETE FROM tracking_streams WHERE session_id=?", (sid,))
            profile = json.loads(
                store.db.execute(
                    "SELECT profile_json FROM tracking_sessions WHERE id=?", (sid,)
                ).fetchone()[0]
            )
            profile["profile_version"] = 1
            store.db.execute(
                "UPDATE tracking_sessions SET profile_json=? WHERE id=?",
                (json.dumps(profile), sid),
            )
        assert svc.get(sid, "synthetic")["stream"] is None
        assert store.db.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS)


def test_temporal_policy_has_no_framework_or_storage_import_dependency():
    import subprocess
    import sys

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; import teach_and_find.tracking.schedule; "
            "assert not ({'torch', 'cv2', 'sqlite3', 'fastapi'} & sys.modules.keys())",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_clock_regression_is_not_an_acceptable_latest_frame():
    with pytest.raises(AssistantError) as exc:
        select_frame(
            [(12, record(12, 9.9))],
            phase="live",
            previous_sequence=11,
            previous_capture=10,
            now=10.1,
            max_gap=0.6,
            max_age=1,
        )
    assert exc.value.code == "TRACKING_FRAME_GAP"
    assert exc.value.measurement["reason"] == "capture_order"
    assert exc.value.measurement["observed_s"] == pytest.approx(-0.1)


def test_gap_diagnostic_distinguishes_missing_source_from_unreachable_bootstrap():
    with pytest.raises(AssistantError) as waiting:
        select_frame([], phase="live", previous_sequence=4, previous_capture=1,
                     now=1.75, max_gap=0.6, max_age=1)
    with pytest.raises(AssistantError) as bootstrap:
        select_frame([(1, record(1, 1.606)), (2, record(2, 1.8))],
                     phase="bootstrap", previous_sequence=0, previous_capture=1,
                     now=1.9, max_gap=0.6, max_age=1)
    assert waiting.value.measurement["reason"] == "no_pending_source"
    assert waiting.value.measurement["observed_s"] == 0.75
    assert bootstrap.value.measurement["reason"] == "bootstrap_gap"
    assert bootstrap.value.measurement["observed_s"] == pytest.approx(0.606)


def test_duplicate_source_after_claim_cannot_reenter_or_rewrite_capture_time(cfg):
    """Regression for actual CUDA :33 accepted twice after inbox consumption."""
    with EvidenceStore(cfg.assistant.data_dir) as store:
        ready(store)
        svc = TrackingService(store, cfg)
        sid = svc.pin(frame(), "synthetic", "owner", "dup-pin")["id"]
        inbox = FrameInbox(store, cfg.tracking)
        with store.db:
            store.db.execute(
                "UPDATE tracking_streams SET phase='live' WHERE session_id=?", (sid,)
            )
        original = {
            **record(33, 1.0),
            "image_sha": "same-source-pixels",
            "provenance": {"capture_unix_ns": 1000000000, "sim_stamp_ns": 6206000000},
        }
        assert inbox.publish(sid, 1, original, 120, 0)
        claimed = inbox.claim(sid, 1, 0, 0.8, now=1.1)
        # The live queue has already removed the claimed row. Another relay poll
        # has the same source ID/pixels/token but a 133 us older host estimate.
        repeated = {**original, "capture_unix_ms": 999.867}
        assert inbox.publish(sid, 1, repeated, 120, 2) is False
        assert inbox.snapshot(sid)["pending"] == 0
        assert inbox.snapshot(sid)["duplicate_source_frames"] == 1
        assert inbox.snapshot(sid)["next_sequence"] == 2
        with store.db:
            inbox.completed(sid, claimed.sequence, True, True)
        assert inbox.publish(sid, 1, repeated, 120, 0) is False
        assert (
            svc.get(sid, "synthetic")["evidence_bytes"]
            == len(
                store.image_bytes(
                    json.loads(
                        store.db.execute(
                            "SELECT anchor_json FROM tracking_sessions WHERE id=?",
                            (sid,),
                        ).fetchone()[0]
                    )["image_sha"]
                )
            )
            + 120
        )
    # Protection is durable, not a worker-local cache lost when the DB is reopened.
    with EvidenceStore(cfg.assistant.data_dir) as reopened:
        inbox = FrameInbox(reopened, cfg.tracking)
        assert inbox.publish(sid, 1, repeated, 120, 0) is False
        assert inbox.snapshot(sid)["duplicate_source_frames"] == 3
        # Conflicting same-ID pixels/source capture tokens are explicit failure.
        for conflict in [
            {**original, "image_sha": "different-pixels"},
            {
                **original,
                "provenance": {
                    "capture_unix_ns": 2000000000,
                    "sim_stamp_ns": 6206000000,
                },
            },
        ]:
            with pytest.raises(AssistantError, match="conflicting pixels"):
                inbox.publish(sid, 1, conflict, 120, 0)
        # A genuinely distinct source with a backward clock is still rejected.
        assert inbox.publish(
            sid, 1, {**repeated, "frame_id": "distinct-source"}, 120, 0
        )
        with pytest.raises(AssistantError, match="Newest source gap"):
            inbox.claim(sid, 1, claimed.sequence, 1.0, now=1.1)


def test_repeated_old_source_cannot_replace_newer_pending_camera_sequence(cfg):
    with EvidenceStore(cfg.assistant.data_dir) as store:
        ready(store)
        svc = TrackingService(store, cfg)
        sid = svc.pin(frame(), "synthetic", "owner", "source-order")["id"]
        inbox = FrameInbox(store, cfg.tracking)
        with store.db:
            store.db.execute(
                "UPDATE tracking_streams SET phase='live' WHERE session_id=?", (sid,)
            )
        a = {**record(33, 1.0), "provenance": {"sequence": 33}, "image_sha": "pixels-A"}
        b = {**record(34, 1.2), "provenance": {"sequence": 34}, "image_sha": "pixels-B"}
        assert inbox.publish(sid, 1, a, 20, 0)
        assert inbox.publish(sid, 1, b, 20, 0)
        state = inbox.snapshot(sid)
        with pytest.raises(AssistantError, match="camera sequence"):
            inbox.publish(sid, 1, a, 20, 0)
        assert inbox.snapshot(sid) == state
        selected = inbox.claim(sid, 1, 0, 0.8, now=1.3)
        assert selected.record["frame_id"] == b["frame_id"]


def test_real_feed_does_not_hide_conflicting_pending_source_behind_queue_lookup(cfg):
    import time
    import numpy as np
    from teach_and_find.tracking.feed import TrackingFeed

    configured = replace(
        cfg,
        tracking=replace(cfg.tracking, profile_version=3, experimental_initial_gap_s=4),
    )
    with EvidenceStore(configured.assistant.data_dir) as store:
        ready(store)
        svc = TrackingService(store, configured)
        sid = svc.pin(frame(), "synthetic", "owner", "feed-collision")["id"]
        feed = TrackingFeed(configured)
        feed.start()
        try:
            source = frame("one-source-id")
            feed.offer(source)
            until = time.monotonic() + 2
            while (
                FrameInbox(store, configured.tracking).snapshot(sid)["offered_frames"]
                < 1
            ):
                assert time.monotonic() < until
                time.sleep(0.01)
            conflicting = replace(
                frame("one-source-id"), image=np.full_like(source.image, 81)
            )
            feed.offer(conflicting)
            while svc.row(sid, "synthetic")["status"] != "failed":
                assert time.monotonic() < until
                time.sleep(0.01)
            assert (
                svc.row(sid, "synthetic")["error_code"] == "TRACKING_FRAME_ID_COLLISION"
            )
        finally:
            feed.close()
