"""Independent camera and command workers shared by every mobile session."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass, field
import logging
import threading
import time
from uuid import uuid4

from teach_and_find.camera import CameraFrame
from teach_and_find.config import Settings
from teach_and_find.control import ControlGate
from teach_and_find.errors import (
    AssistantError,
    CommissioningBurstEnded,
    MotionDispatchRevoked,
    SearchOwnerSessionEnded,
)
from teach_and_find.library import utc_now
from teach_and_find.mission import PuppyActionCommand
from teach_and_find.mobile.devices import MockRobot, RelayRobot, RobotDevice
from teach_and_find.mobile.media.camera_frames import CameraFrameBuffer


@dataclass
class StopReceipt:
    request_id: str = field(default_factory=lambda: str(uuid4()))
    completed: threading.Event = field(default_factory=threading.Event)
    acknowledged_at: str | None = None


@dataclass
class MotionGrant:
    """An accepted Arm with its own acknowledged stop, if completed."""

    owner: str
    stop_receipt: StopReceipt | None = None
    session: str | None = field(default=None, repr=False)
    delegated_by: str | None = field(default=None, repr=False)
    delegation_deadline: float | None = None


class OperatorRuntime:
    keep_neutral_heartbeat = False

    def __init__(self, settings: Settings, device: RobotDevice | None = None):
        self.settings = settings
        if device is not None:
            self.device = device
        elif settings.mobile.robot_mode == "mock":
            self.device = MockRobot(settings)
        elif settings.mobile.robot_mode == "search-sim":
            from teach_and_find.sim.search_device import SearchSimRobot

            self.device = SearchSimRobot(settings)
        elif settings.mobile.robot_mode == "relay":
            self.device = RelayRobot(settings)
        else:
            raise AssistantError(
                "UNKNOWN_ROBOT_BACKEND",
                "Unsupported robot backend; no substitute adapter is selected.",
            )
        self.gate = ControlGate(settings)
        self.lock = threading.RLock()
        self.motion_generation = str(uuid4())
        self.motion_stopped = threading.Event()
        self.motion_stopped.set()
        self.zero_requested = threading.Event()
        self.pending_stop: StopReceipt | None = None
        self.last_motion_grant: MotionGrant | None = None
        self.maintenance_hold = None
        self.recovery_requested = threading.Event()
        self.control_recovery = {"state": "idle", "at": None, "error": None}
        self.enrollment_active = threading.Event()
        self.camera_frames = CameraFrameBuffer(settings.mobile, self.lock)
        self.events: deque[dict] = deque(maxlen=settings.mobile.event_limit)
        self.connected = False
        self.error: str | None = None
        self.last_ack_at: str | None = None
        self.last_sent = self.gate.command
        self.stop_event = threading.Event()
        self.wake_control = threading.Event()
        self.threads: list[threading.Thread] = []
        self.audit_sink = None
        self.telemetry_sink = None
        from teach_and_find.control_trace import ControlTrace
        self.control_trace = ControlTrace(settings.mobile)
        self.current_control_trace = None
        self.pending_release = None
        self.tracking_feed = None
        if settings.tracking.enabled:
            from teach_and_find.tracking.feed import TrackingFeed

            self.tracking_feed = TrackingFeed(settings)
        self.event("console_ready", "Operator console initialized.")

    @property
    def motion_enabled(self) -> bool:
        return (
            self.device.mode == "synthetic"
            or self.settings.mobile.allow_physical_motion
        )

    @property
    def latest(self) -> CameraFrame | None:
        return self.camera_frames.latest

    def event(self, kind: str, message: str) -> None:
        with self.lock:
            record = {"id": str(uuid4()), "at": utc_now(), "kind": kind, "message": message}
            self.events.appendleft(record)
            if self.telemetry_sink:
                frame_id = self.latest.frame_id if self.latest else None
                jpeg = self.camera_frames.jpeg(frame_id)
                self.telemetry_sink("event", {**record, "frame_relation": "latest_known_at_event_receipt_not_causal_proof"}, frame_id, jpeg)

    def frame_window(self, frame_id: str) -> list[CameraFrame]:
        return self.camera_frames.window(frame_id, self.settings.vision.max_frames)

    def start(self) -> None:
        if self.tracking_feed:
            self.tracking_feed.start()
        for target in (self._camera_loop, self._control_loop):
            thread = threading.Thread(target=target, daemon=True)
            self.threads.append(thread)
            thread.start()

    def _maintenance_active(self) -> bool:
        return self.maintenance_hold is not None and self.maintenance_hold.exists()

    def _ready(self) -> bool:
        return (self.motion_enabled and self.pending_stop is None and self.connected
                and self.camera_frames.is_fresh(self.latest)
                and not self._maintenance_active()
                and self._matching_control_profile()
                and not getattr(self.device, "control_fault", None)
                and self.control_recovery["state"] not in {"pending", "checking", "failed"})

    def _matching_control_profile(self) -> bool:
        return not isinstance(self.device, RelayRobot) or self.device.matches_control_profile(self.latest)

    def motion_observation(self):
        """Optional measured evidence; never used by authority or readiness."""
        return None

    def frame(
        self, frame_id: str | None = None, *, require_fresh: bool = False
    ) -> tuple[CameraFrame, bytes]:
        return self.camera_frames.frame(frame_id, require_fresh=require_fresh)

    def _camera_loop(self) -> None:
        while not self.stop_event.is_set():
            cycle_started = time.monotonic()
            try:
                sample = self.device.read_frame()
                if sample is None:
                    raise ValueError("No camera frame.")
                sample, jpeg = self.camera_frames.prepare(sample)
                with self.lock:
                    if self.gate.owner and self.latest and (
                        sample.provenance.get("session_id") != self.latest.provenance.get("session_id")
                    ):
                        self.stop("camera_source_changed")
                    self.camera_frames.publish(sample, jpeg)
                    if not self.connected:
                        self.event(
                            "camera_connected",
                            "Camera connected; controls remain disarmed.",
                        )
                    self.connected = True
                    self.error = None
                    self.control_trace.observe_motion(self.motion_observation())
                if self.tracking_feed:
                    self.tracking_feed.offer(sample)
            except (OSError, ValueError, RuntimeError) as error:
                with self.lock:
                    if self.connected:
                        self.event(
                            "camera_disconnected",
                            "Camera unavailable; controls disarmed.",
                        )
                    self.connected = False
                    self.error = error.code if isinstance(error, AssistantError) else type(error).__name__
                    self.gate.stop("camera_disconnected")
                    self.motion_generation = str(uuid4())
                self.wake_control.set()
            # Poll cadence includes capture/render work. Overruns start one new
            # capture immediately; missed periods never create a catch-up queue.
            self.stop_event.wait(
                max(
                    0.0,
                    self.settings.mobile.frame_poll_s
                    - (time.monotonic() - cycle_started),
                )
            )

    def _control_loop(self) -> None:
        attempted = False
        continuous = self.settings.mobile.continuous_drive
        try:
            while not self.stop_event.is_set():
                if self.recovery_requested.is_set():
                    self._recover_control()
                    attempted = False
                    continue
                with self.lock:
                    owner = self.gate.owner
                    if owner is not None and self._delegation_expired(owner):
                        self.stop(SearchOwnerSessionEnded.stop_reason)
                    previous = self.gate.owner
                    lease_deadline = self.gate.expires_at
                    command = self.gate.tick(ready=self._ready())
                    if previous and self.gate.reason == "command_expired":
                        self.control_trace.observe_watchdog_expiry(
                            self.current_control_trace, lease_deadline, self.gate.clock(),
                        )
                    trace_token = self.current_control_trace if self.gate.owner else None
                    release = self.pending_release
                    stop = self.pending_stop
                    zero_request = continuous and self.zero_requested.is_set()
                    zero_generation = self.motion_generation
                    if release is not None or zero_request:
                        # Release is an ordered zero barrier, even if a subsequent
                        # press has already replaced the current motion intent.
                        command = PuppyActionCommand.clamped(
                            self.settings.motion, pitch_rad=self.settings.mobile.manual_pitch_rad,
                        )
                        trace_token = release
                    if previous and not self.gate.owner:
                        self.motion_generation = str(uuid4())
                        self.event("control_stopped", self.gate.reason)
                    # Monitoring alone never opens a command socket.
                    keepalive = self.gate.owner is not None and (
                        not continuous or self.keep_neutral_heartbeat
                    )
                    should_send = self.motion_enabled and (
                        self.gate.expires_at or keepalive or release is not None or attempted
                        or self.zero_requested.is_set()
                    )
                if should_send:
                    try:
                        self.device.send_command(command)
                        with self.lock:
                            self.last_sent = command
                            self.last_ack_at = utc_now()
                            self.control_trace.acknowledge(trace_token)
                            if release is not None and self.pending_release is release:
                                self.pending_release = None
                            if zero_request and self.motion_generation == zero_generation:
                                self.zero_requested.clear()
                            idle = not self.gate.owner or (continuous and not self.gate.expires_at)
                            if idle and self.pending_release is None and not any(
                                (
                                    command.vx_cm_s,
                                    command.vy_cm_s,
                                    command.yaw_rate_rad_s,
                                )
                            ):
                                if self.pending_stop is stop:
                                    self.motion_stopped.set()
                                    self.zero_requested.clear()
                                    if stop is not None:
                                        stop.acknowledged_at = self.last_ack_at
                                        self.pending_stop = None
                                        # A pending Stop prevents any new Arm
                                        # from replacing this lease before ACK.
                                        if self.last_motion_grant is not None:
                                            self.last_motion_grant.stop_receipt = stop
                                        stop.completed.set()
                        # A stop can arrive while the transport is sending. Ensure
                        # the next iteration still transmits zero in that case.
                        attempted = bool(
                            command.vx_cm_s
                            or command.vy_cm_s
                            or command.yaw_rate_rad_s
                            or keepalive
                        )
                    except MotionDispatchRevoked:
                        # The command never went to the transport. The next tick
                        # still owes any pending zero and keeps the last real ACK.
                        pass
                    except CommissioningBurstEnded:
                        with self.lock:
                            self.gate.stop("commissioning_burst_ended")
                            self.motion_generation = str(uuid4())
                            self.last_sent = self.gate.command
                            self.last_ack_at = utc_now()
                            if not self.zero_requested.is_set():
                                self.motion_stopped.set()
                            self.event("control_stopped", self.gate.reason)
                        attempted = False
                    except (OSError, ValueError, RuntimeError):
                        with self.lock:
                            self.gate.stop("command_connection_lost")
                            self.motion_stopped.clear()
                            self.motion_generation = str(uuid4())
                            self.pending_release = None
                            self.last_ack_at = None
                            if self.pending_stop is stop:
                                self.zero_requested.clear()
                                if stop is not None:
                                    self.pending_stop = None
                                    stop.completed.set()
                            self.event(
                                "control_stopped",
                                "Command connection lost; no automatic resume.",
                            )
                        attempted = False
                wait_s = self.settings.mobile.control_tick_s
                with self.lock:
                    if self.gate.expires_at:
                        lease_remaining_s = self.gate.expires_at - self.gate.clock()
                        wait_s = min(wait_s, max(0.0, lease_remaining_s))
                # An accepted update, release or Stop can still wake this wait.
                self.wake_control.wait(wait_s)
                self.wake_control.clear()
        finally:
            if attempted:
                try:
                    self.device.send_command(
                        PuppyActionCommand.clamped(self.settings.motion)
                    )
                except (OSError, ValueError, RuntimeError):
                    pass

    def request_control_recovery(self) -> dict:
        """One zero-only request; never queue motion or restore old authority."""
        with self.lock:
            if not isinstance(self.device, RelayRobot) or not self.motion_enabled:
                raise AssistantError("RECOVERY_UNSUPPORTED", "This backend does not support physical connection recovery.")
            if self.control_recovery["state"] in {"pending", "checking"}:
                return dict(self.control_recovery)
            self.stop("transport_recovery")
            self.control_recovery = {"state": "pending", "at": utc_now(), "error": None}
            self.recovery_requested.set()
            self.event("control_recovery_requested", "Zero-only physical transport recovery requested; authority revoked.")
        self.wake_control.set()
        return dict(self.control_recovery)

    def _recover_control(self) -> None:
        # Same worker owns all command I/O, including recovery. No concurrent
        # Stop socket or old held command can overtake this replacement channel.
        with self.lock:
            self.control_recovery = {"state": "checking", "at": utc_now(), "error": None}
        try:
            self.device.recover_control()
        except (OSError, ValueError, RuntimeError) as error:
            with self.lock:
                self.last_ack_at = None
                self.motion_stopped.clear()
                self.control_recovery = {"state": "failed", "at": utc_now(), "error": type(error).__name__}
                self.event("control_recovery_failed", "Zero acknowledgement failed: " + type(error).__name__)
        else:
            with self.lock:
                self.last_sent = PuppyActionCommand.clamped(self.settings.motion)
                self.last_ack_at = utc_now()
                # A stop submitted during recovery still needs its own send.
                if self.pending_stop is None:
                    self.motion_stopped.set()
                    self.zero_requested.clear()
                self.control_recovery = {"state": "succeeded", "at": utc_now(), "error": None}
                self.event("control_recovered", "Zero acknowledged on new connection. Explicit Arm required; physical stopping unmeasured.")
        finally:
            self.recovery_requested.clear()

    def arm(
        self, owner: str, challenge: str, frame_id: str, motion_generation=None, *,
        session: str | None = None, delegated_by: str | None = None,
        delegation_deadline: float | None = None,
    ) -> dict:
        with self.lock:
            if self.enrollment_active.is_set():
                raise AssistantError("ENROLLMENT_STATIONARY_ONLY", "Pause object registration before arming motion.")
            if (
                motion_generation is not None
                and motion_generation != self.motion_generation
            ):
                raise AssistantError(
                    "SEARCH_AUTHORITY_REVOKED",
                    "Stop, restart or transport failure revoked this search; start a new task.",
                )
            if self.pending_stop is not None or (
                self.settings.mobile.continuous_drive and not self.motion_stopped.is_set()
            ):
                raise AssistantError("STOP_UNCONFIRMED", "Wait for zero acknowledgement before arming.")
            if self.tracking_feed:
                from teach_and_find.storage import EvidenceStore
                from teach_and_find.tracking.service import ACTIVE

                with EvidenceStore(self.settings.assistant.data_dir) as store:
                    if store.db.execute(
                        "SELECT 1 FROM tracking_sessions WHERE status IN (?,?,?,?,?)",
                        ACTIVE,
                    ).fetchone():
                        raise AssistantError(
                            "TRACKING_STATIONARY_ONLY",
                            "Stop tracking before arming motion.",
                        )
            self.frame(frame_id, require_fresh=True)
            if delegation_deadline is not None and time.monotonic() >= delegation_deadline:
                raise SearchOwnerSessionEnded()
            epoch = self.gate.arm(owner, challenge, ready=self._ready())
            self.last_motion_grant = MotionGrant(
                owner, session=session, delegated_by=delegated_by,
                delegation_deadline=delegation_deadline,
            )
            self.current_control_trace = None
            if not self.settings.mobile.continuous_drive:
                self.motion_stopped.clear()
            self.event("control_armed", "Manual control session acquired.")
            self.wake_control.set()
            return {
                "epoch": epoch,
                "lease_s": self.settings.mobile.command_lease_s,
                "ack_host_monotonic_ms": self.gate.clock() * 1000,
            }

    def _delegation_expired(self, owner: str) -> bool:
        grant = self.last_motion_grant
        return (
            grant is not None
            and grant.owner == owner
            and grant.delegation_deadline is not None
            and time.monotonic() >= grant.delegation_deadline
        )

    def drive(self, owner: str, payload: dict) -> None:
        with self.lock:
            if self._delegation_expired(owner):
                error = SearchOwnerSessionEnded()
                self.stop_owned(owner, error.stop_reason)
                self.control_trace.reject(owner, payload, error.code, str(error), self.gate.reason)
                raise error
            previous_owner = self.gate.owner
            challenge_age = self.gate.challenge_age(payload["challenge"])
            frame_age = None
            try:
                frame, _ = self.frame(payload["frame_id"], require_fresh=True)
                frame_age = frame.age()
                self.gate.drive(
                    owner,
                    payload["epoch"],
                    payload["sequence"],
                    payload["challenge"],
                    payload["forward"],
                    payload["turn"],
                    ready=self._ready(),
                )
            except AssistantError as error:
                logging.getLogger(__name__).warning(
                    "drive_rejected code=%s challenge_age_s=%s challenge_limit_s=%.3f frame_age_s=%s",
                    error.code, challenge_age, self.gate.drive_challenge_s, frame_age,
                )
                self.event("control_rejected", f"{error.code}: {error}")
                if self.gate.owner == owner:
                    self.gate.stop("rejected_" + error.code.lower())
                self.control_trace.reject(owner, payload, error.code, str(error), self.gate.reason)
                if previous_owner is not None and self.gate.owner is None:
                    self.motion_generation = str(uuid4())
                    # Expiry can happen inside gate.drive(), before the sender
                    # loop observes the transition. Preserve that actual cause.
                    self.event("control_stopped", self.gate.reason)
                self.wake_control.set()
                raise
            self.current_control_trace = self.control_trace.accept(
                owner, payload, self.gate.command, self.motion_observation()
            )
            self.motion_stopped.clear()
            if self.telemetry_sink:
                self.telemetry_sink("command", self.control_trace.latest(owner), payload["frame_id"])
            if self.audit_sink:
                self.audit_sink("command_accepted", {
                    "frame_id": payload["frame_id"], "forward": payload["forward"],
                    "turn": payload["turn"], "command": asdict(self.gate.command),
                    "ack_meaning": "host_accepted_not_measured_motion",
                })
        self.wake_control.set()

    def release(self, owner: str, payload: dict) -> None:
        if not self.settings.mobile.continuous_drive:
            raise AssistantError("INVALID_MESSAGE", "This profile does not support continuous Drive release.")
        with self.lock:
            self.gate.release(owner, payload["epoch"], payload["sequence"])
            self.motion_stopped.clear()
            self.pending_release = self.control_trace.accept(owner, payload, self.gate.command)
            self.current_control_trace = None
            if self.audit_sink:
                self.audit_sink("drive_released", {"sequence": payload["sequence"]})
        self.wake_control.set()

    def stop(self, reason: str = "operator_stop") -> StopReceipt:
        with self.lock:
            if self.pending_stop is None:
                self.pending_stop = StopReceipt()
            receipt = self.pending_stop
            self.motion_stopped.clear()
            self.zero_requested.set()
            self.motion_generation = str(uuid4())
            self.gate.stop(reason)
            self.event("control_stopped", reason)
            if self.audit_sink:
                self.audit_sink("stop_requested", {"reason": reason})
        self.wake_control.set()
        return receipt

    def disarm_search_segment(self, owner: str):
        """Planned segment completion; global Stop still revokes the task epoch."""
        with self.lock:
            if self.gate.owner != owner:
                raise AssistantError(
                    "SEARCH_CONTROL_LOST",
                    "Only the current owner may finish a navigation segment.",
                )
            self.motion_stopped.clear()
            self.gate.stop("search_segment_complete")
            self.zero_requested.set()
            self.event(
                "control_stopped",
                "Search segment complete; inference requires acknowledged zero motion.",
            )
        self.wake_control.set()
        return self.motion_stopped

    def stop_owned(self, owner: str, reason: str = "operator_stop") -> bool:
        with self.lock:
            if self.gate.owner != owner:
                return False
            self.stop(reason)
            return True

    def stop_if_disarmed(self) -> StopReceipt:
        with self.lock:
            if self.gate.owner is not None:
                raise AssistantError("CONTROL_BUSY", "Another view has Drive control. Wait for it to disarm.")
            return self.stop()

    def disconnect(self, owner: str) -> None:
        self.stop_owned(owner, "operator_disconnected")

    def stop_session(self, session: str) -> None:
        with self.lock:
            grant = self.last_motion_grant
            if grant is not None and session in (grant.session, grant.delegated_by):
                self.stop_owned(grant.owner, "operator_signed_out")

    def status(self, owner: str | None = None, *, issue_challenge: bool = True) -> dict:
        with self.lock:
            frame = self.latest
            maintenance = self._maintenance_active()
            challenge = self.gate.challenge() if issue_challenge else None
            challenge_issued_ms = self.gate.challenges[-1][1] * 1000 if challenge else None
            return {
                "schema_version": 1,
                "server_time": utc_now(),
                "mode": self.device.mode,
                "connected": self.connected,
                "error": self.error,
                "camera": {
                    "available": self.connected and frame is not None,
                    "frame_id": frame.frame_id if frame else None,
                    "captured_at": frame.captured_at if frame else None,
                    "age_s": frame.age() if frame else None,
                    "max_age_s": self.settings.mobile.max_frame_age_s,
                    "freshness_verified": bool(frame and frame.freshness_verified),
                    "fresh": self.camera_frames.is_fresh(frame),
                    "provenance": frame.provenance if frame else {},
                },
                "control": {
                    "enabled": self.motion_enabled,
                    "profile": self.settings.edge_relay.control_profile if isinstance(self.device, RelayRobot) else None,
                    "profile_mismatch": self.connected and frame is not None and not self._matching_control_profile(),
                    "fault": getattr(self.device, "control_fault", None),
                    "recovery": dict(self.control_recovery),
                    "ready": not maintenance and self._ready() and not self.enrollment_active.is_set(),
                    "maintenance": maintenance,
                    "diagnostic_connection_id": owner,
                    "armed": self.gate.owner is not None,
                    "owned": self.gate.owner == owner and owner is not None,
                    "reason": self.gate.reason,
                    "challenge": challenge,
                    "challenge_issued_host_monotonic_ms": challenge_issued_ms,
                    "command": asdict(self.gate.command),
                    "last_ack_at": self.last_ack_at,
                    "stop_acknowledged": self.motion_stopped.is_set(),
                    "trace": self.control_trace.latest(owner),
                    "ack_meaning": "accepted_by_adapter_not_measured_motion",
                    "lease_s": self.settings.mobile.command_lease_s,
                    "challenge_window_s": self.settings.mobile.control_challenge_s,
                    "continuous_drive": self.settings.mobile.continuous_drive,
                    "drive_challenge_window_s": self.gate.drive_challenge_s,
                    "max_forward_cm_s": self.settings.mobile.manual_speed_cm_s,
                    "max_yaw_rad_s": self.settings.mobile.manual_yaw_rate_rad_s,
                    "drive_mode": self.settings.mobile.drive_mode,
                    "min_forward_cm_s": self.settings.mobile.manual_forward_min_cm_s,
                    "default_forward_cm_s": self.settings.mobile.manual_forward_default_cm_s,
                },
                "telemetry": {
                    "battery_percent": None,
                    "measured_pose": self.motion_observation(),
                    "reason": "diagnostic_only_not_control_feedback",
                },
                "events": list(self.events)[:20],
            }

    def close(self) -> None:
        self.stop("server_shutdown")
        self.stop_event.set()
        self.wake_control.set()
        for thread in self.threads:
            thread.join(timeout=3.0)
        if self.tracking_feed:
            self.tracking_feed.close()
        self.device.close()
