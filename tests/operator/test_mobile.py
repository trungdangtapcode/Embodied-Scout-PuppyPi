"""Local browser API, evidence, ownership and stop regression tests; no robot."""

from dataclasses import replace
import io
import json
import sqlite3
import threading
import time
import zipfile

import cv2
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
import numpy as np
import pytest

from teach_and_find.camera import CameraFrame
from teach_and_find.config import Settings
from teach_and_find.library import utc_now
from teach_and_find.mobile.api import create_app
from teach_and_find.mobile.runtime import OperatorRuntime
from teach_and_find.storage import EvidenceStore, MIGRATIONS


def wait_until(predicate, timeout=3):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("Condition did not become true.")


def test_search_segment_releases_lease_but_stop_revokes_future_segments(client):
    from teach_and_find.errors import AssistantError

    _, runtime, device = client
    generation = runtime.motion_generation

    def arm():
        status = runtime.status("search-worker")
        runtime.arm(
            "search-worker",
            status["control"]["challenge"],
            status["camera"]["frame_id"],
            generation,
        )

    arm()
    acknowledgement = runtime.disarm_search_segment("search-worker")
    assert acknowledgement.wait(1)
    assert runtime.gate.owner is None
    assert runtime.motion_generation == generation
    assert device.commands and device.commands[-1].vx_cm_s == 0
    # Deliberately exceed the motion lease while the inference phase is idle.
    time.sleep(runtime.settings.mobile.command_lease_s + 0.1)
    arm()
    runtime.stop()
    with pytest.raises(AssistantError, match="revoked"):
        arm()
    assert runtime.gate.owner is None


class Device:
    mode = "synthetic"

    def __init__(self):
        self.commands = []
        self.closed = False
        self.fresh = True
        self.started = threading.Event()
        self.release = threading.Event()
        self.block_motion = False
        self.sequence = 0

    def read_frame(self):
        self.sequence += 1
        return CameraFrame(
            getattr(self, "frame_image", np.full((96, 128, 3), 120, np.uint8)),
            str(self.sequence),
            utc_now(),
            time.monotonic(),
            0 if self.fresh else 10,
            self.fresh,
            {"camera_id": "test", "sequence": self.sequence},
        )

    def send_command(self, command):
        if self.block_motion and command.vx_cm_s:
            self.started.set()
            assert self.release.wait(2)
        self.commands.append(command)

    def close(self):
        self.closed = True


@pytest.fixture
def configured(tmp_path):
    cfg = Settings()
    return replace(
        cfg,
        assistant=replace(cfg.assistant, data_dir=str(tmp_path)),
        mobile=replace(cfg.mobile, pairing_token="local-test-code", frame_poll_s=0.02),
    )


@pytest.fixture
def client(configured):
    device = Device()
    runtime = OperatorRuntime(configured, device)
    app = create_app(configured, runtime=runtime)
    with TestClient(app) as client:
        wait_until(lambda: runtime.connected)
        yield client, runtime, device
    assert device.closed
    assert all(not thread.is_alive() for thread in runtime.threads)


def pair(client):
    assert (
        client.post("/api/session", json={"token": "local-test-code"}).status_code
        == 200
    )


