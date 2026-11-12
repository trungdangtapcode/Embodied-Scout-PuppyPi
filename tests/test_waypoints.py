"""Software-only snapshot lifecycle/transport tests; no learned model or GPU."""

from dataclasses import replace
import json
import importlib.util
import ast
from pathlib import Path
from types import SimpleNamespace
import threading
import time

from fastapi.testclient import TestClient
import numpy as np
import pytest

from teach_and_find.camera import CameraFrame
from teach_and_find.config import Settings, WaypointSettings
from teach_and_find.errors import AssistantError
from teach_and_find.mobile.api import create_app
from teach_and_find.waypoints import (
    MiniCPMHTTP,
    MODEL_REVISION,
    PROFILE,
    SOURCE_REVISION,
    WaypointProbes,
    validate_prediction,
)


def prediction(query):
    # Explicit protocol fixture, never a result produced by a learned model.
    points = [[0.1 * i, 0.0, 0.0] for i in range(8)]
    return {
        "instruction": query,
        "trajectory": points,
        "waypoints": points,
        "base_velocity": [0.1, 0, 0],
    }


class Transport:
    def __init__(self):
        self.started, self.release = threading.Event(), threading.Event()
        self.calls = []
        self.failure = None

    def infer(self, jpeg, query):
        self.calls.append((jpeg, query))
        self.started.set()
        assert self.release.wait(3), "Test failed to release injected transport"
        if self.failure:
            raise self.failure
        return prediction(query)


def fixture_service(retained=8):
    frame = CameraFrame(
        np.zeros((2, 2, 3), dtype=np.uint8),
        "camera:1",
        "2026-11-11T00:00:00Z",
        time.monotonic(),
        0,
        True,
        {"camera_id": "software-fixture"},
    )
    runtime = SimpleNamespace(
        lock=threading.RLock(),
        motion_generation="generation-a",
        gate=SimpleNamespace(owner=None),
        device=SimpleNamespace(mode="synthetic"),
        frame=lambda fid, require_fresh: (frame, b"immutable-jpeg-fixture"),
    )
    transport = Transport()
    return (
        WaypointProbes(
            WaypointSettings(enabled=True, retained_jobs=retained), runtime, transport
        ),
        runtime,
        transport,
    )


def finished(service):
    end = time.monotonic() + 3
    while service.busy and time.monotonic() < end:
        time.sleep(0.005)
    assert not service.busy


def test_single_slot_no_queue_exact_source_idempotency_and_owner():
    service, runtime, transport = fixture_service()
    try:
        one = service.submit("a", "camera:1", "Follow A", "one")
        assert transport.started.wait(1)
        again = service.submit("a", "camera:1", "Follow A", "one")
        assert again["id"] == one["id"]
        with pytest.raises(AssistantError, match="already in flight"):
            service.submit("b", "camera:2", "Follow B", "two")
        with pytest.raises(AssistantError, match="different"):
            service.submit("a", "camera:1", "Follow B", "one")
        with pytest.raises(AssistantError, match="not found"):
            service.image("b", one["id"])
        assert service.overview("b")["latest"] is None
        transport.release.set()
        finished(service)
        actual = service.overview("a")["latest"]
        assert actual["status"] == "completed"
        assert actual["result"] == prediction("Follow A")
        assert actual["frame_id"] == "camera:1"
        assert actual["source_provenance"]["camera_id"] == "software-fixture"
        assert service.image("a", one["id"]) == b"immutable-jpeg-fixture"
        assert len(transport.calls) == 1

        def evicted_frame(*_args, **_kwargs):
            raise AssistantError(
                "FRAME_UNAVAILABLE", "Source no longer in the live ring"
            )

        runtime.frame = evicted_frame
        assert service.submit("a", "camera:1", "Follow A", "one")["id"] == one["id"]
        assert len(transport.calls) == 1
        assert service.overview("a")["dam_enabled"] is False
        assert runtime.gate.owner is None
    finally:
        transport.release.set()
        service.close()


@pytest.mark.parametrize("termination", ["cancel", "stop", "close"])
def test_late_result_never_publishes_after_cancel_stop_or_close(termination):
    service, runtime, transport = fixture_service()
    job = service.submit("a", "camera:1", "Follow A", "one")
    assert transport.started.wait(1)
    if termination == "cancel":
        service.cancel("a", job["id"])
        assert service.busy  # Native work was not magically interrupted.
    elif termination == "stop":
        runtime.motion_generation = "generation-stopped"
    else:
        service.close()
    transport.release.set()
    finished(service)
    latest = service.overview("a")["latest"]
    assert latest["status"] == "cancelled" and latest["result"] is None
    service.close()


def test_transport_timeout_latches_fault_without_resubmission():
    service, _, transport = fixture_service()
    transport.failure = AssistantError(
        "WAYPOINT_TRANSPORT_FAILED", "Restart the worker and host."
    )
    transport.release.set()
    service.submit("a", "camera:1", "Follow A", "one")
    finished(service)
    assert service.overview("a")["latest"]["result"] is None
    assert service.overview("a")["fault"]["code"] == "WAYPOINT_TRANSPORT_FAILED"
    with pytest.raises(AssistantError, match="Restart"):
        service.submit("a", "camera:1", "Follow A", "two")
    assert len(transport.calls) == 1
    service.close()


