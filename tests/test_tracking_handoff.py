"""Explicit offline fixtures for v3 lifecycle; these tests are not model-quality evidence."""

from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import time

import numpy as np
import pytest

from teach_and_find.storage import AssistantError, EvidenceStore
from teach_and_find.tracking_frames import FrameInbox
from teach_and_find.tracking_profile import canonical_profile, profile_record
from teach_and_find.tracking_schedule import select_handoff
from teach_and_find.tracking_service import TrackingService, frame_record, save_mask
from teach_and_find.tracking_worker import TrackingRunner
from test_tracking import cfg, frame, ready


@pytest.fixture
def handoff_cfg(cfg):
    return replace(
        cfg,
        tracking=replace(cfg.tracking, profile_version=3, experimental_initial_gap_s=4),
    )


class ModelDouble:
    def __init__(self):
        self.calls = []
        self.callback = None

    def reset(self):
        pass

    def step(self, image, seed):
        self.calls.append((image.copy(), None if seed is None else seed.copy()))
        if self.callback:
            self.callback()
        return np.ones(image.shape[:2], np.uint8), 0.01


def setup_session(store, settings):
    ready(store)
    svc = TrackingService(store, settings)
    anchor = frame()
    anchor = replace(
        anchor,
        captured_at=datetime.fromtimestamp(time.time() - 2, timezone.utc).isoformat(),
    )
    # Authored fresh selection fixture; capture time is old to test propagation.
    selected = svc.pin(anchor, "synthetic", "owner", "pin")
    mask = np.ones(anchor.image.shape[:2], np.uint8)
    preview = {"selected": 0, "candidates": [{"mask_sha": save_mask(store, mask)}]}
    with store.db:
        store.db.execute(
            "UPDATE tracking_sessions SET status='preview_ready',preview_json=? WHERE id=?",
            (json.dumps(preview), selected["id"]),
        )
    svc.start(selected["id"], "synthetic", "owner", 0, 0)
    return svc, selected["id"], anchor, mask


def offer(store, settings, sid, name, age=0):
    f = frame(name)
    f.image[:] = 120
    f = replace(
        f,
        captured_at=datetime.fromtimestamp(time.time() - age, timezone.utc).isoformat(),
    )
    record = frame_record(store, f)
    FrameInbox(store, settings.tracking).publish(sid, 1, record, 0, 0)
    return record


def test_v3_requires_explicit_envelope_and_canonical_paths(handoff_cfg):
    cfg = replace(handoff_cfg.tracking, experimental_initial_gap_s=0)
    with pytest.raises(AssistantError) as exc:
        profile_record(cfg)
    assert exc.value.code == "TRACKING_EXPERIMENT_REQUIRED"
    for gap in (float("nan"), -1, 11):
        with pytest.raises(AssistantError):
            profile_record(replace(cfg, experimental_initial_gap_s=gap))
    a = profile_record(handoff_cfg.tracking)
    b = dict(a, sources=str(Path(handoff_cfg.tracking.sources).absolute()))
    assert canonical_profile(a) == canonical_profile(b)
    old = profile_record(replace(cfg, profile_version=2))
    assert "experimental_initial_gap_s" not in old
    assert old["profile_version"] == 2


def test_v3_coalesces_from_pin_and_seeds_original_before_newest(handoff_cfg):
    with EvidenceStore(handoff_cfg.assistant.data_dir) as store:
        svc, sid, anchor, mask = setup_session(store, handoff_cfg)
        inbox = FrameInbox(store, handoff_cfg.tracking)
        for index in range(100):
            offer(store, handoff_cfg, sid, f"future-{index}")
            assert inbox.snapshot(sid)["pending"] == 1
        assert (
            store.db.execute(
                "SELECT COUNT(*) FROM tracking_frames WHERE session_id=?", (sid,)
            ).fetchone()[0]
            == 2
        )
        models = ModelDouble()
        runner = TrackingRunner(handoff_cfg, models)
        runner.tick(store)
        seeded = svc.get(sid, "synthetic")
        assert seeded["stream"]["phase"] == "handoff"
        assert seeded["latest"]["observation_state"] == "initialization_only"
        assert seeded["latest"]["stale"] is True
        np.testing.assert_array_equal(models.calls[0][0], anchor.image)
        np.testing.assert_array_equal(models.calls[0][1], mask)
        runner.tick(store)
        result = svc.get(sid, "synthetic")
        assert result["stream"]["phase"] == "live"
        assert result["latest"]["frame_id"] == "future-99"
        assert result["latest"]["skipped_admitted_frames"] == 99
        assert models.calls[1][1] is None
        assert result["stream"]["pending_replacements"] == 99
        assert result["temporal_contract"]["quality_qualified"] is False
        # Historical v2 and v3 retain their own config, not the currently selected host profile.
        other = TrackingService(
            store,
            replace(
                handoff_cfg,
                tracking=replace(
                    handoff_cfg.tracking,
                    profile_version=2,
                    experimental_initial_gap_s=0,
                ),
            ),
        )
        assert other.get(sid, "synthetic")["profile_version"] == 3
        assert other.get(sid, "synthetic")["stream"]["policy"].endswith(
            "v3_experimental"
        )