def test_latest_poll_does_not_reissue_or_retime_a_painted_frame(configured, tmp_path):
    static = tmp_path / "static"
    static.mkdir()
    script = b"window.operator = true;\n" * 100
    (static / "app.js").write_bytes(script)
    (static / "index.html").write_text("<html></html>")
    cfg = replace(configured, mobile=replace(configured.mobile, static_dir=str(static)))
    device = Device()
    frozen = device.read_frame()
    device.read_frame = lambda: frozen
    runtime = OperatorRuntime(cfg, device)
    with TestClient(create_app(cfg, runtime=runtime)) as browser:
        wait_until(lambda: runtime.connected)
        pair(browser)
        for encoding in ("gzip", "identity"):
            bundle = browser.get("/app.js", headers={"Accept-Encoding": encoding})
            assert bundle.content == script
            assert bundle.headers.get("Content-Encoding", "identity") == encoding
        url = "/api/frame.jpg"
        first = browser.get(url)
        assert first.status_code == 200 and "Content-Encoding" not in first.headers
        painted = first.headers["X-Frame-Id"]
        empty = browser.get(url, params={"after": painted})
        assert empty.status_code == 204 and not empty.content
        assert "X-Frame-Id" not in empty.headers and empty.headers["Cache-Control"] == "no-store"
        exact = browser.get(url, params={"id": painted, "after": painted})
        assert exact.status_code == 200 and exact.content == first.content
        assert exact.headers["X-Captured-At"] == first.headers["X-Captured-At"]
        # Two in-flight reads may arrive in either order. Only the same
        # exposure from the same viewer may be omitted.
        for earlier, later, reverse in [("a", "b", False), ("c", "d", True)]:
            requests = [{"X-Frame-Read": earlier * 32},
                        {"X-Frame-Read": later * 32, "X-Frame-Peer": earlier * 32}]
            if reverse:
                requests.reverse()
            assert browser.get(url, headers=requests[0]).content == first.content
            skip = browser.get(url, headers=requests[1])
            assert skip.status_code == 204 and skip.headers["X-Frame-Skip"] == "concurrent"
            assert not skip.content and "X-Captured-At" not in skip.headers
            assert browser.get(url, params={"id": painted}, headers=requests[1]).content == first.content
        assert browser.get(url, headers={"X-Frame-Read": "e" * 32}).content == first.content
        original_cookies = browser.cookies
        browser.cookies = {}
        pair(browser)
        assert browser.get(url, headers={"X-Frame-Read": "a" * 32}).content == first.content
        browser.cookies = original_cookies
        frozen = replace(frozen, frame_id="next", captured_at=utc_now(), received_monotonic=time.monotonic())
        wait_until(lambda: runtime.latest.frame_id != painted)
        newer = browser.get(url, params={"after": painted},
                            headers={"X-Frame-Read": "f" * 32, "X-Frame-Peer": "e" * 32})
        assert newer.status_code == 200 and newer.headers["X-Frame-Id"] != painted


def next_message(ws, kind, predicate=lambda message: True):
    for _ in range(100):
        result = ws.receive_json()
        if result["type"] == kind and predicate(result):
            return result
    raise AssertionError(f"Missing {kind}")


def test_host_admin_is_separate_and_reports_live_worker_state(configured, tmp_path):
    from teach_and_find.mobile.admin.api import create_admin_app
    from teach_and_find.inference.vision.service import VisionService

    cfg = replace(configured, vision=replace(configured.vision, enabled=True))
    with EvidenceStore(cfg.assistant.data_dir) as store:
        VisionService(store, cfg).worker_seen("test-worker")
    runtime = OperatorRuntime(cfg, Device())
    operator = create_app(cfg, runtime=runtime)
    admin = create_admin_app(cfg, operator.state.module_snapshot, tmp_path)
    with TestClient(operator) as browser, TestClient(admin, base_url="http://127.0.0.1") as host:
        pair(browser)
        assert browser.get("/api/modules").status_code == 404
        assert host.get("/api/modules").status_code == 401
        assert host.post("/api/session", json={"token": "local-test-code"}).status_code == 401
        assert host.post("/api/session", json={"token": admin.state.access_code},
                         headers={"Origin": "http://127.0.0.1:18081"}).status_code == 403
        assert host.post("/api/session", json={"token": admin.state.access_code}).status_code == 200
        assert host.post("/api/stop").status_code in (404, 405)
        wait_until(lambda: runtime.connected)
        result = host.get("/api/modules").json()
        rows = {row["id"]: row for row in result["modules"]}
        assert rows["camera"]["status"] == "ready"
        assert rows["vision"]["enabled"] and rows["vision"]["status"] == "ready"
        assert rows["vision"]["start"].endswith(" make vision-worker")
        assert rows["search"]["status"] == "blocked"
        assert rows["tracking"]["status"] == "off"
        assert not runtime.gate.challenges
        with EvidenceStore(cfg.assistant.data_dir) as store:
            VisionService(store, cfg).worker_seen("test-worker", "failed", "TEST_FAILURE")
        row = next(row for row in host.get("/api/modules").json()["modules"] if row["id"] == "vision")
        assert row["status"] == "fault" and row["error"] == "TEST_FAILURE"
        assert host.delete("/api/session").status_code == 200
        assert host.get("/api/modules").status_code == 401