def test_absolute_publication_deadline_does_not_free_a_still_running_slot():
    service, _, transport = fixture_service()
    service.settings = replace(service.settings, request_timeout_s=0.05)
    service.submit("a", "camera:1", "Follow A", "one")
    assert transport.started.wait(1)
    deadline = time.monotonic() + 1
    while not service.fault and time.monotonic() < deadline:
        time.sleep(0.005)
    assert service.fault["code"] == "WAYPOINT_DEADLINE_EXCEEDED"
    assert service.busy and service.overview("a")["latest"]["result"] is None
    transport.release.set()
    finished(service)
    assert service.overview("a")["latest"]["status"] == "failed"
    assert service.overview("a")["latest"]["result"] is None
    service.close()


def test_late_old_deadline_cannot_fault_a_new_probe():
    service, _, transport = fixture_service()
    transport.release.set()
    one = service.submit("a", "camera:1", "Follow A", "one")
    finished(service)
    transport.release.clear()
    service.submit("a", "camera:1", "Follow A", "two")
    service._deadline(service.jobs[one["id"]])
    assert service.fault is None and service.busy
    transport.release.set()
    finished(service)
    assert service.overview("a")["latest"]["status"] == "completed"
    service.close()


def test_bounded_history_and_refuse_armed_or_disabled_input():
    service, runtime, transport = fixture_service(retained=2)
    transport.release.set()
    runtime.gate.owner = "manual-controller"
    with pytest.raises(AssistantError, match="Disarm"):
        service.submit("a", "camera:1", "Follow A", "one")
    runtime.gate.owner = None
    first = None
    for i in range(3):
        job = service.submit("a", "camera:1", "Follow A", str(i))
        first = first or job["id"]
        finished(service)
    assert len(service.jobs) == 2
    with pytest.raises(AssistantError, match="not found"):
        service.image("a", first)
    assert all("frame" not in j for j in service.jobs.values())
    service.settings = replace(service.settings, enabled=False)
    with pytest.raises(AssistantError, match="disabled"):
        service.submit("a", "camera:1", "Follow A", "four")
    service.close()


@pytest.mark.parametrize(
    "mutate",
    [
        lambda p: p.update(instruction="different query"),
        lambda p: p["waypoints"][1].__setitem__(0, float("nan")),
        lambda p: p.update(base_velocity=[1, True, 0]),
        lambda p: p.update(waypoints=[[1, 2, 3]]),
        lambda p: p.update(trajectory=[[1, 2, 3]] * 8),
        lambda p: p.update(e2e_ms="250"),
        lambda p: p.update(vision_encode_ms=float("inf")),
        lambda p: p.update(policy_forward_ms=-1),
    ],
)
def test_malformed_or_nonfinite_model_result_never_accepted(mutate):
    value = prediction("Follow A")
    mutate(value)
    with pytest.raises(AssistantError):
        validate_prediction(value, "Follow A")


def test_original_route_payload_and_provenance_required():
    client = MiniCPMHTTP(WaypointSettings(enabled=True))
    calls = []

    def original_protocol_fixture(path, **kwargs):
        calls.append((path, kwargs))
        if path == "/puppypi/provenance":
            return {
                "ready": True,
                "profile": PROFILE,
                "source_revision": SOURCE_REVISION,
                "model_revision": MODEL_REVISION,
                "dam_enabled": False,
                "device": "cuda:0",
            }
        return prediction("Follow A")

    client._json = original_protocol_fixture
    assert client.infer(b"exact-input-bytes", "Follow A") == prediction("Follow A")
    assert calls[1][0] == "/eval_dual"
    payload = calls[1][1]["body"]
    assert (
        b"exact-input-bytes" in payload
        and b'"reset": true' in payload
        and b'"instruction": "Follow A"' in payload
    )
    assert b'name="image"' in payload
    client._json = lambda *a, **kw: {"ready": True}
    with pytest.raises(AssistantError, match="provenance"):
        client.infer(b"image", "Follow A")
    with pytest.raises(ValueError, match="loopback"):
        MiniCPMHTTP(WaypointSettings(worker_url="https://remote.example"))


