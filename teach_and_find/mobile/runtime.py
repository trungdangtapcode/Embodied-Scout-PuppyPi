"""Independent camera and command workers shared by every mobile session."""

from __future__ import annotations

from collections import OrderedDict, deque
from dataclasses import asdict, replace
import logging
import threading
import time
from uuid import uuid4

import cv2

from teach_and_find.camera import CameraFrame
from teach_and_find.config import Settings
from teach_and_find.control import ControlGate
from teach_and_find.library import utc_now
from teach_and_find.mission import PuppyActionCommand
from teach_and_find.mobile.devices import MockRobot, RelayRobot, RobotDevice
from teach_and_find.storage import AssistantError


class OperatorRuntime:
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
        self.recovery_requested = threading.Event()
        self.control_recovery = {"state": "idle", "at": None, "error": None}
        self.enrollment_active = threading.Event()
        self.frames: OrderedDict[str, tuple[CameraFrame, bytes]] = OrderedDict()
        self.events: deque[dict] = deque(maxlen=settings.mobile.event_limit)
        self.latest: CameraFrame | None = None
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
        self.tracking_feed = None
        if settings.tracking.enabled:
            from teach_and_find.tracking_service import TrackingFeed

            self.tracking_feed = TrackingFeed(settings)
        self.event("console_ready", "Operator console initialized.")

    @property
    def motion_enabled(self) -> bool:
        return (
            self.device.mode == "synthetic"
            or self.settings.mobile.allow_physical_motion
        )

    def event(self, kind: str, message: str) -> None:
        with self.lock:
            record = {"id": str(uuid4()), "at": utc_now(), "kind": kind, "message": message}
            self.events.appendleft(record)
            if self.telemetry_sink:
                frame_id = self.latest.frame_id if self.latest else None
                jpeg = self.frames.get(frame_id, (None, None))[1]
                self.telemetry_sink("event", {**record, "frame_relation": "latest_known_at_event_receipt_not_causal_proof"}, frame_id, jpeg)

    def frame_window(self, frame_id: str) -> list[CameraFrame]:
        """Freeze a bounded same-session window ending at the displayed fresh frame."""
        with self.lock:
            end, _ = self.frame(frame_id, require_fresh=True)
            candidates = []
            for sample, _ in self.frames.values():
                if (
                    sample.provenance.get("camera_id"),
                    sample.provenance.get("session_id"),
                ) == (
                    end.provenance.get("camera_id"),
                    end.provenance.get("session_id"),
                ):
                    candidates.append(sample)
                if sample.frame_id == frame_id:
                    break
            return candidates[-self.settings.vision.max_frames :]

    def start(self) -> None:
        if self.tracking_feed:
            self.tracking_feed.start()
        for target in (self._camera_loop, self._control_loop):
            thread = threading.Thread(target=target, daemon=True)
            self.threads.append(thread)
            thread.start()

    def _fresh(self, frame: CameraFrame | None) -> bool:
        return bool(
            frame
            and frame.freshness_verified
            and frame.age() <= self.settings.mobile.max_frame_age_s
        )

    def _ready(self) -> bool:
        return (self.motion_enabled and self.connected and self._fresh(self.latest)
                and not getattr(self.device, "control_fault", None)
                and self.control_recovery["state"] not in {"pending", "checking", "failed"})

    def motion_observation(self):
        """Optional measured evidence; never used by authority or readiness."""
        return None

    def frame(
        self, frame_id: str | None = None, *, require_fresh: bool = False
    ) -> tuple[CameraFrame, bytes]:
        with self.lock:
            frame_id = frame_id or (self.latest.frame_id if self.latest else "")
            if frame_id not in self.frames:
                raise AssistantError(
                    "FRAME_UNAVAILABLE", "The camera frame is no longer available."
                )
            result = self.frames[frame_id]
            if require_fresh and not self._fresh(result[0]):
                logging.getLogger(__name__).warning(
                    "frame_rejected code=STALE_FRAME frame_id=%s age_s=%.3f max_age_s=%.3f verified=%s",
                    frame_id, result[0].age(), self.settings.mobile.max_frame_age_s,
                    result[0].freshness_verified,
                )
                raise AssistantError(
                    "STALE_FRAME", "A fresh, timestamped displayed frame is required."
                )
            return result

    def _camera_loop(self) -> None:
        while not self.stop_event.is_set():
            cycle_started = time.monotonic()
            try:
                sample = self.device.read_frame()
                if sample is None:
                    raise ValueError("No camera frame.")
                ok, encoded = cv2.imencode(
                    ".jpg",
                    sample.image,
                    [int(cv2.IMWRITE_JPEG_QUALITY), self.settings.mobile.jpeg_quality],
                )
                if not ok:
                    raise ValueError("Cannot encode camera frame.")
                sample = replace(sample, provenance={**sample.provenance,
                    "operator_encoding": {"codec": "jpeg", "quality": self.settings.mobile.jpeg_quality,
                                          "width": sample.image.shape[1], "height": sample.image.shape[0]}})
                with self.lock:
                    self.frames[sample.frame_id] = (sample, encoded.tobytes())
                    while len(self.frames) > self.settings.mobile.frame_buffer_size:
                        self.frames.popitem(last=False)
                    self.latest = sample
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
                    self.error = type(error).__name__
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
        try:
            while not self.stop_event.is_set():
                if self.recovery_requested.is_set():
                    self._recover_control()
                    attempted = False
                    continue
                with self.lock:
                    previous = self.gate.owner
                    command = self.gate.tick(ready=self._ready())
                    trace_token = self.current_control_trace if self.gate.owner else None
                    if previous and not self.gate.owner:
                        self.motion_generation = str(uuid4())
                        self.event("control_stopped", self.gate.reason)
                    # Monitoring alone never opens a command socket.
                    should_send = self.motion_enabled and (
                        self.gate.owner is not None
                        or attempted
                        or self.zero_requested.is_set()
                    )
                if should_send:
                    try:
                        self.device.send_command(command)
                        with self.lock:
                            self.last_sent = command
                            self.last_ack_at = utc_now()
                            self.control_trace.acknowledge(trace_token)
                            if not self.gate.owner and not any(
                                (
                                    command.vx_cm_s,
                                    command.vy_cm_s,
                                    command.yaw_rate_rad_s,
                                )
                            ):
                                self.motion_stopped.set()
                                self.zero_requested.clear()
                        # A stop can arrive while the transport is sending. Ensure
                        # the next iteration still transmits zero in that case.
                        attempted = bool(
                            command.vx_cm_s
                            or command.vy_cm_s
                            or command.yaw_rate_rad_s
                            or self.gate.owner
                        )
                    except (OSError, ValueError, RuntimeError):
                        with self.lock:
                            self.gate.stop("command_connection_lost")
                            self.motion_stopped.clear()
                            self.motion_generation = str(uuid4())
                            self.zero_requested.clear()
                            self.last_ack_at = None
                            self.event(
                                "control_stopped",
                                "Command connection lost; no automatic resume.",
                            )
                        attempted = False
                self.wake_control.wait(self.settings.mobile.control_tick_s)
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
                self.motion_stopped.set()
                self.zero_requested.clear()
                self.control_recovery = {"state": "succeeded", "at": utc_now(), "error": None}
                self.event("control_recovered", "Zero acknowledged on new connection. Explicit Arm required; physical stopping unmeasured.")
        finally:
            self.recovery_requested.clear()

    def arm(
        self, owner: str, challenge: str, frame_id: str, motion_generation=None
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
            if self.tracking_feed:
                from teach_and_find.storage import EvidenceStore
                from teach_and_find.tracking_service import ACTIVE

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
            epoch = self.gate.arm(owner, challenge, ready=self._ready())
            self.current_control_trace = None
            self.motion_stopped.clear()
            self.event("control_armed", "Manual control session acquired.")
            self.wake_control.set()
            return {"epoch": epoch, "lease_s": self.settings.mobile.command_lease_s}

    def drive(self, owner: str, payload: dict) -> None:
        with self.lock:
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
                    error.code, challenge_age, self.settings.mobile.control_challenge_s, frame_age,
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
            if self.telemetry_sink:
                self.telemetry_sink("command", self.control_trace.latest(owner), payload["frame_id"])
            if self.audit_sink:
                self.audit_sink("command_accepted", {
                    "frame_id": payload["frame_id"], "forward": payload["forward"],
                    "turn": payload["turn"], "command": asdict(self.gate.command),
                    "ack_meaning": "host_accepted_not_measured_motion",
                })
        self.wake_control.set()

    def stop(self, reason: str = "operator_stop") -> None:
        with self.lock:
            self.motion_stopped.clear()
            self.zero_requested.set()
            self.motion_generation = str(uuid4())
            self.gate.stop(reason)
            self.event("control_stopped", reason)
            if self.audit_sink:
                self.audit_sink("stop_requested", {"reason": reason})
        self.wake_control.set()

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

    def disconnect(self, owner: str) -> None:
        with self.lock:
            if self.gate.owner == owner:
                self.stop("operator_disconnected")

    def status(self, owner: str | None = None) -> dict:
        with self.lock:
            frame = self.latest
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
                    "fresh": self._fresh(frame),
                    "provenance": frame.provenance if frame else {},
                },
                "control": {
                    "enabled": self.motion_enabled,
                    "fault": getattr(self.device, "control_fault", None),
                    "recovery": dict(self.control_recovery),
                    "ready": self._ready() and not self.enrollment_active.is_set(),
                    "diagnostic_connection_id": owner,
                    "armed": self.gate.owner is not None,
                    "owned": self.gate.owner == owner and owner is not None,
                    "reason": self.gate.reason,
                    "challenge": self.gate.challenge(),
                    "command": asdict(self.gate.command),
                    "last_ack_at": self.last_ack_at,
                    "stop_acknowledged": self.motion_stopped.is_set(),
                    "trace": self.control_trace.latest(owner),
                    "ack_meaning": "accepted_by_adapter_not_measured_motion",
                    "lease_s": self.settings.mobile.command_lease_s,
                    "challenge_window_s": self.settings.mobile.control_challenge_s,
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