def test_continuous_release_is_a_zero_barrier_before_the_next_command(configured):
    cfg = replace(configured, mobile=replace(configured.mobile, continuous_drive=True))
    device = Device()
    runtime = OperatorRuntime(cfg, device)
    with TestClient(create_app(cfg, runtime=runtime)) as browser:
        wait_until(lambda: runtime.connected)
        pair(browser)
        with browser.websocket_connect("/api/live", headers={"Origin": "http://testserver"}) as ws:
            status = next_message(ws, "status", lambda s: s["control"]["ready"])
            ws.send_json({"type": "arm", "challenge": status["control"]["challenge"],
                          "frame_id": status["camera"]["frame_id"]})
            epoch = next_message(ws, "armed")["epoch"]
            time.sleep(cfg.mobile.command_lease_s + 0.1)
            assert runtime.gate.owner is not None and device.commands == []
            device.block_motion = True

            def drive(sequence, forward):
                first_live_frame = int(runtime.latest.frame_id)
                status = next_message(ws, "status", lambda s: s["control"]["owned"]
                    and int(s["camera"]["frame_id"]) >= first_live_frame)
                ws.send_json({"type": "drive", "epoch": epoch, "sequence": sequence, "forward": forward,
                              "turn": 0, "challenge": status["control"]["challenge"],
                              "frame_id": status["camera"]["frame_id"]})

            drive(1, 1)
            assert device.started.wait(1)
            ws.send_json({"type": "release", "epoch": epoch, "sequence": 2})
            drive(3, -1)
            wait_until(lambda: runtime.gate.sequence == 3)
            device.release.set()
            wait_until(lambda: len(device.commands) >= 3)
            assert [command.vx_cm_s for command in device.commands[:3]] == [6, 0, -6]
            ws.send_json({"type": "release", "epoch": epoch, "sequence": 4})
            assert runtime.motion_stopped.wait(1)
            assert runtime.gate.owner is not None and device.commands[-1].vx_cm_s == 0
            ws.send_json({"type": "stop"})
            wait_until(lambda: runtime.gate.owner is None and runtime.motion_stopped.is_set())


def test_unknown_search_id_cannot_acquire_a_manual_lease(client):
    c, runtime, _ = client
    pair(c)
    with c.websocket_connect(
        "/api/live?search_id=missing-task", headers={"Origin": "http://testserver"}
    ) as ws:
        status = next_message(ws, "status")
        ws.send_json(
            {
                "type": "arm",
                "challenge": status["control"]["challenge"],
                "frame_id": status["camera"]["frame_id"],
            }
        )
        error = next_message(ws, "error")
        assert error["code"] == "SEARCH_NOT_RUNNING"
        assert runtime.gate.owner is None


def test_pairing_origin_and_evidence_lifecycle(client):
    c, runtime, _ = client
    assert c.get("/api/objects").status_code == 401
    assert c.post("/api/session", json={"token": "wrong"}).status_code == 401
    pair(c)
    assert (
        c.post("/api/stop", headers={"Origin": "https://elsewhere.example"}).status_code
        == 403
    )
    assert c.get("/api/state").headers["cache-control"] == "no-store"
    image = np.full((80, 80, 3), 210, np.uint8)
    image[20:60, 20:60] = [40, 100, 190]
    _, png = cv2.imencode(".png", image)
    result = c.post(
        "/api/objects",
        data={"name": "Tool case"},
        files={"files": ("crop.png", png.tobytes(), "image/png")},
    )
    assert result.status_code == 200, result.text
    obj = result.json()
    assert (
        c.post(
            "/api/objects",
            data={"name": "bad"},
            files={"files": ("bad.png", b"bad", "image/png")},
        ).status_code
        == 422
    )
    assert (
        c.get("/api/evidence/" + obj["references"][0]["image_sha"]).headers[
            "content-type"
        ]
        == "image/png"
    )
    frame = runtime.latest.frame_id
    result = c.post(
        "/api/observations",
        json={
            "object_id": obj["id"],
            "frame_id": frame,
            "station": "Station_A",
            "assertion": "present",
            "visibility": 1,
        },
    )
    assert result.status_code == 200, result.text
    assert result.json()["provenance"]["camera_id"] == "test"
    assert (
        c.get(f"/api/objects/{obj['id']}/history").json()["observations"][0]["id"]
        == result.json()["id"]
    )
    checklist = c.post(
        "/api/checklists",
        json={
            "name": "Readiness",
            "items": [{"object_id": obj["id"], "station": "Station_A"}],
        },
    ).json()
    report = c.post(f"/api/checklists/{checklist['id']}/inspect").json()
    assert report["summary"] == {"pass": 1, "fail": 0, "unknown": 0}
    archive = c.get(f"/api/reports/{report['id']}/download")
    with zipfile.ZipFile(io.BytesIO(archive.content)) as bundle:
        assert any(name.endswith(".html") for name in bundle.namelist())
        assert any(name.endswith(".png") for name in bundle.namelist())
    assert (
        c.patch(f"/api/objects/{obj['id']}", json={"name": "Renamed"}).json()["name"]
        == "Renamed"
    )
    assert c.delete(f"/api/objects/{obj['id']}").status_code == 200
    assert c.get("/api/objects").json() == []
    assert c.get(f"/api/objects/{obj['id']}/history").status_code == 200


