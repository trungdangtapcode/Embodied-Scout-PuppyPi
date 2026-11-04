"""Explicit Gazebo device/profile, separate from physical ROS 2 relay semantics."""

from dataclasses import replace
import json
import socket
import struct
import threading
import time

from teach_and_find.control import ControlGate
from teach_and_find.edge_client import _recv_exact
from teach_and_find.mobile.devices import RelayRobot
from teach_and_find.mobile.runtime import OperatorRuntime
from teach_and_find.storage import AssistantError


class GazeboRobot(RelayRobot):
    mode = "simulation"

    def __init__(self, settings):
        super().__init__(settings)
        self.io_lock = threading.Lock()
        self.state_lock = threading.Lock()
        self.command_socket = None
        self.wanted_epoch = None
        self.arm_acked_at = 0.0
        self.arm_pending = False
        self.sequence = 0
        self.simulation = {}
        self.diagnostic_received_monotonic = None

    def read_frame(self):
        started = time.monotonic()
        frame = super().read_frame()
        if frame is None:
            return None
        details = frame.provenance.get("simulation", {})
        if (details.get("profile") != self.settings.gazebo.profile or
                details.get("backend") != self.settings.gazebo.backend or
                frame.provenance.get("timestamp_basis") != "gazebo_render_callback_wall_clock"):
            self.revoke()
            raise ValueError("Required Gazebo source/profile/capture clock is unavailable")
        with self.state_lock:
            self.simulation = details
            self.diagnostic_received_monotonic = time.monotonic()
            if (self.wanted_epoch and not self.arm_pending and started > self.arm_acked_at and
                    details.get("authority_epoch") != self.wanted_epoch):
                self.wanted_epoch = None
        return frame

    def _rpc(self, payload):
        if self.command_socket is None:
            self.command_socket = socket.create_connection(
                (self.settings.edge_relay.host, self.settings.edge_relay.port),
                timeout=self.settings.mobile.transport_timeout_s,
            )
            self.command_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        body = json.dumps({"profile": self.settings.gazebo.profile, **payload}, allow_nan=False).encode()
        try:
            self.command_socket.sendall(b"C" + struct.pack("!I", len(body)) + body)
            if _recv_exact(self.command_socket, 1) != b"O":
                raise RuntimeError("Simulation command was not acknowledged")
        except (OSError, ValueError, RuntimeError):
            self.command_socket.close()
            self.command_socket = None
            self.revoke()
            raise

    def authorize(self, epoch):
        with self.io_lock:
            # Each explicit Arm opens a new command connection. An idle closed
            # connection is never retried as an implicit motion resurrection.
            if self.command_socket:
                self.command_socket.close()
                self.command_socket = None
            with self.state_lock:
                self.wanted_epoch = epoch
                self.arm_pending = True
            try:
                self._rpc({"op": "arm", "epoch": epoch})
            except (OSError, ValueError, RuntimeError) as error:
                with self.state_lock:
                    self.arm_pending = False
                raise AssistantError("SIMULATION_ARM_FAILED", str(error)) from error
            with self.state_lock:
                self.arm_acked_at = time.monotonic()
                self.sequence = 0
                self.arm_pending = False
                valid = self.wanted_epoch == epoch
            if not valid:
                self._rpc({"op": "halt"})
                raise AssistantError("SIMULATION_ARM_REVOKED", "Authority was revoked during arm")

    def revoke(self):
        # Local authority disappears immediately, even if a send is in flight.
        with self.state_lock:
            self.wanted_epoch = None

    def send_command(self, command):
        with self.io_lock:
            with self.state_lock:
                epoch = self.wanted_epoch
                self.sequence += 1
                sequence = self.sequence
            nonzero = bool(command.vx_cm_s or command.vy_cm_s or command.yaw_rate_rad_s)
            if nonzero and (epoch is None or command.description != "gazebo_epoch:" + epoch):
                self.revoke()
                self._rpc({"op": "halt"})
                raise RuntimeError("Stale simulation motion generation rejected")
            if (command.vy_cm_s or command.pitch_rad != self.settings.gazebo.neutral_pitch_rad or
                    command.height_cm != self.settings.motion.stand_height_cm):
                self.revoke()
                self._rpc({"op": "halt"})
                raise ValueError("Selected Gazebo profile supports forward/yaw and neutral posture only")
            self._rpc({"op": "drive", "epoch": epoch, "sequence": sequence,
                       "velocity_fields": {"x": command.vx_cm_s, "y": 0, "yaw_rate": command.yaw_rate_rad_s}}
                      if epoch else {"op": "halt"})
            if not epoch and self.command_socket:
                # Halt was acknowledged. Do not retain an idle RPC channel
                # beyond the relay's idle timeout; the next explicit Stop opens
                # its own connection, never retries movement or restores Arm.
                self.command_socket.close()
                self.command_socket = None

    def close(self):
        self.revoke()
        with self.io_lock:
            if self.command_socket:
                try:
                    self._rpc({"op": "halt"})
                except (OSError, ValueError, RuntimeError):
                    pass
                if self.command_socket:
                    self.command_socket.close()
                self.command_socket = None
        super().close()


