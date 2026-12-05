"""Regression for a guest paused inside the original velocity call."""

import importlib
from pathlib import Path
import threading
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("pause, expired", [(.12, False), (.45, True)])
def test_inflight_sample_is_timed_from_admission(monkeypatch, pause, expired):
    root = Path(__file__).resolve().parents[2]
    monkeypatch.syspath_prepend(str(root / "scripts"))
    monkeypatch.syspath_prepend(str(root / "robot_runtime" / "puppypi_sim"))
    guest = importlib.import_module("vendor_sdk_guest")
    clock = SimpleNamespace(now=10.0)
    monkeypatch.setattr(guest, "time", SimpleNamespace(
        monotonic=lambda: clock.now,
        time_ns=lambda: int(clock.now * 1_000_000_000),
    ))

    callbacks = []

    def delay_velocity(holder, velocity):
        callbacks.append(velocity.x)
        if velocity.x:
            clock.now += pause

    worker = guest.VendorController.__new__(guest.VendorController)
    worker.lock = threading.RLock()
    worker.moving = True
    worker.last_refresh = 9.99
    worker.last_source = "old-command"
    worker.fault = None
    worker.stop_count = 0
    worker.command_count = 1
    worker.max_forward_cm_s = 25.0
    worker.holder = object()
    worker.velocity = delay_velocity
    worker.snapshot = lambda timing, diagnostics: {"moving": worker.moving}
    request = {
        "version": 3, "op": "sample", "deadline_monotonic": 10.05,
        "active": True, "force_halt": False,
        "command": {"x_cm_s": 16.0, "yaw_rad_s": 0.0, "source_id": "new-command"},
    }

    if expired:
        with pytest.raises(RuntimeError, match="SDK_HEARTBEAT_EXPIRED"):
            worker.request(request)
        assert callbacks == [16.0, 0.0]
        assert worker.moving is False
        assert worker.fault == "SDK_HEARTBEAT_EXPIRED"
    else:
        assert worker.request(request) == {"moving": True}
        assert callbacks == [16.0]
        assert worker.fault is None
    assert worker.last_refresh == 10.0