def test_auth_api_missing_worker_is_explicit_and_dam_absent(tmp_path):
    cfg = Settings()
    cfg = replace(
        cfg,
        assistant=replace(cfg.assistant, data_dir=str(tmp_path)),
        mobile=replace(cfg.mobile, pairing_token="query-test"),
        waypoints=replace(
            cfg.waypoints,
            enabled=True,
            startup_file=str(tmp_path / "startup.json"),
            worker_url="http://127.0.0.1:1",
        ),
    )
    Path(cfg.waypoints.startup_file).write_text(
        json.dumps(
            {
                "utc": "fixture-time",
                "code": "WAYPOINT_GPU_CAPACITY",
                "message": "Recorded test fixture, not live GPU telemetry.",
            }
        )
    )
    app = create_app(cfg)
    with TestClient(app) as client:
        assert client.get("/api/waypoints").status_code == 401
        assert (
            client.post("/api/session", json={"token": "query-test"}).status_code == 200
        )
        state = client.get("/api/waypoints").json()
        assert (
            state["dam_enabled"] is False
            and state["motion_mode"] == "shadow_no_actuation"
        )
        health = client.get("/api/waypoints/backend").json()
        assert health["ready"] is False
        assert health["recorded_startup_attempt"]["utc"] == "fixture-time"
        deadline = time.monotonic() + 3
        while not app.state.runtime.latest and time.monotonic() < deadline:
            time.sleep(0.01)
        frame_id = app.state.runtime.latest.frame_id
        response = client.post(
            "/api/waypoints",
            json={
                "frame_id": frame_id,
                "instruction": "Follow A",
                "request_key": "explicit-input",
            },
        )
        assert response.status_code == 202
        finished(app.state.waypoints)
        job = client.get("/api/waypoints").json()["latest"]
        assert job["status"] == "failed" and job["result"] is None
        assert job["error"]["code"] == "WAYPOINT_TRANSPORT_FAILED"
        assert (
            client.get(f"/api/waypoints/{job['id']}/image").headers["content-type"]
            == "image/jpeg"
        )
        assert not app.state.runtime.gate.owner


def launcher_module():
    path = Path(__file__).resolve().parents[1] / "scripts/waypoint_model.py"
    spec = importlib.util.spec_from_file_location("waypoint_model_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_gpu_budget_is_an_explicit_admission_estimate_not_an_oom(tmp_path, monkeypatch):
    module = launcher_module()
    monkeypatch.setattr(module, "source", lambda _: tmp_path)
    monkeypatch.setattr(
        module,
        "capacity",
        lambda _: {"uuid": "fixture-gpu", "free_bytes": 2_970_615_808},
    )
    settings = WaypointSettings(startup_file=str(tmp_path / "startup.json"))
    assert module.run(settings) == 2
    attempt = json.loads(Path(settings.startup_file).read_text())
    assert attempt["code"] == "WAYPOINT_GPU_CAPACITY"
    assert attempt["budget_is_measured_peak"] is False and attempt["ready"] is False
    assert attempt["nominal_weight_bytes"] == 2_730_688_876
    assert attempt["runtime_reserve_bytes"] == 512 * 1024**2


def test_worker_launcher_terminates_only_its_owned_child_on_interrupt(
    tmp_path, monkeypatch
):
    module = launcher_module()
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "source", lambda _: tmp_path)
    monkeypatch.setattr(
        module, "capacity", lambda _: {"uuid": "fixture-gpu", "free_bytes": 8 * 1024**3}
    )
    python = tmp_path / ".venv-waypoints/bin/python"
    python.parent.mkdir(parents=True)
    python.write_text("explicit subprocess fixture, never executed")

    class OwnedChild:
        terminated = False

        def wait(self, timeout=None):
            if not self.terminated:
                raise KeyboardInterrupt
            assert timeout == 10
            return -15

        def poll(self):
            return -15 if self.terminated else None

        def terminate(self):
            self.terminated = True

    child = OwnedChild()

    def start(command, **kwargs):
        assert command[0] == str(python)
        assert kwargs["start_new_session"] is True
        assert kwargs["env"]["CUDA_VISIBLE_DEVICES"] == "fixture-gpu"
        return child

    monkeypatch.setattr(module.subprocess, "Popen", start)
    with pytest.raises(KeyboardInterrupt):
        module.run(WaypointSettings())
    assert child.terminated


def test_worker_snapshot_guard_bounds_original_prompt_cache_without_model_imports():
    path = Path(__file__).resolve().parents[1] / "scripts/waypoint_model.py"
    tree = ast.parse(path.read_text())
    guard = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "guard"
    )
    guard.decorator_list = []
    cache = {("old query",): "explicit cache fixture"}
    lock = threading.Lock()
    namespace = {
        "request": SimpleNamespace(
            path="/eval_dual",
            form={"json": json.dumps({"reset": True, "instruction": "Follow A"})},
            files={"image": object()},
        ),
        "admission": lock,
        "g": SimpleNamespace(),
        "json": json,
        "jsonify": lambda **kwargs: kwargs,
        "module": SimpleNamespace(
            agent=SimpleNamespace(
                _prompt_token_cache=cache,
                tokenizer=lambda *a, **k: {"input_ids": [1]},
                model=SimpleNamespace(config=SimpleNamespace(max_text_tokens=128)),
            )
        ),
    }
    exec(
        compile(ast.Module(body=[guard], type_ignores=[]), str(path), "exec"), namespace
    )
    try:
        assert namespace["guard"]() is None
        assert namespace["g"].waypoint_admitted and lock.locked()
        assert cache == {}
    finally:
        lock.release()