def test_socket_ownership_disconnect_stale_frame_and_replay(client):
    c, runtime, device = client
    pair(c)
    with c.websocket_connect("/api/live") as ws:
        status = next_message(ws, "status")
        ws.send_json(
            {
                "type": "arm",
                "challenge": status["control"]["challenge"],
                "frame_id": status["camera"]["frame_id"],
            }
        )
        armed = next_message(ws, "armed")
        with c.websocket_connect("/api/live") as observer:
            other = next_message(observer, "status")
            observer.send_json(
                {
                    "type": "arm",
                    "challenge": other["control"]["challenge"],
                    "frame_id": other["camera"]["frame_id"],
                }
            )
            assert next_message(observer, "error")["code"] == "CONTROL_BUSY"
        assert runtime.gate.owner is not None
        status = next_message(ws, "status", lambda s: s["control"]["owned"])
        payload = {
            "type": "drive",
            "challenge": status["control"]["challenge"],
            "frame_id": status["camera"]["frame_id"],
            "epoch": armed["epoch"],
            "sequence": 1,
            "forward": 0.5,
            "turn": 0,
        }
        ws.send_json(payload)
        wait_until(lambda: any(cmd.vx_cm_s == 3 for cmd in device.commands))
        ws.send_json(payload)
        assert next_message(ws, "error")["code"] == "STALE_CONTROL"
        wait_until(lambda: device.commands[-1].vx_cm_s == 0)
        status = next_message(ws, "status", lambda s: not s["control"]["armed"])
        ws.send_json(
            {
                "type": "arm",
                "challenge": status["control"]["challenge"],
                "frame_id": status["camera"]["frame_id"],
            }
        )
        next_message(ws, "armed")
    wait_until(lambda: runtime.gate.owner is None)
    device.fresh = False
    wait_until(lambda: not runtime.status()["camera"]["fresh"])
    assert (
        c.post(
            "/api/observations",
            json={
                "object_id": "not-needed",
                "station": "A",
                "assertion": "present",
                "frame_id": runtime.latest.frame_id,
            },
        ).status_code
        == 409
    )


def test_stop_during_inflight_motion_still_sends_zero(configured):
    device = Device()
    device.block_motion = True
    runtime = OperatorRuntime(configured, device)
    runtime.start()
    try:
        wait_until(lambda: runtime.connected)
        status = runtime.status()
        armed = runtime.arm(
            "alice", status["control"]["challenge"], status["camera"]["frame_id"]
        )
        runtime.drive(
            "alice",
            {
                "epoch": armed["epoch"],
                "sequence": 1,
                "challenge": status["control"]["challenge"],
                "frame_id": status["camera"]["frame_id"],
                "forward": 1,
                "turn": 0,
            },
        )
        assert device.started.wait(1)
        runtime.stop()
        device.release.set()
        wait_until(
            lambda: len(device.commands) >= 2 and device.commands[-1].vx_cm_s == 0
        )
    finally:
        device.release.set()
        runtime.close()


def test_monitor_only_never_opens_command_path(configured):
    device = Device()
    device.mode = "physical"
    runtime = OperatorRuntime(configured, device)
    runtime.start()
    try:
        wait_until(lambda: runtime.connected)
        assert not runtime.status()["control"]["enabled"]
        runtime.stop()
    finally:
        runtime.close()
    assert device.commands == []