class GazeboControlGate(ControlGate):
    """Reuse browser leases/challenges, add the bridge's explicit authority epoch."""

    def __init__(self, settings, device):
        super().__init__(settings)
        self.device = device
        self._neutral()

    def _neutral(self):
        self.command = replace(self.command, pitch_rad=self.settings.gazebo.neutral_pitch_rad,
                               description="gazebo_epoch:" + self.epoch if self.epoch else "gazebo_disarmed")

    def arm(self, *args, **kwargs):
        epoch = super().arm(*args, **kwargs)
        try:
            self.device.authorize(epoch)
        except (OSError, ValueError, RuntimeError, AssistantError):
            self.stop("simulation_arm_failed")
            raise
        self._neutral()
        return epoch

    def drive(self, *args, **kwargs):
        super().drive(*args, **kwargs)
        self._neutral()
        return self.command

    def stop(self, reason="operator_stop"):
        super().stop(reason)
        self.device.revoke()
        self._neutral()


class GazeboRuntime(OperatorRuntime):
    def __init__(self, settings):
        if settings.vision.enabled or settings.search.enabled:
            raise ValueError("Gazebo identity and station search are not qualified")
        if (settings.memory.enabled or settings.tracking.enabled) and not settings.gazebo.observation_experiments:
            raise ValueError("Gazebo observation requires explicit experimental opt-in; no inherited quality qualification")
        super().__init__(settings, device=GazeboRobot(settings))
        self.gate = GazeboControlGate(settings, self.device)
        self.last_sent = self.gate.command

    @property
    def motion_enabled(self):
        return True

    def motion_observation(self):
        with self.device.state_lock:
            value = self.device.simulation.get("diagnostic_motion")
            received = self.device.diagnostic_received_monotonic
            if value is None or received is None:
                return None
            age = value["age_s"] + max(0, time.monotonic() - received)
            # Camera RPC's duration conservatively bounds additional delivery
            # time; this is not the older image's capture age.
            if self.latest:
                age += self.latest.provenance.get("transport_rtt_s", 0)
            return {**value, "age_s": age,
                    "fresh": age <= self.settings.mobile.diagnostic_motion_stale_s,
                    "session_id": self.latest.provenance.get("session_id") if self.latest else None}

    def _ready(self):
        with self.device.state_lock:
            details = self.device.simulation
            authority_valid = self.gate.owner is None or self.device.wanted_epoch == self.gate.epoch
            return super()._ready() and details.get("ready") is True and authority_valid

    def status(self, owner=None):
        with self.lock:
            result = super().status(owner)
            with self.device.state_lock:
                result["simulation"] = dict(self.device.simulation)
            return result

    def stop(self, reason="operator_stop"):
        with self.lock:
            super().stop(reason)
            self.motion_stopped.clear()
            self.zero_requested.set()
            self.wake_control.set()
