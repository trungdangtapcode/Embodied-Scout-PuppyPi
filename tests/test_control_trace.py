"""Diagnostic correlation/bounds; fixtures do not establish real robot motion."""

from dataclasses import replace
import time
from types import SimpleNamespace

from fastapi.testclient import TestClient

from teach_and_find.config import Settings
from teach_and_find.control_trace import ControlTrace
from teach_and_find.mission import PuppyActionCommand
from teach_and_find.mobile.api import create_app
from robot_runtime.puppypi_sim.motion_observer import MotionObserver


def payload(intent, sequence):
    return {"epoch": "secret-authority", "sequence": sequence, "intent_id": intent}


def test_slow_old_ack_cannot_acknowledge_a_newer_command():
    cfg = Settings()
    ledger = ControlTrace(cfg.mobile)
    command = PuppyActionCommand.clamped(cfg.motion, vx_cm_s=2, description="gazebo_epoch:secret-authority")
    old = ledger.accept("owner", payload("held", 1), command)
    new = ledger.accept("owner", payload("held", 2), command)
    ledger.acknowledge(old)
    state = ledger.latest("owner")
    assert state["last_sequence"] == 2 and state["last_ack_sequence"] == 1
    ledger.accept("owner", payload("release", 3), PuppyActionCommand.clamped(cfg.motion))
    ledger.acknowledge(new)
    assert ledger.latest("owner")["last_ack_sequence"] is None
    assert ledger.latest("other-owner") is None
    assert "secret-authority" not in str(ledger.export())


def test_repeated_heartbeats_bounds_rejection_and_telemetry_never_authorize():
    cfg = Settings()
    ledger = ControlTrace(replace(cfg.mobile, control_trace_capacity=2, control_observation_capacity=2))
    command = PuppyActionCommand.clamped(cfg.motion)
    for index in range(100):
        ledger.accept("owner", payload("held", index), command)
    assert len(ledger.records) == 1
    assert ledger.latest("owner")["heartbeat_count"] == 100
    for index in range(10):
        ledger.report({"client_id": "fixture", "elapsed_ms": index})
        ledger.accept("owner", payload(str(index), index), command)
        ledger.reject("owner", payload(str(index), index), "STALE_CONTROL", "fixture error")
    assert len(ledger.records) == len(ledger.observations) == len(ledger.rejections) == 2
    assert ledger.observations_replaced == 8
    assert ledger.latest("owner")["rejected"]["code"] == "STALE_CONTROL"


def test_rearm_cannot_reuse_an_old_intent_ack_or_time_origin():
    cfg = Settings()
    ledger = ControlTrace(cfg.mobile)
    command = PuppyActionCommand.clamped(cfg.motion)
    old = ledger.accept("same-connection", {**payload("same-neutral-intent", 90), "epoch": "old-epoch"}, command)
    new = ledger.accept("same-connection", {**payload("same-neutral-intent", 1), "epoch": "new-epoch"}, command)
    ledger.acknowledge(old)
    assert ledger.latest("same-connection")["last_ack_sequence"] is None
    ledger.acknowledge(new)
    assert ledger.latest("same-connection")["last_ack_sequence"] == 1
    assert len(ledger.records) == 2
    assert "old-epoch" not in str(ledger.export())


def test_motion_observer_reports_original_world_values_and_unknown_stays_unknown():
    observer = MotionObserver("puppy")
    assert observer.snapshot() is None
    xyz = SimpleNamespace(x=1., y=2., z=.1)
    q = SimpleNamespace(w=1., x=0., y=0., z=0.)
    message = SimpleNamespace(name=["puppy"], pose=[SimpleNamespace(position=xyz, orientation=q)],
                              twist=[SimpleNamespace(linear=xyz, angular=xyz)])
    observer.update(message)
    value = observer.snapshot()
    assert value["pose"]["x_m"] == 1 and value["twist"]["vy_m_s"] == 2
    assert value["timestamp_basis"] == "callback_receipt_no_source_header"
    ledger = ControlTrace(Settings().mobile)
    origin = {**value, "fresh": True, "session_id": "world-one"}
    command = PuppyActionCommand.clamped(Settings().motion, vx_cm_s=2)
    ledger.accept("owner", payload("held", 1), command, origin)
    after = {**origin, "pose": {**origin["pose"], "x_m": 1.1}, "received_unix_ns": time.time_ns()+1}
    ledger.observe_motion({**after, "session_id": "other-world"})
    assert ledger.latest("owner")["measured_shift_cm"] is None
    ledger.observe_motion(after)
    assert abs(ledger.latest("owner")["measured_shift_cm"] - 10) < 1e-6
    assert ledger.latest("owner")["first_motion_threshold_ms"] is not None
    first = ledger.latest("owner")["first_motion_threshold_ms"]
    ledger.observe_motion(after)
    assert ledger.latest("owner")["first_motion_threshold_ms"] == first
    message.name = []
    observer.update(message)
    assert observer.snapshot() is None


def test_diagnostic_export_requires_authorization_and_does_not_arm(tmp_path):
    cfg = Settings()
    app = create_app(replace(cfg, assistant=replace(cfg.assistant, data_dir=str(tmp_path))))
    with TestClient(app) as client:
        assert client.get("/api/control-diagnostics").status_code == 401
        client.post("/api/session", json={"token": app.state.sessions.token}).raise_for_status()
        assert client.post("/api/control-observations", json={"forward": 1}).status_code == 422
        data = client.get("/api/control-diagnostics").json()
        assert data["traces"] == []
        assert app.state.runtime.gate.owner is None