def test_schema_v2_migration_preserves_old_evidence(tmp_path):
    db = sqlite3.connect(tmp_path / "assistant.sqlite3")
    for migration in MIGRATIONS[:2]:
        for statement in migration:
            db.execute(statement)
    db.execute(
        "INSERT INTO objects VALUES ('obj','box','box','baseline',1,'now','now',NULL)"
    )
    db.execute(
        "INSERT INTO observations VALUES ('obs','obj','A','present','then','now','sha',1,1,'operator','physical')"
    )
    db.execute("PRAGMA user_version=2")
    db.commit()
    db.close()
    with EvidenceStore(tmp_path) as store:
        row = dict(store.db.execute("SELECT * FROM observations").fetchone())
        assert row["image_sha"] == "sha" and row["captured_at"] == "then"
        assert json.loads(row["provenance_json"]) == {}
        assert store.db.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS)


def test_synthetic_seed_is_explicit_and_not_repeatable(client):
    c, _, _ = client
    pair(c)
    assert c.get("/api/objects").json() == []
    result = c.post("/api/demo")
    assert result.status_code == 200, result.text
    assert result.json()["report"]["summary"] == {"pass": 1, "fail": 1, "unknown": 1}
    assert c.post("/api/demo").status_code == 409


def test_expired_session_revokes_armed_socket(client):
    c, runtime, _ = client
    pair(c)
    with c.websocket_connect("/api/live") as ws:
        status = next_message(ws, "status")
        ws.send_json(
            {
                "type": "arm",
                "challenge": status["control"]["challenge"],
                "frame_id": status["camera"]["frame_id"],
            }
        )
        next_message(ws, "armed")
        with c.app.state.sessions.lock:
            c.app.state.sessions.sessions.clear()
        with pytest.raises(WebSocketDisconnect):
            for _ in range(10):
                ws.receive_json()
    wait_until(lambda: runtime.gate.owner is None)
    assert c.get("/api/objects").status_code == 401


def test_invalid_socket_contract_disarms_owner(client):
    c, runtime, _ = client
    pair(c)
    with c.websocket_connect("/api/live") as ws:
        status = next_message(ws, "status")
        ws.send_json(
            {
                "type": "arm",
                "challenge": status["control"]["challenge"],
                "frame_id": status["camera"]["frame_id"],
            }
        )
        next_message(ws, "armed")
        ws.send_json({"type": "drive", "arbitrary_code": "never executed"})
        assert next_message(ws, "error")["code"] == "INVALID_MESSAGE"
        assert runtime.gate.owner is None


def test_room_analysis_confirmation_and_persistent_answer_api(client):
    c, runtime, device = client
    assert c.get("/api/room").status_code == 401
    pair(c)
    assert (
        c.post(
            "/api/room/queries", json={"kind": "invented", "object_id": "none"}
        ).status_code
        == 422
    )
    frame = np.full((180, 240, 3), 225, np.uint8)
    frame[60:140, 90:150] = (40, 80, 200)
    frame[80:120, 110:120] = (230, 230, 230)
    device.frame_image = frame
    wait_until(lambda: runtime.latest.image.shape == frame.shape)
    _, png = cv2.imencode(".png", frame[57:143, 87:153])
    obj = c.post(
        "/api/objects",
        data={"name": "Room API case"},
        files=[("files", ("case.png", png.tobytes(), "image/png"))],
    ).json()
    result = c.post("/api/room/analyses", json={"frame_id": runtime.latest.frame_id})
    assert result.status_code == 200, result.text
    analysis = result.json()
    assert analysis["candidates"]
    assert c.get("/api/room").json()["timeline"] == []
    payload = {"proposal_index": 0, "object_id": obj["id"], "station": "Desk"}
    route = f"/api/room/analyses/{analysis['id']}/confirm"
    first = c.post(route, json=payload)
    assert first.status_code == 200, first.text
    assert c.post(route, json=payload).json()["id"] == first.json()["id"]
    assert c.post(route, json={**payload, "station": "Other"}).status_code == 409
    answer = c.post(
        "/api/room/queries", json={"kind": "last_seen", "object_id": obj["id"]}
    )
    assert answer.status_code == 200
    assert answer.json()["status"] == "supported"
    memory = c.get("/api/room")
    assert memory.headers["cache-control"] == "no-store"
    assert memory.json()["regions"] == ["Desk"]
    assert memory.json()["recent_queries"][0]["id"] == answer.json()["id"]
    assert len(memory.json()["timeline"]) == 1
    assert (
        c.get(f"/api/room/analyses/{analysis['id']}").json()["frame_id"]
        == analysis["frame_id"]
    )
    device.fresh = False
    wait_until(lambda: runtime.latest and not runtime.latest.freshness_verified)
    assert (
        c.post(
            "/api/room/analyses", json={"frame_id": runtime.latest.frame_id}
        ).status_code
        == 409
    )