def test_handoff_never_uses_old_input_to_rescue_invalid_newest():
    frames = [(1, {"capture_unix_ms": 11000}), (2, {"capture_unix_ms": 15000})]
    with pytest.raises(AssistantError) as exc:
        select_handoff(
            frames,
            previous_sequence=0,
            previous_capture=10,
            now=15.1,
            max_gap=4,
            max_age=1,
        )
    assert exc.value.code == "TRACKING_INITIAL_GAP"
    with pytest.raises(AssistantError) as exc:
        select_handoff(
            frames[:1],
            previous_sequence=0,
            previous_capture=10,
            now=13,
            max_gap=4,
            max_age=1,
        )
    assert exc.value.code == "TRACKING_INPUT_STALE"
    with pytest.raises(AssistantError):
        select_handoff(
            frames[:1],
            previous_sequence=0,
            previous_capture=10,
            now=10.5,
            max_gap=4,
            max_age=1,
        )
    with pytest.raises(AssistantError):
        select_handoff(
            [], previous_sequence=0, previous_capture=10, now=15, max_gap=4, max_age=1
        )


@pytest.mark.parametrize("failure", ["stop", "lease", "slow"])
def test_handoff_late_inference_cannot_claim_success(handoff_cfg, monkeypatch, failure):
    with EvidenceStore(handoff_cfg.assistant.data_dir) as store:
        svc, sid, _, _ = setup_session(store, handoff_cfg)
        models = ModelDouble()
        runner = TrackingRunner(handoff_cfg, models)
        runner.tick(store)
        offer(store, handoff_cfg, sid, "newest")
        real_time = time.time

        def during():
            if failure == "stop":
                svc.stop(sid, "synthetic", "owner")
            elif failure == "lease":
                with store.db:
                    store.db.execute(
                        "UPDATE tracking_sessions SET lease_until=? WHERE id=?",
                        (real_time() - 1, sid),
                    )
            else:
                monkeypatch.setattr(
                    "teach_and_find.tracking_worker.time.time", lambda: real_time() + 2
                )

        models.callback = during
        runner.tick(store)
        result = svc.get(sid, "synthetic")
        expected = {
            "stop": "OPERATOR_STOP",
            "lease": "TRACKING_EXPIRED",
            "slow": "TRACKING_RESULT_STALE",
        }[failure]
        assert result["error_code"] == expected
        assert result["stream"]["phase"] == "closed"
        assert result["latest"]["stale"] is True
        assert len(result["observations"]) == (2 if failure == "slow" else 1)


def test_handoff_missing_history_does_not_trigger_replay_or_reseed(handoff_cfg):
    with EvidenceStore(handoff_cfg.assistant.data_dir) as store:
        svc, sid, _, _ = setup_session(store, handoff_cfg)
        models = ModelDouble()
        runner = TrackingRunner(handoff_cfg, models)
        runner.tick(store)
        runner.identity = None
        runner.tick(store)
        assert svc.get(sid, "synthetic")["error_code"] == "TRACKING_PROCESSOR_LOST"
        assert len(models.calls) == 1


def test_handoff_timeout_uses_monotonic_elapsed(handoff_cfg):
    with EvidenceStore(handoff_cfg.assistant.data_dir) as store:
        svc, sid, _, _ = setup_session(store, handoff_cfg)
        runner = TrackingRunner(handoff_cfg, ModelDouble())
        runner.tick(store)
        runner.catchup_started = time.monotonic() - 11
        runner.tick(store)
        assert svc.get(sid, "synthetic")["error_code"] == "TRACKING_HANDOFF_TIMEOUT"


