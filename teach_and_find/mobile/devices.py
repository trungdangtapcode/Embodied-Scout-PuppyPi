"""Synthetic and explicitly selected TCP robot adapters for the operator console."""

from __future__ import annotations

import math
from dataclasses import replace
import threading
import time
from typing import Protocol
from uuid import uuid4

import numpy as np

from teach_and_find.camera import CameraFrame
from teach_and_find.config import Settings
from teach_and_find.edge_client import RemotePuppyPiClient
from teach_and_find.errors import CommissioningBurstEnded
from teach_and_find.library import utc_now
from teach_and_find.mission import PuppyActionCommand
from teach_and_find.planner import StationNode, TopologicalGraph
from teach_and_find.sim.world3d import (
    PlacedObject,
    SimulatedLabWorld,
    build_object_catalog,
)


class RobotDevice(Protocol):
    mode: str

    def read_frame(self) -> CameraFrame | None: ...
    def send_command(self, command: PuppyActionCommand) -> None: ...
    def close(self) -> None: ...


class MockRobot:
    """Kinematic rendered preview; never describe its state as physical telemetry."""

    mode = "synthetic"

    def __init__(self, settings: Settings):
        graph = TopologicalGraph()
        graph.add_node(StationNode("Station_A", 1, (0.0, 2.25)))
        self.world = SimulatedLabWorld(graph, camera=settings.camera)
        catalog = build_object_catalog()
        self.world.place_station_objects(
            [
                PlacedObject(catalog[key], "Station_A", (x, 2.0), -90)
                for key, x in (
                    ("secret_box_1", 0.0),
                    ("blue_tool_case", -0.30),
                    ("emerald_med_kit", 0.30),
                )
            ]
        )
        self.pose = [0.0, 1.25, 90.0]
        self.lock = threading.Lock()
        self.session = str(uuid4())
        self.sequence = 0
        self.last_command = time.monotonic()
        self.closed = False

    def read_frame(self) -> CameraFrame:
        with self.lock:
            pose = tuple(self.pose)
        captured = utc_now()
        stamp = time.monotonic()
        image = self.world.render_camera(
            *pose,
            pitch_rad=math.radians(-10),
            noise_std=0,
            rng=np.random.default_rng(7),
        )
        self.sequence += 1
        return CameraFrame(
            image,
            f"{self.session}:{self.sequence}",
            captured,
            stamp,
            0.0,
            True,
            {
                "camera_id": "synthetic_robot_rgb",
                "session_id": self.session,
                "sequence": self.sequence,
                "capture_time_basis": "synthetic_render_time",
                "calibration_id": "synthetic_camera_settings",
                "source": "pinhole_renderer",
            },
        )

    def send_command(self, command: PuppyActionCommand) -> None:
        with self.lock:
            now = time.monotonic()
            dt = min(0.2, now - self.last_command)
            self.last_command = now
            angle = math.radians(self.pose[2])
            self.pose[0] = max(
                -0.7,
                min(0.7, self.pose[0] + math.cos(angle) * command.vx_cm_s * dt / 100),
            )
            self.pose[1] = max(
                0.4,
                min(1.6, self.pose[1] + math.sin(angle) * command.vx_cm_s * dt / 100),
            )
            self.pose[2] += math.degrees(command.yaw_rate_rad_s) * dt

    def close(self) -> None:
        self.closed = True