def test_search_prevents_manual_takeover_and_global_stop_cancels(configured):
    from teach_and_find.library import build_library
    from teach_and_find.search.service import SearchService

    cfg = replace(
        configured,
        mobile=replace(configured.mobile, robot_mode="search-sim"),
        search=replace(configured.search, enabled=True),
        vision=replace(configured.vision, enabled=True),
    )
    # Explicit transport fixture, not model/navigation acceptance evidence.
    device = Device()
    runtime = OperatorRuntime(cfg, device)
    with EvidenceStore(cfg.assistant.data_dir) as store:
        obj = build_library(store, cfg).teach(
            "two view fixture", [np.full((32, 32, 3), v, np.uint8) for v in (90, 180)]
        )
        SearchService(store, cfg).seen()
    with TestClient(create_app(cfg, runtime=runtime)) as client:
        pair(client)
        wait_until(lambda: runtime.connected)
        response = client.post(
            "/api/search", json={"object_id": obj["id"], "request_key": "one"}
        )
        assert response.status_code == 202
        identifier = response.json()["id"]
        assert "owner" not in response.json()
        with client.websocket_connect("/api/live") as socket:
            status = socket.receive_json()
            socket.send_json(
                {
                    "type": "arm",
                    "challenge": status["control"]["challenge"],
                    "frame_id": status["camera"]["frame_id"],
                }
            )
            rejected = socket.receive_json()
            assert rejected["type"] == "error" and rejected["code"] == "SEARCH_BUSY"
        with EvidenceStore(cfg.assistant.data_dir) as store:
            assert SearchService(store, cfg).claim()["id"] == identifier
        with client.websocket_connect(f"/api/live?search_id={identifier}") as socket:
            status = socket.receive_json()
            socket.send_json(
                {
                    "type": "arm",
                    "challenge": status["control"]["challenge"],
                    "frame_id": status["camera"]["frame_id"],
                }
            )
            assert socket.receive_json()["type"] == "armed"
            assert client.post("/api/stop").status_code == 200
            assert runtime.gate.owner is None
            assert runtime.gate.command.vx_cm_s == 0
            run = client.get("/api/search").json()["runs"][0]
            assert run["status"] == "cancelled" and run["result"] is None
        with EvidenceStore(cfg.assistant.data_dir) as store:
            service = SearchService(store, cfg)
            with pytest.raises(Exception, match="no longer running"):
                service.finish(identifier, {"verdict": "confirmed"})
            assert service.overview()["sightings"] == []


def test_explicit_stop_sends_zero_even_without_previous_motion(configured):
    cfg = configured
    device = Device()
    zero_started, zero_release = threading.Event(), threading.Event()
    def send(command):
        assert not command.vx_cm_s and not command.yaw_rate_rad_s
        zero_started.set()
        assert zero_release.wait(2)
        device.commands.append(command)
    device.send_command = send
    runtime = OperatorRuntime(cfg, device)
    runtime.start()
    try:
        runtime.stop()
        assert zero_started.wait(1)
        assert not runtime.motion_stopped.is_set()
        zero_release.set()
        wait_until(runtime.motion_stopped.is_set)
        assert runtime.last_ack_at is not None
        assert runtime.gate.owner is None
    finally:
        zero_release.set()
        runtime.close()


def test_transport_ack_is_correlated_to_the_snapshotted_command(client):
    _, runtime, device = client
    old_started, old_release = threading.Event(), threading.Event()
    new_started, new_release = threading.Event(), threading.Event()

    def send(command):
        if command.vx_cm_s > 0:
            old_started.set()
            assert old_release.wait(2)
        elif command.vx_cm_s < 0:
            new_started.set()
            assert new_release.wait(2)
        device.commands.append(command)

    device.send_command = send
    status = runtime.status("probe")
    epoch = runtime.arm("probe", status["control"]["challenge"], status["camera"]["frame_id"])["epoch"]

    def drive(intent, seq, forward):
        status = runtime.status("probe")
        runtime.drive("probe", {"epoch": epoch, "sequence": seq, "intent_id": intent,
                               "challenge": status["control"]["challenge"],
                               "frame_id": status["camera"]["frame_id"], "forward": forward, "turn": 0})

    try:
        drive("old", 1, .5)
        assert old_started.wait(1)
        drive("new", 2, -.5)
        old_release.set()
        assert new_started.wait(1)
        trace = runtime.status("probe")["control"]["trace"]
        assert trace["intent_id"] == "new" and trace["last_ack_sequence"] is None
        new_release.set()
        wait_until(lambda: runtime.status("probe")["control"]["trace"]["last_ack_sequence"] == 2)
    finally:
        old_release.set()
        new_release.set()
        runtime.stop()


