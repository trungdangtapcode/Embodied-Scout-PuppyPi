"""Loopback test verifying portable Sim-to-Real TCP Edge Relay + Watchdog."""

from __future__ import annotations

import importlib.util
from dataclasses import replace
import time
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from teach_and_find.apriltag_pose import AprilTagPoseEstimator
from teach_and_find.config import Settings
from teach_and_find.edge_client import RemotePuppyPiClient
from teach_and_find.mission import PuppyActionCommand
from teach_and_find.mobile.devices import RelayRobot


def _load_relay_module() -> Any:
    relay_path = Path(__file__).resolve().parents[2] / "scripts" / "puppypi_edge_relay.py"
    spec = importlib.util.spec_from_file_location("puppypi_edge_relay", relay_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_fleet_identity_blocks_commands_to_a_different_kit():
    relay_mod = _load_relay_module()
    received = []
    with_identity = relay_mod.EdgeRelayServer(
        lambda: None, received.append, lambda: None, host="127.0.0.1", port=0,
        robot_id="kit-b",
    )
    with_identity.start()
    cfg = Settings()
    cfg = replace(cfg, edge_relay=replace(cfg.edge_relay, port=with_identity.bound_port,
                                         expected_robot_id="kit-a"))
    try:
        with pytest.raises(ValueError, match="identity does not match"):
            RemotePuppyPiClient(cfg)
        assert received == []
    finally:
        with_identity.stop()


def test_fleet_requires_the_same_relay_session_for_rgb_and_motion():
    relay_mod = _load_relay_module()
    received = []
    frame = np.zeros((60, 80, 3), dtype=np.uint8)
    cfg = Settings()
    relays = [
        relay_mod.EdgeRelayServer(
            lambda: frame, received.append, lambda: None, host="127.0.0.1", port=0,
            robot_id="kit-a",
            get_frame_bundle_fn=lambda: (frame, {"sequence": 1, "age_s": .01, "freshness_verified": True}),
        )
        for _ in range(2)
    ]
    for relay in relays:
        relay.start()
    camera, commands = relays
    cfg = replace(
        cfg, edge_relay=replace(cfg.edge_relay, port=camera.bound_port,
                                command_port=commands.bound_port, expected_robot_id="kit-a"),
        mobile=replace(cfg.mobile, allow_physical_motion=True),
    )
    device = RelayRobot(cfg)
    try:
        assert device.control_fault["code"] == "PHYSICAL_CONTROL_PREFLIGHT_REQUIRED"
        device.prepare_control()
        image = device.read_frame()
        assert image is not None and image.provenance["robot_id"] == "kit-a"
        assert image.provenance["session_id"] == camera.session_id != commands.session_id
        assert device.control_fault["code"] == "PHYSICAL_COMMAND_TRANSPORT_FAULT"
        with pytest.raises(RuntimeError, match="fault is latched"):
            device.send_command(PuppyActionCommand.clamped(cfg.motion, vx_cm_s=2))
        assert len(received) == 1
        assert received[0]["velocity_fields"]["x"] == 0
    finally:
        device.close()
        for relay in relays:
            relay.stop()


def test_edge_relay_frame_command_and_watchdog() -> None:
    relay_mod = _load_relay_module()
    cfg = Settings()
    est = AprilTagPoseEstimator(cfg.camera, cfg.apriltag)

    # Create a camera frame containing AprilTag #1 to verify JPEG fidelity
    canvas = np.full((480, 640, 3), 210, dtype=np.uint8)
    tag_img = est.generate_tag_image(tag_id=1, side_px=160, border_px=20)
    canvas[140:340, 220:420] = tag_img

    received_cmds: list[dict[str, Any]] = []
    halt_count = [0]

    srv = relay_mod.EdgeRelayServer(
        get_frame_fn=lambda: canvas,
        apply_cmd_fn=lambda payload: received_cmds.append(payload),
        halt_fn=lambda: halt_count.__setitem__(0, halt_count[0] + 1),
        host="127.0.0.1",
        port=0,
        watchdog_timeout_s=0.12,
    )
    srv.start()
    try:
        client = RemotePuppyPiClient(cfg, host="127.0.0.1", port=srv.bound_port)
        frame = client.get_frame()
        assert frame is not None and frame.shape == (480, 640, 3)

        # AprilTag #1 must survive JPEG compression over the relay
        detections = est.detect(frame)
        assert len(detections) == 1 and detections[0].tag_id == 1

        # Lateral strafe command must route to /puppy_control/velocity_move
        cmd = PuppyActionCommand.clamped(cfg.motion, vx_cm_s=0.0, vy_cm_s=6.0)
        client.send_action(cmd, include_gait=True)
        assert len(received_cmds) == 1
        assert received_cmds[0]["velocity_topic"] == "/puppy_control/velocity_move"
        assert received_cmds[0]["pose_fields"]["yaw"] == 0.0

        # Wait past 120ms watchdog window without sending new commands -> auto-halt must fire!
        time.sleep(0.22)
        assert halt_count[0] >= 1

        client.close()
    finally:
        srv.stop()


def test_metadata_frame_age_and_read_only_disconnect_preserve_command_session():
    relay_mod = _load_relay_module()
    cfg = Settings()
    canvas = np.full((64, 80, 3), 120, np.uint8)
    halted = []
    srv = relay_mod.EdgeRelayServer(
        get_frame_fn=lambda: canvas, apply_cmd_fn=lambda payload: None,
        halt_fn=lambda: halted.append(True), host="127.0.0.1", port=0,
        watchdog_timeout_s=2,
        get_frame_bundle_fn=lambda: (canvas, {"sequence": 7, "age_s": .2, "freshness_verified": True}),
    )
    srv.start()
    frames = commands = None
    try:
        frames = RemotePuppyPiClient(cfg, host="127.0.0.1", port=srv.bound_port)
        commands = RemotePuppyPiClient(cfg, host="127.0.0.1", port=srv.bound_port)
        sample = frames.get_frame_sample()
        assert sample.image.shape == canvas.shape
        assert sample.freshness_verified and sample.age() >= .2
        assert sample.provenance["session_id"] == srv.session_id
        assert sample.provenance["cross_device_clock_synchronized"] is False
        assert sample.frame_id.endswith(":7")
        commands.send_action(PuppyActionCommand.clamped(cfg.motion, vx_cm_s=2))
        frames.close(stop_motion=False)
        frames = None
        time.sleep(.05)
        assert not halted
        # An adapter without metadata cannot silently claim a fresh capture.
        srv.get_frame_bundle_fn = None
        sample = commands.get_frame_sample()
        assert not sample.freshness_verified
    finally:
        if frames:
            frames.close(stop_motion=False)
        if commands:
            commands.close()
        srv.stop()
    assert all(not thread.is_alive() for thread in srv._threads)


def test_non_object_metadata_is_rejected_without_decode():
    import struct
    import pytest

    class Socket:
        def __init__(self):
            self.data = bytearray(struct.pack("!I", 2) + b"[]")

        def sendall(self, payload):
            pass

        def recv(self, length):
            result = bytes(self.data[:length])
            del self.data[:length]
            return result

    client = RemotePuppyPiClient.__new__(RemotePuppyPiClient)
    client._sock = Socket()
    with pytest.raises(ValueError, match="must be an object"):
        client.get_frame_sample()


def test_previous_command_connection_cannot_halt_new_owner_on_late_close():
    relay = _load_relay_module()
    halted = []
    server = relay.EdgeRelayServer(lambda: None, lambda payload: None,
                                   lambda: halted.append(True), host="127.0.0.1", port=0,
                                   watchdog_timeout_s=2)
    server.start()
    first = second = None
    try:
        first = RemotePuppyPiClient(Settings(), host="127.0.0.1", port=server.bound_port)
        second = RemotePuppyPiClient(Settings(), host="127.0.0.1", port=server.bound_port)
        first.send_action(PuppyActionCommand(vx_cm_s=1))
        second.send_action(PuppyActionCommand(vx_cm_s=2))
        first.close(stop_motion=False)
        first = None
        time.sleep(.05)
        assert not halted
        second.close(stop_motion=False)
        second = None
        deadline = time.monotonic() + 1
        while not halted and time.monotonic() < deadline:
            time.sleep(.005)
        assert halted
    finally:
        for client in (first, second):
            if client:
                client.close(stop_motion=False)
        server.stop()


def test_acknowledged_halt_releases_peer_but_armed_neutral_retains_disconnect_stop():
    import json
    import socket
    import struct
    from threading import Event

    relay = _load_relay_module()
    disconnected = Event()

    def apply(payload):
        return relay.CommandPeer.RELEASED if payload["op"] == "halt" else None

    server = relay.EdgeRelayServer(lambda: None, apply, disconnected.set, host="127.0.0.1", port=0)
    server.start()

    def send_and_close(operation):
        body = json.dumps({"op": operation, "velocity_fields": {"x": 0, "y": 0, "yaw_rate": 0}}).encode()
        with socket.create_connection(("127.0.0.1", server.bound_port), timeout=1) as connection:
            connection.sendall(b"C" + struct.pack("!I", len(body)) + body)
            assert connection.recv(1) == b"O"
        deadline = time.monotonic() + 1
        while server._clients and time.monotonic() < deadline:
            time.sleep(.005)
        assert not server._clients

    try:
        send_and_close("halt")
        assert not disconnected.is_set()
        send_and_close("drive")
        assert disconnected.is_set()
    finally:
        server.stop()


def test_idle_connections_expire_and_client_capacity_is_bounded():
    import socket
    relay = _load_relay_module()
    server = relay.EdgeRelayServer(lambda: None, lambda payload: None, lambda: None,
                                   host="127.0.0.1", port=0, max_clients=2, client_timeout_s=.15)
    server.start()
    clients = []
    try:
        for _ in range(2):
            clients.append(socket.create_connection(("127.0.0.1", server.bound_port), timeout=1))
        deadline = time.monotonic() + 1
        while len(server._clients) < 2 and time.monotonic() < deadline:
            time.sleep(.005)
        extra = socket.create_connection(("127.0.0.1", server.bound_port), timeout=1)
        clients.append(extra)
        assert extra.recv(1) == b""
        deadline = time.monotonic() + 1
        while server._clients and time.monotonic() < deadline:
            time.sleep(.005)
        assert not server._clients
        assert len(server._threads) <= 4
    finally:
        for client in clients:
            client.close()
        server.stop()
