"""Camera producer timing with explicit synthetic work/clock, no models or robot."""

from dataclasses import replace
import time
from types import SimpleNamespace

import numpy as np
import pytest

from teach_and_find.camera import CameraFrame
from teach_and_find.config import Settings
from teach_and_find.errors import AssistantError
from teach_and_find.library import utc_now
from teach_and_find.mobile.runtime import OperatorRuntime
import teach_and_find.mobile.runtime as runtime_module


def test_camera_work_counts_towards_cadence_and_overrun_does_not_queue(monkeypatch):
    clock = SimpleNamespace(now=0.0)
    starts, work = [], [0.08, 0.08, 0.35, 0.08, 0.08]

    class Device:
        mode = "synthetic"

        def read_frame(self):
            starts.append(clock.now)
            clock.now += work[len(starts) - 1]
            return CameraFrame(
                np.zeros((32, 32, 3), np.uint8),
                str(len(starts)),
                utc_now(),
                clock.now,
                0,
                True,
                {"camera_id": "unit-fixture"},
            )

    class Stop:
        def __init__(self):
            self.calls = 0

        def is_set(self):
            return self.calls == len(work)

        def wait(self, duration):
            clock.now += duration
            self.calls += 1

    cfg = Settings()
    cfg = replace(cfg, mobile=replace(cfg.mobile, frame_poll_s=0.1))
    runtime = OperatorRuntime(cfg, Device())
    runtime.stop_event = Stop()
    monkeypatch.setattr(
        runtime_module, "time", SimpleNamespace(monotonic=lambda: clock.now)
    )
    runtime._camera_loop()
    assert starts == pytest.approx([0, 0.1, 0.2, 0.55, 0.65])
    assert runtime.latest.frame_id == "5"
    assert runtime.gate.owner is None


@pytest.mark.parametrize("field", ("pixels", "capture_unix_ns", "sim_stamp_ns"))
def test_repeat_keeps_capture_time_and_conflicting_source_disconnects(field):
    original = CameraFrame(
        np.zeros((32, 32, 3), np.uint8),
        "fixture:1",
        "2026-01-01T00:00:00.200000+00:00",
        time.monotonic(),
        0.1,
        True,
        {
            "camera_id": "unit-fixture", "session_id": "fixture", "sequence": 1,
            "capture_unix_ns": 1_000_000_000, "sim_stamp_ns": 400_000_000,
        },
    )
    repeat = replace(original, captured_at="2026-01-01T00:00:00.201000+00:00")
    if field == "pixels":
        conflict = replace(repeat, image=np.full_like(original.image, 255))
    else:
        conflict = replace(repeat, provenance={**repeat.provenance, field: repeat.provenance[field] + 1})
    samples = iter([original, repeat, conflict])

    def read_frame():
        sample = next(samples)
        if sample is conflict:
            runtime.stop_event.set()
        return sample

    cfg = Settings()
    cfg = replace(cfg, mobile=replace(cfg.mobile, frame_poll_s=0.001))
    runtime = OperatorRuntime(cfg, SimpleNamespace(mode="synthetic", read_frame=read_frame))
    runtime._camera_loop()

    cached, _ = runtime.frame(original.frame_id)
    assert cached.captured_at == original.captured_at
    assert cached.received_monotonic == original.received_monotonic
    assert np.array_equal(cached.image, original.image)
    assert not runtime.connected
    assert runtime.error == "CAMERA_SOURCE_CONFLICT"
    assert not runtime.status()["camera"]["fresh"]
    with pytest.raises(runtime_module.AssistantError) as rejected:
        runtime.frame(original.frame_id, require_fresh=True)
    assert rejected.value.code == "CAPTURE_CONFLICT"


def test_camera_window_rejects_conflicts_inside_its_selected_suffix():
    runtime = OperatorRuntime(Settings(), SimpleNamespace(mode="synthetic"))
    original = CameraFrame(
        np.zeros((32, 32, 3), np.uint8), "fixture:1", utc_now(), time.monotonic(), 0, True,
        {"camera_id": "unit-fixture", "session_id": "fixture", "sequence": 1, "capture_unix_ns": 1},
    )
    current = replace(original, frame_id="fixture:2", provenance={
        **original.provenance, "sequence": 2, "capture_unix_ns": 2,
    })
    frames = runtime.camera_frames
    frames.publish(*frames.prepare(original))
    with pytest.raises(AssistantError) as conflict:
        frames.prepare(replace(original, provenance={**original.provenance, "capture_unix_ns": 3}))
    assert conflict.value.code == "CAMERA_SOURCE_CONFLICT"
    frames.publish(*frames.prepare(current))

    with pytest.raises(AssistantError) as rejected:
        runtime.frame_window(current.frame_id)
    assert rejected.value.code == "CAPTURE_CONFLICT"
    assert [frame.frame_id for frame in frames.window(current.frame_id, 1)] == [current.frame_id]


@pytest.mark.parametrize("period", [0.10, 0.20, 1 / 3])
def test_displayed_evidence_covers_operator_window_without_extending_age(period):
    cfg = Settings()
    cfg = replace(cfg, mobile=replace(cfg.mobile, max_frame_age_s=4, frame_poll_s=period))
    runtime = OperatorRuntime(cfg, SimpleNamespace(mode="synthetic"))
    store = runtime.camera_frames
    now = time.monotonic()
    pixels = np.zeros((32, 32, 3), dtype=np.uint8)
    for i in range(store.capacity + 2):
        receipt = now - (store.capacity + 1 - i) * period
        sample = CameraFrame(pixels, f"fixture:{i}", utc_now(), receipt, 0, True,
                             {"session_id": "fixture", "sequence": i})
        store.publish(*store.prepare(sample))
    assert store.jpeg("fixture:1") is None
    with pytest.raises(AssistantError) as err:
        store.frame("fixture:2", require_fresh=True)
    assert err.value.code == "STALE_FRAME"
    # This is the actual JPEG and source requested, not the newest one.
    previous, jpeg = store.frame("fixture:3", require_fresh=True)
    assert previous.frame_id == "fixture:3" and jpeg
    assert store.latest is not previous
