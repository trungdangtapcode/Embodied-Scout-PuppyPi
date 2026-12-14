"""Exercise saved budgets through Scout. Synthetic camera and scheduling fixtures only."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event
import time

from fastapi.testclient import TestClient
import pytest

from teach_and_find.config import Settings
from teach_and_find.errors import AssistantError
from teach_and_find.mobile.api import create_app


SETTINGS = "/api/exploration/settings"
FOLLOW = "/api/waypoints/follow"
STREAM = "/api/world-model/stream/start"


def wait_for(check, timeout=3):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = check()
        if result:
            return result
        time.sleep(0.01)
    raise AssertionError("Timed out waiting for Scout state transition")


def configure(client, *, seconds=60, stream_hz=4, **limits):
    current = client.get(SETTINGS).json()
    current["settings"]["vla"].update(limits)
    current["settings"]["exploration"]["max_duration_s"] = seconds
    current["settings"]["mapping"]["stream_hz"] = stream_hz
    body = {k: current[k] for k in ("schema_version", "revision", "settings")}
    saved = client.put(SETTINGS, json=body)
    assert saved.is_success, saved.text
    return saved.json()["revision"]


class DelayedTransport:
    """Block the first request to exercise a settings update during a run."""

    def __init__(self):
        self.release = Event()
        self.calls = []
        self.error = None

    def infer(self, jpeg, instruction):
        self.calls.append(time.monotonic())
        assert self.release.wait(5)
        if self.error:
            raise self.error
        return {"waypoints": [[0, 0, 0]] * 10, "stop": False}


@pytest.fixture
def scout(tmp_path):
    settings = Settings()
    app = create_app(
        replace(
            settings,
            assistant=replace(settings.assistant, data_dir=str(tmp_path)),
            mobile=replace(
                settings.mobile,
                robot_mode="mock",
                pairing_token="loop-test",
                command_lease_s=4,
                max_frame_age_s=4,
            ),
            telemetry=replace(settings.telemetry, enabled=False),
            waypoints=replace(settings.waypoints, enabled=True, actuation_enabled=True),
            world_model=replace(
                settings.world_model, enabled=True, default_agent_id="kit"
            ),
        )
    )
    transport = DelayedTransport()
    app.state.waypoints.transport = transport
    with TestClient(app) as client:
        assert client.post("/api/session", json={"token": "loop-test"}).is_success
        wait_for(lambda: client.get("/api/state").json()["control"]["ready"])
        try:
            yield client, transport
        finally:
            transport.release.set()


def start(client):
    result = client.post(FOLLOW, json={"instruction": "Scheduling fixture"})
    assert result.is_success, result.text
    return result.json()


def finished(client):
    wait_for(lambda: not client.get("/api/waypoints").json()["follow"]["active"])
    assert not client.get("/api/state").json()["control"]["armed"]
    return client.get("/api/waypoints").json()["follow"]


def test_follow_keeps_the_limits_from_start_and_caps_the_next_run(scout):
    client, transport = scout
    first = configure(client, max_loops=9, max_loops_per_target=3, inference_hz=5)
    assert start(client)["profile_revision"] == first
    wait_for(lambda: transport.calls)
    second = configure(client, max_loops=1, max_loops_per_target=6, inference_hz=2)
    transport.release.set()
    done = finished(client)
    assert done["profile_revision"] == first and done["loop_limit"] == 3
    assert done["reason"] == "vla_target_limit" and done["step"] == 3
    assert len(transport.calls) == 3
    gaps = [b - a for a, b in zip(transport.calls, transport.calls[1:])]
    assert min(gaps) >= 0.195, gaps

    wait_for(lambda: client.get("/api/state").json()["control"]["ready"])
    assert start(client)["profile_revision"] == second
    done = finished(client)
    assert done["reason"] == "vla_loop_limit" and done["step"] == 1
    assert len(transport.calls) == 4


def test_transport_failure_is_charged_once_without_automatic_retries(scout):
    client, transport = scout
    configure(client, max_retries=4, max_loops=10)
    transport.error = AssistantError("TEST_FAILURE", "Scheduling fixture")
    transport.release.set()
    start(client)
    done = finished(client)
    assert done["reason"] == "TEST_FAILURE"
    assert done["step"] == len(transport.calls) == 1


def test_late_response_cannot_publish_or_drive_after_the_deadline(scout):
    client, transport = scout
    configure(client, seconds=1, max_loops=3)
    start(client)
    wait_for(lambda: transport.calls)
    done = finished(client)
    assert done["reason"] == "vla_time_limit" and done["step"] == 1
    assert done["loop_limit"] == 2
    assert not transport.release.is_set()
    transport.release.set()
    client.post(FOLLOW + "/stop")
    status = client.get("/api/waypoints").json()
    assert status["latest"] is None and status["follow"]["reason"] == "vla_time_limit"
    assert len(transport.calls) == 1


def test_repeated_source_does_not_consume_the_budget_and_stop_interrupts_wait(
    scout, monkeypatch
):
    client, transport = scout
    runtime = client.app.state.runtime
    status = runtime.status
    frame_id = status()["camera"]["frame_id"]

    def repeated(*args, **kwargs):
        response = status(*args, **kwargs)
        response["camera"]["frame_id"] = frame_id
        return response

    monkeypatch.setattr(runtime, "status", repeated)
    configure(client, max_loops=4, inference_hz=10)
    transport.release.set()
    start(client)
    wait_for(lambda: transport.calls)
    time.sleep(0.37)
    assert len(transport.calls) == 1
    stopped = client.post(FOLLOW + "/stop").json()
    assert stopped["reason"] == "operator_stop" and stopped["step"] == 1
    assert not client.get("/api/state").json()["control"]["armed"]


def test_map_stream_captures_rate_only_on_start_or_resume(scout, monkeypatch):
    client, _ = scout
    receipts = []

    def worker(method, path, *args, **kwargs):
        if method == "GET" and path == "/health":
            return {"ready": True, "sessions": {"kit": {"state": "ACTIVE"}}}
        if method == "POST" and path == "/sessions/kit/frame":
            receipts.append(time.monotonic())
            return {"lost": True}
        raise AssertionError((method, path))

    monkeypatch.setattr(client.app.state.world_model.client, "request_json", worker)
    first = configure(client, stream_hz=4)
    initial = client.post(STREAM, json={"agent_id": "kit"})
    assert initial.is_success, initial.text
    assert initial.json()["local"]["profile_revision"] == first
    second = configure(client, stream_hz=10)
    active = client.post(STREAM, json={"agent_id": "kit"}).json()["local"]
    assert active["stream_hz"] == 4 and active["profile_revision"] == first
    wait_for(lambda: len(receipts) >= 3)
    assert receipts[2] - receipts[0] > 0.42
    assert client.post("/api/world-model/stream/stop").is_success
    resumed = client.post(STREAM, json={"agent_id": "kit"}).json()["local"]
    assert resumed["stream_hz"] == 10 and resumed["profile_revision"] == second


def test_stop_during_settings_read_cancels_start_without_acquiring_control(
    scout, monkeypatch
):
    client, transport = scout
    store = client.app.state.waypoints.profiles
    original_read = store.read
    pending, release = Event(), Event()

    def slow_read():
        pending.set()
        assert release.wait(3)
        return original_read()

    monkeypatch.setattr(store, "read", slow_read)
    with ThreadPoolExecutor(max_workers=1) as pool:
        requested = pool.submit(
            client.post, FOLLOW, json={"instruction": "Scheduling fixture"}
        )
        try:
            assert pending.wait(2)
            assert client.post(FOLLOW + "/stop").is_success
        finally:
            release.set()
        response = requested.result(timeout=3)
    assert not response.is_success
    assert response.json()["error"]["code"] == "WAYPOINT_CONTEXT_CHANGED"
    assert transport.calls == []
    assert not client.get("/api/state").json()["control"]["armed"]


def test_unreadable_saved_budget_does_not_start_follow_or_mapping(scout):
    client, transport = scout
    store = client.app.state.waypoints.profiles
    configure(client, max_loops=2)
    store.path.write_bytes(b"invalid store for this test")
    for url, body in [
        (FOLLOW, {"instruction": "Scheduling fixture"}),
        (STREAM, {"agent_id": "kit"}),
    ]:
        response = client.post(url, json=body)
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "EXPLORATION_STORAGE"
    assert not transport.calls
    assert not client.get("/api/state").json()["control"]["armed"]
