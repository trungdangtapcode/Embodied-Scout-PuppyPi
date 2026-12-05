"""Real local persistence/transport tests with authored pixels; no model or hardware."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import io
import json
from threading import Event
import time

from fastapi.testclient import TestClient
from PIL import Image
from PIL.JpegImagePlugin import JpegImageFile
import pytest

from teach_and_find.config import Settings
from teach_and_find.mobile.api import create_app
from teach_and_find.mobile.media.recordings import Recordings
from teach_and_find.mobile.media.observer import PhoneObserver
from teach_and_find.mobile.runtime import OperatorRuntime
from teach_and_find.mobile.sessions import Sessions
from teach_and_find.storage import AssistantError


def wait(check):
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.02)
    raise AssertionError("Condition timed out")


@pytest.fixture
def console(tmp_path):
    cfg = Settings()
    cfg = replace(
        cfg,
        assistant=replace(cfg.assistant, data_dir=str(tmp_path)),
        memory=replace(cfg.memory, enabled=True),
        mobile=replace(
            cfg.mobile, pairing_token="test-console", recording_period_s=0.03
        ),
    )
    app = create_app(cfg)
    with TestClient(app) as client:
        assert (
            client.post("/api/session", json={"token": "test-console"}).status_code
            == 200
        )
        wait(lambda: client.get("/api/state").json()["camera"]["fresh"])
        yield client, app, cfg


def test_capture_pins_exact_bytes_and_survives_restart(console):
    client, app, cfg = console
    state = client.get("/api/state").json()
    frame = state["camera"]["frame_id"]
    original = client.get("/api/frame.jpg", params={"id": frame}).content
    saved = client.post("/api/captures", json={"frame_id": frame}).json()
    assert client.get(f"/api/recordings/{saved['id']}/frames/0").content == original
    reopened = Recordings(cfg, app.state.runtime)
    detail = reopened.detail(saved["id"])
    assert detail["samples"][0]["frame_id"] == frame
    assert "challenge" not in detail["samples"][0]["status"]["control"]
    assert detail["samples"][0]["mode"] == "synthetic"
    assert (
        client.post("/api/captures", json={"frame_id": "no-such-frame"}).status_code
        == 409
    )
    assert (
        client.get(f"/api/recordings/{saved['id']}/export").headers["cache-control"]
        == "no-store"
    )


def test_recording_events_ownership_and_read_only_replay(console):
    client, app, _ = console
    recording = client.post("/api/recordings").json()["id"]
    assert client.post("/api/recordings").status_code == 422
    with pytest.raises(AssistantError, match="owner"):
        app.state.recordings.stop(recording, "other-owner")
    runtime = app.state.runtime
    state = runtime.status("operator")
    epoch = runtime.arm(
        "operator", state["control"]["challenge"], state["camera"]["frame_id"]
    )["epoch"]
    runtime.drive(
        "operator",
        {
            "epoch": epoch,
            "sequence": 1,
            "challenge": state["control"]["challenge"],
            "frame_id": state["camera"]["frame_id"],
            "forward": 0.2,
            "turn": 0.1,
        },
    )
    runtime.stop()
    assert client.post(f"/api/recordings/{recording}/stop").status_code == 200
    wait(
        lambda: (
            client.get(f"/api/recordings/{recording}").json()["status"] == "completed"
        )
    )
    detail = client.get(f"/api/recordings/{recording}").json()
    events = [e for s in detail["samples"] for e in s.get("accepted_events", [])]
    assert any(e["kind"] == "command_accepted" and e["forward"] == 0.2 for e in events)
    assert any(e["kind"] == "stop_requested" for e in events)
    assert runtime.gate.owner is None
    assert client.get(f"/api/recordings/{recording}/export").status_code == 200
    assert runtime.gate.owner is None


def test_bounds_restart_and_full_disk_do_not_control_robot(tmp_path):
    cfg = Settings()
    cfg = replace(
        cfg,
        assistant=replace(cfg.assistant, data_dir=str(tmp_path)),
        mobile=replace(cfg.mobile, recording_max_bytes=100, recording_event_capacity=2),
    )
    runtime = OperatorRuntime(cfg)
    recorder = Recordings(cfg, runtime)
    ident = recorder.start("owner")["id"]
    for i in range(10):
        recorder.offer("sample", {"index": i})
    assert recorder.events.qsize() == 2
    assert recorder.active["dropped"] == 8
    with pytest.raises(AssistantError, match="full"):
        recorder._write(ident, 0, {"large": "x" * 200}, None)
    assert runtime.gate.owner is None
    restarted = Recordings(cfg, runtime)
    assert restarted.detail(ident)["status"] == "interrupted"


def test_duration_admission_and_deleted_capacity(console):
    client, app, cfg = console
    recorder = app.state.recordings
    recorder.cfg = replace(
        cfg.mobile, recording_max_seconds=0.12, recording_max_sessions=1
    )
    ident = client.post("/api/recordings").json()["id"]
    wait(lambda: recorder.detail(ident)["status"] == "completed")
    assert recorder.detail(ident)["reason"] == "duration_limit"
    assert client.post("/api/recordings").status_code == 422
    assert client.delete(f"/api/recordings/{ident}").status_code == 200
    assert client.post("/api/recordings").status_code == 201


def test_snapshot_to_memory_preserves_source_after_frame_eviction(console):
    client, app, _ = console
    frame = client.get("/api/state").json()["camera"]["frame_id"]
    capture = client.post("/api/captures", json={"frame_id": frame}).json()
    view = client.post(
        "/api/memory/views",
        json={"region_name": "Authored room", "viewpoint_name": "Frozen camera"},
    ).json()
    episode = client.post(
        "/api/memory/episodes", json={"name": "Capture transfer"}
    ).json()
    wait(lambda: client.get("/api/frame.jpg", params={"id": frame}).status_code == 409)
    result = client.post(
        "/api/memory/captures",
        json={
            "frame_id": frame,
            "snapshot_id": capture["id"],
            "view_id": view["id"],
            "episode_id": episode["id"],
            "request_key": "frozen-capture",
        },
    )
    assert result.status_code == 202, result.text
    overview = client.get("/api/memory").json()
    source = next(c for c in overview["captures"] if c["episode_id"] == episode["id"])
    assert source["captured_at"] == capture["captured_at"]
    assert source["provenance"]["snapshot_id"] == capture["id"]
    assert result.json()["result"] is None  # No worker means no invented answer.


def jpeg():
    out = io.BytesIO()
    Image.new("RGB", (64, 48), (40, 80, 120)).save(out, format="JPEG")
    return out.getvalue()


def test_external_camera_identity_expiry_and_no_motion(console):
    client, app, _ = console
    started = client.post("/api/observer").json()
    ident = started["session"]["id"]
    result = client.put(
        f"/api/observer/{ident}/frames/1?captured_ms=1000",
        content=jpeg(),
        headers={"Content-Type": "image/jpeg"},
    )
    assert result.status_code == 200, result.text
    data = result.json()
    assert data["source_age_s"] is None
    assert data["capture_clock_uncertainty_s"] is None
    assert client.get(f"/api/observer/{ident}/frames/1").content == jpeg()
    assert (
        client.put(
            f"/api/observer/{ident}/frames/1?captured_ms=1001", content=jpeg()
        ).status_code
        == 422
    )
    assert (
        client.put(
            f"/api/observer/{ident}/frames/2?captured_ms=1001", content=b"not-an-image"
        ).status_code
        == 422
    )
    assert app.state.runtime.gate.owner is None
    app.state.observer.session["received_monotonic"] -= 10
    assert not client.get("/api/observer").json()["available"]
    assert client.get(f"/api/observer/{ident}/frames/1").status_code == 404
    assert (
        client.put(
            f"/api/observer/{ident}/frames/3?captured_ms=1002", content=jpeg()
        ).status_code
        == 422
    )
    second = client.post("/api/observer").json()["session"]["id"]
    assert second != ident
    assert (
        client.put(
            f"/api/observer/{ident}/frames/4?captured_ms=1003", content=jpeg()
        ).status_code
        == 422
    )


def test_external_camera_rejects_foreign_owner_and_overload():
    cfg = Settings()
    sessions = Sessions(cfg)
    owner = sessions.pair(sessions.token, "phone")
    other = sessions.pair(sessions.token, "viewer")
    observer = PhoneObserver(cfg, sessions.valid)
    ident = observer.start(owner)["session"]["id"]
    with pytest.raises(AssistantError, match="owned"):
        observer.receive(ident, other, 1, 1000, jpeg())
    observer.upload.acquire()
    try:
        with pytest.raises(AssistantError, match="at a time"):
            observer.receive(ident, owner, 1, 1000, jpeg())
    finally:
        observer.upload.release()
    with pytest.raises(AssistantError, match="byte limit"):
        observer.receive(
            ident, owner, 1, 1000, b"x" * (cfg.mobile.observer_max_bytes + 1)
        )


def test_in_flight_phone_jpeg_cannot_restore_a_revoked_publication(monkeypatch):
    cfg = Settings()
    sessions = Sessions(cfg)
    owner = sessions.pair(sessions.token, "phone")
    observer = PhoneObserver(cfg, sessions.valid)
    ident = observer.start(owner)["session"]["id"]
    observer.receive(ident, owner, 0, 1000, jpeg())
    entered, release = Event(), Event()
    verify = JpegImageFile.verify

    def pause_verification(image):
        entered.set()
        assert release.wait(3)
        return verify(image)

    monkeypatch.setattr(JpegImageFile, "verify", pause_verification)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(observer.receive, ident, owner, 1, 1001, jpeg())
        try:
            assert entered.wait(3)
            sessions.revoke(owner)
        finally:
            release.set()
        with pytest.raises(AssistantError, match="owned"):
            pending.result(timeout=3)

    assert observer.jpeg is None
    with pytest.raises(AssistantError, match="expired or was replaced"):
        observer.image(ident, 0)
    with pytest.raises(AssistantError, match="Pair this device again"):
        observer.start(owner)
    new_owner = sessions.pair(sessions.token, "phone")
    assert observer.start(new_owner)["session"]["id"] != ident


def test_slow_failed_recording_write_does_not_block_stop(console, monkeypatch):
    import threading

    _, app, _ = console
    recorder = app.state.recordings
    entered, release = threading.Event(), threading.Event()

    def broken_write(*args):
        entered.set()
        assert release.wait(3)
        raise OSError("Injected storage failure")

    monkeypatch.setattr(recorder, "_write", broken_write)
    ident = recorder.start("owner")["id"]
    try:
        assert entered.wait(2)
        start = time.monotonic()
        app.state.runtime.stop("test_stop_during_slow_recording")
        assert time.monotonic() - start < 0.2
        assert app.state.runtime.gate.owner is None
        for index in range(1000):
            recorder.offer("test_overload", {"index": index})
        assert recorder.events.qsize() <= recorder.cfg.recording_event_capacity
        assert recorder.active["dropped"] > 0
    finally:
        release.set()
    wait(lambda: recorder.active is None)
    assert recorder.detail(ident)["status"] == "failed"
    assert "Injected storage failure" in recorder.overview()["error"]
    assert app.state.runtime.gate.owner is None


def test_gazebo_observation_is_opt_in_and_never_enables_identity(tmp_path):
    from teach_and_find.sim.gazebo_device import GazeboRuntime

    cfg = Settings()
    cfg = replace(
        cfg,
        assistant=replace(cfg.assistant, data_dir=str(tmp_path)),
        memory=replace(cfg.memory, enabled=True),
    )
    with pytest.raises(ValueError, match="explicit experimental opt-in"):
        GazeboRuntime(cfg)
    cfg = replace(cfg, gazebo=replace(cfg.gazebo, observation_experiments=True))
    assert (
        GazeboRuntime(cfg).device.mode == "simulation"
    )  # Construction opens no relay.
    for feature in ("search", "vision"):
        invalid = replace(
            cfg, **{feature: replace(getattr(cfg, feature), enabled=True)}
        )
        with pytest.raises(ValueError, match="not qualified"):
            GazeboRuntime(invalid)
