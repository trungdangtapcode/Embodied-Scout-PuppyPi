"""ROS 1 publication contract tests; no ROS installation or robot access."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import numpy as np
import pytest


@pytest.fixture
def controller_module(monkeypatch):
    scripts = Path(__file__).resolve().parents[2] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location("ros1_relay_test", scripts / "puppypi_ros1_relay.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def raw_info(ns=1000000000, frame="lens", fx=480.0):
    return SimpleNamespace(
        header=SimpleNamespace(stamp=SimpleNamespace(to_nsec=lambda: ns), frame_id=frame),
        width=4, height=3, distortion_model="plumb_bob", binning_x=0, binning_y=0,
        roi=SimpleNamespace(x_offset=0, y_offset=0, width=0, height=0, do_rectify=False),
        K=[fx, 0, 2, 0, 480, 1, 0, 0, 1], D=[-.4, .2, .003, .001, 0],
    )


def test_mailbox_preserves_first_receipt_and_rejects_conflicting_data(controller_module):
    camera = controller_module.CameraMailbox("/image", "/info", pair_wait_s=0)
    pixels = np.zeros((3, 4, 3), np.uint8)
    info = raw_info()
    camera.receive_info(info)
    camera.receive_image(pixels, info.header, 1.12)
    _, original = camera.snapshot()
    assert original["intrinsics"]["stamp_ns"] == original["ros_stamp_ns"] == "1000000000"
    assert original["intrinsics"]["D"] == info.D
    camera.receive_image(pixels.copy(), info.header, 1.)
    _, repeat = camera.snapshot()
    assert repeat["age_s"] >= original["age_s"] >= .12
    assert repeat["sequence"] == original["sequence"]
    camera.receive_image(pixels + 1, info.header, 1.5)
    _, conflict = camera.snapshot()
    assert conflict["sequence"] == original["sequence"]
    assert not conflict["freshness_verified"]
    assert conflict["calibration_error"] == "CONFLICTING_IMAGE_STAMP"
    assert "intrinsics" not in conflict


def test_mailbox_freezes_missing_pairs_bounds_info_and_detects_conflicts(controller_module):
    camera = controller_module.CameraMailbox("/image", "/info", pair_wait_s=0)
    pixels = np.zeros((3, 4, 3), np.uint8)
    for offset in range(20):
        camera.receive_info(raw_info(1000000000 + offset))
    assert len(camera.info) == 8
    camera.receive_info(raw_info(frame="different"))
    camera.receive_image(pixels, raw_info().header, 1.)
    assert camera.snapshot()[1]["calibration_error"] == "NO_MATCHING_CAMERA_INFO"
    camera.receive_info(raw_info())
    assert camera.snapshot()[1]["calibration_error"] == "NO_MATCHING_CAMERA_INFO"
    for fx in (480., 490., 480.):
        camera.receive_info(raw_info(2000000000, fx=fx))
    camera.receive_image(pixels, raw_info(2000000000).header, 2.)
    assert camera.snapshot()[1]["calibration_error"] == "CONFLICTING_CAMERA_INFO"
    camera.receive_image(pixels, raw_info(3000000000).header, 3.)
    camera.receive_info(raw_info(3000000000))
    assert camera.snapshot()[1]["intrinsics"]["K"][0] == 480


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
    from dataclasses import replace

    from teach_and_find.config import Settings
    from teach_and_find.edge_client import RemotePuppyPiClient
    from teach_and_find.errors import CommissioningBurstEnded
    from teach_and_find.mission import PuppyActionCommand
    from teach_and_find.mobile.devices import RelayRobot

    now = [0.]
    control, pubs = setup(controller_module, allow_motion=True, clock=lambda: now[0])
    server = controller_module.EdgeRelayServer(lambda: None, control.apply, control.halt,
                                              host="127.0.0.1", port=0)
    server.start()
    settings = Settings()
    cfg = replace(settings, edge_relay=replace(settings.edge_relay, port=server.bound_port))
    client = RelayRobot(cfg)
    stop_client = None
    try:
        command = PuppyActionCommand.clamped(cfg.motion, vx_cm_s=1.)
        client.send_command(command)
        assert pubs[0].messages[-1]["x"] == 1.
        now[0] = 1.
        with pytest.raises(CommissioningBurstEnded):
            client.send_command(command)
        assert client.control_fault is None
        assert pubs[0].messages[-1] == pubs[1].messages[-1] == {"x": 0., "y": 0., "yaw_rate": 0.}
        assert control.burst_started is None
        stop_client = RemotePuppyPiClient(Settings(), port=server.bound_port)
        stop_client.stop_motion()
        assert pubs[1].messages[-1]["x"] == 0.
    finally:
        client.close()
        if stop_client: stop_client.close(stop_motion=False)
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


def test_wonderpi_normal_contract_reaches_only_installed_autogait_topic(controller_module):
    from dataclasses import replace
    from teach_and_find.config import Settings, WONDERPI_FORWARD_CM_S, WONDERPI_NORMAL, WONDERPI_YAW_RAD_S
    from teach_and_find.control import ControlGate
    from teach_and_find.errors import CommissioningBurstEnded
    from teach_and_find.mobile.devices import RelayRobot

    now = [0.]
    autogait = Publisher()
    ctrl, legacy = setup(controller_module, allow_motion=True, autogait=autogait,
                         max_forward=WONDERPI_FORWARD_CM_S, max_yaw=WONDERPI_YAW_RAD_S,
                         clock=lambda: now[0])
    relay = controller_module.EdgeRelayServer(lambda: None, ctrl.apply, ctrl.halt,
                                                host="127.0.0.1", port=0)
    relay.start()
    cfg = Settings()
    cfg = replace(cfg, motion=replace(cfg.motion, max_vx_cm_s=WONDERPI_FORWARD_CM_S),
                  mobile=replace(cfg.mobile, manual_speed_cm_s=WONDERPI_FORWARD_CM_S,
                                 manual_yaw_rate_rad_s=WONDERPI_YAW_RAD_S),
                  edge_relay=replace(cfg.edge_relay, port=relay.bound_port, control_profile=WONDERPI_NORMAL))
    device = RelayRobot(cfg)
    try:
        device.prepare_control()
        gate = ControlGate(cfg)
        epoch = gate.arm("operator", gate.challenge(), ready=True)
        command = gate.drive("operator", epoch, 1, gate.challenge(), 1, 0, ready=True)
        device.send_command(command)
        assert autogait.messages == [{"x": 0., "y": 0., "yaw_rate": 0.},
                                     {"x": 16., "y": 0., "yaw_rate": 0.}]
        now[0] = 1.
        with pytest.raises(CommissioningBurstEnded):
            device.send_command(command)
        assert autogait.messages[-1] == {"x": 0., "y": 0., "yaw_rate": 0.}
        assert device.control_fault is None
        assert not any(p.messages for p in legacy)
        for topic in ("/puppy_control/velocity", "/puppy_control/velocity_move"):
            with pytest.raises(ValueError, match="Unsupported velocity topic"):
                ctrl.apply({**payload(), "velocity_topic": topic})
        autogait.connections = 0
        with pytest.raises(ValueError, match="not connected"):
            ctrl.apply({**payload(0.), "velocity_topic": controller_module.AUTOGAIT_TOPIC})
    finally:
        device.close()
        relay.stop()


def test_continuous_autogait_survives_burst_but_retires_expired_peer(controller_module):
    from dataclasses import replace
    from teach_and_find.config import Settings, WONDERPI_NORMAL
    from teach_and_find.edge_client import RemotePuppyPiClient
    from teach_and_find.mission import PuppyActionCommand

    clock = [0.]
    autogait = Publisher()
    control, _ = setup(controller_module, allow_motion=True, autogait=autogait,
                       max_burst_s=None, clock=lambda: clock[0])
    relay = controller_module.EdgeRelayServer(lambda: None, control.apply, control.halt,
        host="127.0.0.1", port=0, watchdog_timeout_s=.15, retire_expired_motion=True)
    relay.start()
    settings = Settings()
    cfg = replace(settings, edge_relay=replace(settings.edge_relay, port=relay.bound_port,
                                              control_profile=WONDERPI_NORMAL))
    client = RemotePuppyPiClient(cfg)
    motion = PuppyActionCommand.clamped(cfg.motion, vx_cm_s=1.)
    try:
        client.send_action(motion)
        clock[0] = 2.
        client.send_action(motion)
        assert [m["x"] for m in autogait.messages] == [1., 1.]
        deadline = time.monotonic() + 1
        while autogait.messages[-1]["x"] and time.monotonic() < deadline:
            time.sleep(.01)
        assert autogait.messages[-1]["x"] == 0.
        with pytest.raises(OSError):
            client.send_action(motion)
        assert [m["x"] for m in autogait.messages] == [1., 1., 0.]
    finally:
        client.close(stop_motion=False)
        relay.stop()


def test_wonderpi_host_requires_matching_relay_drive_policy():
    from dataclasses import replace
    from teach_and_find.config import Settings, WONDERPI_NORMAL
    from teach_and_find.mobile.devices import RelayRobot

    settings = Settings()
    cfg = replace(settings, mobile=replace(settings.mobile, allow_physical_motion=True),
                  edge_relay=replace(settings.edge_relay, control_profile=WONDERPI_NORMAL))
    commissioning = RelayRobot(cfg)
    continuous = RelayRobot(replace(cfg, mobile=replace(cfg.mobile, continuous_drive=True)))
    frame = SimpleNamespace(provenance={"control_profile": WONDERPI_NORMAL,
        "motion_enabled": True, "max_forward_cm_s": cfg.mobile.manual_speed_cm_s,
        "max_yaw_rad_s": cfg.mobile.manual_yaw_rate_rad_s})
    assert commissioning.matches_control_profile(frame)
    assert not continuous.matches_control_profile(frame)
    frame.provenance["continuous_drive"] = True
    assert continuous.matches_control_profile(frame)
    assert not commissioning.matches_control_profile(frame)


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
    path = Path(__file__).resolve().parents[2] / "scripts/pi_relay.py"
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