def test_commissioning_limit_revokes_held_input_after_acknowledged_zero(client):
    from teach_and_find.errors import AssistantError, CommissioningBurstEnded

    _, runtime, device = client

    def send(command):
        device.commands.append(command)
        if command.vx_cm_s:
            raise CommissioningBurstEnded()

    device.send_command = send
    status = runtime.status("probe")
    epoch = runtime.arm("probe", status["control"]["challenge"], status["camera"]["frame_id"])["epoch"]
    request = {"epoch": epoch, "sequence": 1, "intent_id": "held",
               "challenge": status["control"]["challenge"], "frame_id": status["camera"]["frame_id"],
               "forward": .5, "turn": 0}
    runtime.drive("probe", request)
    wait_until(lambda: runtime.status("probe")["control"]["reason"] == "commissioning_burst_ended")
    state = runtime.status("probe")["control"]
    assert state["stop_acknowledged"] and state["ready"] and not state["armed"]
    assert state["trace"]["last_ack_sequence"] is None
    with pytest.raises(AssistantError, match="Arm a new"):
        runtime.drive("probe", {**request, "sequence": 2})
    runtime.stop()
    assert runtime.motion_stopped.wait(1)
    assert device.commands[-1].vx_cm_s == 0


def test_expiry_inside_drive_preserves_cause_and_revokes_search_authority(client):
    _, runtime, _ = client
    with runtime.lock:
        state = runtime.status("probe")
        epoch = runtime.arm("probe", state["control"]["challenge"], state["camera"]["frame_id"])["epoch"]
        previous_generation = runtime.motion_generation
        runtime.gate.expires_at = time.monotonic() - 1
        with pytest.raises(Exception, match="Arm a new"):
            runtime.drive("probe", {"epoch": epoch, "sequence": 1, "intent_id": "expired-intent",
                                   "challenge": state["control"]["challenge"],
                                   "frame_id": state["camera"]["frame_id"], "forward": .5, "turn": 0})
        assert runtime.control_trace.rejections[-1]["control_reason"] == "command_expired"
        assert runtime.motion_generation != previous_generation
        assert any(e["kind"] == "control_stopped" and e["message"] == "command_expired" for e in runtime.events)


def test_slow_console_coalesces_snapshots_without_renewing_a_lease(client):
    browser, runtime, _ = client
    pair(browser)
    with browser.websocket_connect("/api/live") as ws:
        first = next_message(ws, "status")
        assert "sequence" in first["camera"]["provenance"]
        assert first["status_rtt_ms"] is None
        ws.send_json({"type": "status_seen", "status_seq": first["status_seq"]})
        status = next_message(ws, "status", lambda item: "sequence" not in item["camera"]["provenance"])
        assert status["status_rtt_ms"] > 0
        ws.send_json({"type": "arm", "challenge": status["control"]["challenge"],
                      "frame_id": status["camera"]["frame_id"]})
        ack = next_message(ws, "armed")
        assert ack["lease_s"] > 0
        deadline = runtime.gate.expires_at
        for _ in range(3):
            status = next_message(ws, "status")
            ws.send_json({"type": "status_seen", "status_seq": status["status_seq"]})
            assert runtime.gate.expires_at == deadline
        # Fill the bounded window. Neither an old receipt nor a number
        # from the future can create a lease or make a queued state fresh.
        full = [next_message(ws, "status") for _ in range(3)]
        ws.send_json({"type": "status_seen", "status_seq": first["status_seq"]})
        ws.send_json({"type": "status_seen", "status_seq": full[-1]["status_seq"] + 20})
        wait_until(lambda: runtime.gate.owner is None)
        assert runtime.gate.reason == "command_expired"
        ws.send_json({"type": "status_seen", "status_seq": full[-1]["status_seq"]})
        current = next_message(ws, "status")
        assert current["control"]["armed"] is False
        assert current["camera"]["frame_id"] != full[-1]["camera"]["frame_id"]
        assert "sequence" in browser.get("/api/state").json()["camera"]["provenance"]