class RelayRobot:
    """Separate frame/control sockets keep image reads off the stop-command path."""

    mode = "physical"

    def __init__(self, settings: Settings):
        self.camera_settings = settings
        self.settings = replace(
            settings,
            edge_relay=replace(
                settings.edge_relay,
                port=(settings.edge_relay.port if settings.edge_relay.command_port is None
                      else settings.edge_relay.command_port),
                unix_socket=settings.edge_relay.command_unix_socket or settings.edge_relay.unix_socket,
                socket_timeout_s=settings.mobile.transport_timeout_s,
            ),
        )
        self.frames: RemotePuppyPiClient | None = None
        self.commands: RemotePuppyPiClient | None = None
        self.closed = False
        self.control_fault: dict | None = None
        if settings.edge_relay.expected_robot_id and settings.mobile.allow_physical_motion:
            self._require_preflight()

    def _require_preflight(self) -> None:
        self.control_fault = {
            "code": "PHYSICAL_CONTROL_PREFLIGHT_REQUIRED",
            "at": utc_now(),
            "message": "Confirm zero before arming this relay.",
            "remedy": "Use Recover connection to confirm zero motion.",
        }

    def _check_relay_pair(self, sample: CameraFrame) -> None:
        command_client = self.commands
        if (
            command_client
            and command_client.relay_session is not None
            and sample.provenance.get("session_id") != command_client.relay_session
        ):
            self._record_control_failure(ValueError("Camera and command relay sessions differ."))

    def prepare_control(self) -> None:
        """Explicit zero-only commissioning preflight; never arm or reconnect."""
        if self.commands is not None:
            raise RuntimeError("Control transport was already prepared")
        initial = replace(self.settings, edge_relay=replace(
            self.settings.edge_relay,
            socket_timeout_s=self.camera_settings.edge_relay.socket_timeout_s,
        ))
        client = RemotePuppyPiClient(initial)
        try:
            client.stop_motion()
            client.set_io_timeout(self.settings.edge_relay.socket_timeout_s)
        except Exception:
            client.close(stop_motion=False)
            raise
        self.commands = client
        self.control_fault = None

    def recover_control(self) -> None:
        """Called only by the command worker, with authority already revoked."""
        if self.commands is not None:
            self.commands.close(stop_motion=False)
            self.commands = None
        try:
            self.prepare_control()
        except (OSError, ValueError, RuntimeError) as error:
            self._record_control_failure(error)
            raise
        # Clear only after the replacement connection acknowledged zero.

    def read_frame(self) -> CameraFrame | None:
        try:
            if self.frames is None:
                # A complete image transfer has its own I/O budget. The runtime
                # still rejects stale sources independently; command ACKs retain
                # their shorter deadline and separate connection.
                self.frames = RemotePuppyPiClient(self.camera_settings)
            sample = self.frames.get_frame_sample()
            if sample:
                self._check_relay_pair(sample)
            return sample
        except (OSError, ValueError, RuntimeError):
            if self.frames:
                self.frames.close(stop_motion=False)
                self.frames = None
            raise

    def matches_control_profile(self, sample: CameraFrame | None) -> bool:
        expected = self.settings.edge_relay.control_profile
        if expected is None:
            return True
        if sample is None:
            return False
        data = sample.provenance
        mobile = self.settings.mobile
        return (data.get("control_profile") == expected
                and (not self.settings.edge_relay.expected_robot_id
                     or bool(self.commands and self.commands.relay_session == data.get("session_id")))
                and data.get("motion_enabled") is mobile.allow_physical_motion
                and data.get("continuous_drive", False) is mobile.continuous_drive
                and data.get("max_forward_cm_s") == mobile.manual_speed_cm_s
                and data.get("max_yaw_rad_s") == mobile.manual_yaw_rate_rad_s)

    def send_command(self, command: PuppyActionCommand) -> None:
        nonzero = any((command.vx_cm_s, command.vy_cm_s, command.yaw_rate_rad_s))
        if self.control_fault and nonzero:
            raise RuntimeError("Physical command transport fault is latched")
        try:
            if nonzero and self.settings.edge_relay.expected_robot_id:
                if not (self.commands and self.frames
                        and self.commands.relay_session == self.frames.relay_session):
                    raise RuntimeError("Nonzero command requires the verified paired relay session.")
            if self.commands is None:
                initial = self.settings if nonzero else replace(
                    self.settings, edge_relay=replace(self.settings.edge_relay,
                        socket_timeout_s=self.camera_settings.edge_relay.socket_timeout_s))
                self.commands = RemotePuppyPiClient(initial)
            # Waiting longer for a ZERO receipt cannot authorize late motion.
            # Nonzero commands retain the original short deadline. A zero ACK
            # never clears a latched fault; explicit recovery is still required.
            self.commands.set_io_timeout(self.settings.edge_relay.socket_timeout_s if nonzero
                                         else self.camera_settings.edge_relay.socket_timeout_s)
            self.commands.send_action(command)
            self.commands.set_io_timeout(self.settings.edge_relay.socket_timeout_s)
        except CommissioningBurstEnded:
            if self.commands:
                self.commands.close(stop_motion=False)
                self.commands = None
            if self.settings.edge_relay.expected_robot_id:
                self._require_preflight()
            raise
        except (OSError, ValueError, RuntimeError) as error:
            self._record_control_failure(error)
            if self.commands:
                self.commands.close(stop_motion=False)
                self.commands = None
            raise

    def _record_control_failure(self, error: Exception) -> None:
        if self.control_fault is None or self.control_fault["code"] == "PHYSICAL_CONTROL_PREFLIGHT_REQUIRED":
            detail = (
                str(error) if self.settings.edge_relay.expected_robot_id else type(error).__name__
            )
            self.control_fault = {
                "code": "PHYSICAL_COMMAND_TRANSPORT_FAULT",
                "at": utc_now(),
                "message": f"Command acknowledgement failed: {detail}",
                "remedy": "Release input, then use Recover connection to confirm zero motion. Arm again explicitly after recovery.",
            }

    def close(self) -> None:
        for client in (self.commands, self.frames):
            if client:
                client.close(stop_motion=False)
        self.commands = self.frames = None
        self.closed = True