def test_replacement_during_inference_preserves_claimed_source(handoff_cfg):
    with EvidenceStore(handoff_cfg.assistant.data_dir) as store:
        svc, sid, _, _ = setup_session(store, handoff_cfg)
        models = ModelDouble()
        runner = TrackingRunner(handoff_cfg, models)
        runner.tick(store)
        offer(store, handoff_cfg, sid, "claimed-before-inference")

        def arrivals():
            for i in range(10):
                offer(store, handoff_cfg, sid, f"during-inference-{i}")
                assert (
                    FrameInbox(store, handoff_cfg.tracking).snapshot(sid)["pending"]
                    == 1
                )

        models.callback = arrivals
        runner.tick(store)
        first = svc.get(sid, "synthetic")
        assert first["latest"]["frame_id"] == "claimed-before-inference"
        models.callback = None
        runner.tick(store)
        second = svc.get(sid, "synthetic")
        assert second["latest"]["frame_id"] == "during-inference-9"
        assert second["latest"]["skipped_admitted_frames"] == 9
        assert second["stream"]["pending"] == 0


def test_slow_mask_storage_is_part_of_freshness_budget(handoff_cfg, monkeypatch):
    import teach_and_find.tracking_worker as worker

    with EvidenceStore(handoff_cfg.assistant.data_dir) as store:
        svc, sid, _, _ = setup_session(store, handoff_cfg)
        runner = TrackingRunner(handoff_cfg, ModelDouble())
        runner.tick(store)
        offer(store, handoff_cfg, sid, "before-slow-storage")
        original_save = worker.save_mask
        real_time = time.time

        def slow_save(*args):
            result = original_save(*args)
            monkeypatch.setattr(worker.time, "time", lambda: real_time() + 2)
            return result

        monkeypatch.setattr(worker, "save_mask", slow_save)
        runner.tick(store)
        result = svc.get(sid, "synthetic")
        assert result["error_code"] == "TRACKING_RESULT_STALE"
        assert result["latest"]["stale"]


def test_writer_samples_newest_without_arrival_aliasing_or_catchup(
    handoff_cfg, monkeypatch
):
    """Virtual-clock feed regression with real inbox storage, no model inference."""
    from teach_and_find.tracking_service import TrackingFeed

    clock = [100.0]
    monkeypatch.setattr(
        "teach_and_find.tracking_service.time.monotonic", lambda: clock[0]
    )
    feed = TrackingFeed(handoff_cfg)
    writes = []

    class VirtualStop:
        stopped = False

        def is_set(self):
            return self.stopped

        def wait(self, seconds):
            clock[0] += seconds
            return self.stopped

    feed.closed = VirtualStop()
    take = feed.pending.take

    def checked_take():
        assert feed.pending.snapshot()["pending"] == 1
        return take()

    monkeypatch.setattr(feed.pending, "take", checked_take)
    publish = FrameInbox.publish

    def recording_publish(inbox, sid, generation, record, size, replacements):
        writes.append((clock[0], record["frame_id"], replacements))
        result = publish(inbox, sid, generation, record, size, replacements)
        if len(writes) == 1:
            clock[0] += 0.199
            feed.offer(frame("early"))
            clock[0] += 0.0005
            feed.offer(frame("newer-before-deadline"))
        elif len(writes) == 2:
            clock[0] += (
                0.35  # Slow persistence; next selection must not sleep 0.2 again.
            )
            feed.offer(frame("during-slow-write"))
        else:
            feed.closed.stopped = True
        return result

    monkeypatch.setattr(FrameInbox, "publish", recording_publish)
    with EvidenceStore(handoff_cfg.assistant.data_dir) as store:
        setup_session(store, handoff_cfg)
    feed.offer(frame("first"))
    feed.loop()
    assert [w[1] for w in writes] == [
        "first",
        "newer-before-deadline",
        "during-slow-write",
    ]
    assert [w[0] for w in writes] == pytest.approx([100, 100.2, 100.55])
    assert writes[1][2] == 1


def test_future_clock_cannot_be_published_as_fresh_live_input():
    from teach_and_find.tracking_schedule import select_frame

    with pytest.raises(AssistantError) as exc:
        select_frame(
            [(2, {"capture_unix_ms": 10500})],
            phase="live",
            previous_sequence=1,
            previous_capture=10,
            now=10.4,
            max_gap=0.6,
            max_age=1,
        )
    assert exc.value.code == "TRACKING_INPUT_STALE"


def test_explicit_worker_memory_budget_is_shared_and_invalid_values_fail(monkeypatch):
    from teach_and_find.config import Settings

    monkeypatch.setenv("PUPPYPI_TRACKING_CUDA_BUDGET_MIB", "4096")
    configured = Settings().tracking
    assert profile_record(configured)["cuda_budget_mib"] == 4096
    for invalid in (0, -1, True):
        with pytest.raises(AssistantError, match="allocator budget"):
            profile_record(replace(configured, cuda_budget_mib=invalid))
