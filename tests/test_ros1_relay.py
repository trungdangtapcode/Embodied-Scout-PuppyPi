"""ROS 1 publication contract tests; no ROS installation or robot access."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest


@pytest.fixture
def controller_module(monkeypatch):
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location("ros1_relay_test", scripts / "puppypi_ros1_relay.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Publisher:
    def __init__(self):
        self.messages = []
        self.connections = 1

    def publish(self, message):
        self.messages.append(vars(message))

    def get_num_connections(self):
        return self.connections


def payload(x=1., yaw=0.):
    return {"velocity_topic": "/puppy_control/velocity",
            "velocity_fields": {"x": x, "y": 0., "yaw_rate": yaw},
            "pose_topic": "/puppy_control/pose",
            "pose_fields": {"roll": 0., "pitch": 0., "yaw": 0.,
                "height": -10., "x_shift": -.5, "stance_x": 0.,
                "stance_y": 0., "run_time": 250}, "gait_fields": None}


def setup(module, **kwargs):
    pubs = [Publisher() for _ in range(3)]
    obj = module.Ros1Controller(SimpleNamespace, SimpleNamespace, *pubs, **kwargs)
    return obj, pubs


def test_zero_is_independent_of_pose_motion_permission_and_peer(controller_module):
    control, pubs = setup(controller_module)
    for pub in pubs:
        pub.connections = 0
    request = payload(0.)
    del request["pose_fields"]
    control.apply(request)
    assert pubs[0].messages == pubs[1].messages == [{"x": 0., "y": 0., "yaw_rate": 0.}]
    assert not pubs[2].messages
    with pytest.raises(ValueError, match="disabled"):
        control.apply(payload())


def test_continuous_pose_does_not_request_vendor_move_stop(controller_module):
    control, pubs = setup(controller_module, allow_motion=True)
    request = payload()
    control.apply(request)
    control.apply(request)
    assert [p["run_time"] for p in pubs[2].messages] == [0, 0]
    assert request["pose_fields"]["run_time"] == 250
    assert pubs[0].messages == [request["velocity_fields"]] * 2
    assert not pubs[1].messages


@pytest.mark.parametrize("change", ["nan", "speed", "lateral", "yaw", "topic", "pose", "gait"])
def test_invalid_or_uncommissioned_fields_do_not_publish(controller_module, change):
    control, pubs = setup(controller_module, allow_motion=True)
    request = payload()
    if change == "nan": request["velocity_fields"]["x"] = float("nan")
    if change == "speed": request["velocity_fields"]["x"] = 2.01
    if change == "lateral": request["velocity_fields"]["y"] = .1
    if change == "yaw": request["velocity_fields"]["yaw_rate"] = .11
    if change == "topic": request["velocity_topic"] = "/unverified"
    if change == "pose": request["pose_fields"]["yaw"] = .1
    if change == "gait": request["gait_fields"] = {"z_clearance": 1.}
    with pytest.raises(ValueError): control.apply(request)
    assert not any(p.messages for p in pubs)


def test_burst_expiry_requires_zero_before_a_new_burst(controller_module):
    now = [0.]
    control, pubs = setup(controller_module, allow_motion=True, clock=lambda: now[0])
    control.apply(payload())
    now[0] = 1.
    with pytest.raises(ValueError, match="burst expired"): control.apply(payload())
    assert len(pubs[0].messages) == 1
    control.halt()
    control.apply(payload())
    assert len(pubs[0].messages) == 3


def test_absent_controller_rejects_motion_before_publication(controller_module):
    control, pubs = setup(controller_module, allow_motion=True)
    pubs[0].connections = 0
    with pytest.raises(ValueError, match="not connected"): control.apply(payload())
    assert not any(p.messages for p in pubs)


def test_tcp_burst_rejection_publishes_zero_and_accepts_independent_stop(controller_module):
    from teach_and_find.config import Settings
    from teach_and_find.edge_client import RemotePuppyPiClient
    from teach_and_find.mission import PuppyActionCommand
    control, pubs = setup(controller_module, allow_motion=True, max_burst_s=.12)
    server = controller_module.EdgeRelayServer(lambda: None, control.apply, control.halt,
                                              host="127.0.0.1", port=0)
    server.start()
    client = stop_client = None
    try:
        client = RemotePuppyPiClient(Settings(), port=server.bound_port)
        client.send_action(PuppyActionCommand.clamped(Settings().motion, vx_cm_s=1.))
        assert pubs[0].messages[-1]["x"] == 1.
        time.sleep(.15)
        with pytest.raises((ConnectionError, OSError)):
            client.send_action(PuppyActionCommand.clamped(Settings().motion, vx_cm_s=1.))
        assert pubs[0].messages[-1] == {"x": 0., "y": 0., "yaw_rate": 0.}
        assert control.burst_started is None
        stop_client = RemotePuppyPiClient(Settings(), port=server.bound_port)
        stop_client.stop_motion()
        assert pubs[1].messages[-1]["x"] == 0.
    finally:
        for connection in (client, stop_client):
            if connection: connection.close(stop_motion=False)
        server.stop()


def test_prepared_idle_connection_survives_but_does_not_renew_motion(controller_module):
    from teach_and_find.config import Settings
    from teach_and_find.edge_client import RemotePuppyPiClient
    from teach_and_find.mission import PuppyActionCommand
    control, pubs = setup(controller_module, allow_motion=True)
    server = controller_module.EdgeRelayServer(lambda: None, control.apply, control.halt,
        host="127.0.0.1", port=0, client_timeout_s=.03,
        watchdog_timeout_s=.06, keep_idle_connections=True)
    server.start()
    client = None
    try:
        client = RemotePuppyPiClient(Settings(), port=server.bound_port)
        client.send_action(PuppyActionCommand.clamped(Settings().motion, vx_cm_s=1.))
        deadline = time.monotonic() + 1
        while pubs[0].messages[-1]["x"] and time.monotonic() < deadline:
            time.sleep(.01)
        assert pubs[0].messages[-1]["x"] == 0.
        time.sleep(.08)
        client.stop_motion()  # Still live after multiple idle I/O deadlines.
        # An incomplete request is not an idle keepalive and must still expire.
        client._sock.sendall(b"C")
        assert client._sock.recv(1) == b""
    finally:
        if client: client.close(stop_motion=False)
        server.stop()


def test_relay_camera_and_preflight_keep_command_deadline_separate(monkeypatch):
    from dataclasses import replace
    from teach_and_find.config import Settings
    import teach_and_find.mobile.devices as devices
    events = []
    class Client:
        def __init__(self, cfg): events.append(("connect", cfg.edge_relay.socket_timeout_s))
        def get_frame_sample(self): return "camera-fixture"
        def stop_motion(self): events.append(("zero",))
        def set_io_timeout(self, value): events.append(("deadline", value))
        def close(self, **kwargs): pass
    monkeypatch.setattr(devices, "RemotePuppyPiClient", Client)
    cfg = Settings()
    cfg = replace(cfg, edge_relay=replace(cfg.edge_relay, socket_timeout_s=2.),
                  mobile=replace(cfg.mobile, transport_timeout_s=.25))
    device = devices.RelayRobot(cfg)
    assert not events  # Default construction/monitoring never prepares control.
    assert device.read_frame() == "camera-fixture"
    assert events == [("connect", 2.)]
    device.prepare_control()
    assert events == [("connect", 2.), ("connect", 2.), ("zero",), ("deadline", .25)]
    with pytest.raises(RuntimeError): device.prepare_control()
    assert cfg.mobile.max_frame_age_s == 1.


@pytest.mark.parametrize("option,value", [
    ("--manual-speed-cm-s", "0"), ("--manual-speed-cm-s", "15"),
    ("--manual-speed-cm-s", "nan"), ("--manual-yaw-rad-s", "-0.1"),
    ("--manual-yaw-rad-s", "inf"),
])
def test_cli_rejects_unbounded_commissioning_before_creating_app(monkeypatch, option, value):
    import teach_and_find.mobile.__main__ as cli
    monkeypatch.setattr(sys, "argv", ["pi-console", option, value])
    def unexpected(*args, **kwargs):
        pytest.fail("Invalid control limits reached application creation")
    monkeypatch.setattr(cli, "create_app", unexpected)
    with pytest.raises(SystemExit) as raised:
        cli.main()
    assert raised.value.code == 2


@pytest.mark.parametrize("wrong_identity", ["birth", "script"])
def test_remote_stop_preserves_an_unrelated_process(tmp_path, capsys, wrong_identity):
    path = Path(__file__).resolve().parents[1] / "scripts/pi_relay.py"
    spec = importlib.util.spec_from_file_location("deployment_test", path)
    deploy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(deploy)
    deploy.CONTAINER_DIR = str(tmp_path)
    marker = str(tmp_path / "puppypi_ros1_relay.py")
    # A real, owned test child exercises /proc identity without SSH or a robot.
    arg = marker if wrong_identity == "birth" else "unrelated-test-child"
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", arg])
    try:
        stat = Path(f"/proc/{child.pid}/stat").read_text()
        birth = stat[stat.rfind(")") + 2:].split()[19]
        record = {"pid": child.pid, "start_ticks": "wrong" if wrong_identity == "birth" else birth}
        (tmp_path / "process.json").write_text(json.dumps(record))
        exec(compile(deploy.manager("stop", False), "remote-manager-test", "exec"), {})
        assert json.loads(capsys.readouterr().out)["alive"] is False
        assert child.poll() is None
    finally:
        child.terminate()
        child.wait(timeout=3)
