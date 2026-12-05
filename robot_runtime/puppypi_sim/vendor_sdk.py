"""Original SDK target transport; no project gait or inverse kinematics."""

import json
import math
import os
import socket
import struct
import threading
import time
import xml.etree.ElementTree as ET

from .gait import JointTargets, LocomotionFault
from .sdk_timing import SdkReceiveTrace
from .sdk_wire import FrameTimeout, read_frame


class SdkRpcTimeout(LocomotionFault):
    def __init__(self, stage, deadline_monotonic, request_sent_monotonic, elapsed_s):
        super().__init__("timed out")
        self.stage = stage
        self.deadline_monotonic = deadline_monotonic
        self.request_sent_monotonic = request_sent_monotonic
        self.elapsed_s = elapsed_s


class VendorSdkBackend:
    method = "original_hiwonder_arm_sdk_and_original_joint_mapping_qemu_v1"
    minimum_clock_ratio = .75
    maximum_clock_ratio = 1.25

    def __init__(self, config, urdf):
        self.config = config
        self.trace_rpc = os.environ.get("PUPPYPI_SDK_RPC_TRACE") == "1"
        self.last_halt_rpc = None
        if urdf is None:
            raise LocomotionFault("ORIGINAL_SDK_REQUIRES_ACTUAL_MODEL_LIMITS")
        model = ET.fromstring(urdf)
        expected = {leg + "_joint" + str(i) for leg in ("rf", "lf", "rb", "lb") for i in (1, 2)}
        self.limits = {}
        for joint in model.findall("joint"):
            if joint.attrib["name"] in expected:
                limit = joint.find("limit")
                self.limits[joint.attrib["name"]] = (float(limit.attrib["lower"]), float(limit.attrib["upper"]))
        if set(self.limits) != expected:
            raise LocomotionFault("ORIGINAL_SDK_MODEL_JOINT_LIMITS_MISSING")
        self.io = threading.Lock()
        self.intent = threading.Lock()
        self.sock = self.connect()
        try:
            self.metadata = self.rpc({"op": "metadata"})
            self.validate_metadata(self.metadata)
            self.session = self.metadata["initial"]["session"]
            self.names = set(self.metadata["initial"]["positions"])
            if self.names != expected:
                raise LocomotionFault("ORIGINAL_SDK_JOINT_LAYOUT_INVALID")
        except (OSError, ValueError, KeyError, RuntimeError):
            self.sock.close()
            raise
        self.last_sequence = 0
        self.pending = None
        self.replacements = 0
        self.halt_pending = False
        self.pending_halt_id = None
        self.confirmed_halt = None
        self.last_published_stop_target = None
        self.last_fully_refreshed_stop_target = None
        self.last_changed_stop_target = None
        self.work = {"active": False, "command": None, "force_halt": False}
        self.ready = False
        self.fault = None
        self.started = time.monotonic()
        self.sim_elapsed = 0.
        self.wall_started = None
        self.clock_ratio = None
        self.last_clock_fault = None
        self.latest = None
        self.rpc_max_s = 0.
        self.rpc_failure = None
        self.recoverable = False

    def connect(self):
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.settimeout(self.config["vendor_sdk_io_timeout_s"])
            sock.connect(self.config["vendor_sdk_socket"])
        except OSError:
            sock.close()
            raise
        return sock

    def validate_metadata(self, metadata):
        cfg = self.config
        if (metadata.get("protocol_version") != 3
                or metadata.get("sdk_sha256") != cfg["vendor_sdk_sha256"]
                or metadata.get("driver_sha256") != cfg["vendor_sdk_driver_sha256"]
                or metadata.get("method") != self.method
                or metadata.get("profile_key") != cfg["vendor_sdk_profile"]
                or metadata.get("callback") != cfg["vendor_sdk_callback"]
                or metadata.get("board_sha256") != cfg["vendor_sdk_board_sha256"]
                or metadata.get("servo_policy", {}).get("method") != cfg["vendor_sdk_servo_policy"]):
            raise LocomotionFault("ORIGINAL_SDK_IDENTITY_MISMATCH")

    def rpc(self, payload):
        with self.io:
            trace = SdkReceiveTrace() if self.trace_rpc else None
            halt_started_unix_ns = time.time_ns() if trace and payload.get("force_halt") is True else None
            started = time.monotonic()
            deadline = started + self.config["vendor_sdk_io_timeout_s"]
            body = json.dumps({"version": 3, "deadline_monotonic": deadline, **payload}, allow_nan=False).encode()
            if trace:
                trace.mark("rpc_started", started)
                trace.mark("request_encoded")
            stage = "send"
            sent = None
            try:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise socket.timeout()
                self.sock.settimeout(remaining)
                if trace:
                    trace.mark("send_started")
                self.sock.sendall(struct.pack("!I", len(body)) + body)
                sent = time.monotonic()
                if trace:
                    trace.mark("send_completed", sent)
                if sent >= deadline:
                    stage = "request_send_late"
                    raise socket.timeout()
                stage = "response_received_late"
                if trace:
                    trace.begin_wait()
                response_body = read_frame(self.sock, deadline, on_header=trace.header if trace else None)
                received = time.monotonic()
                if trace:
                    trace.mark("frame_complete", received)
                if received > deadline:
                    raise socket.timeout()
                stage = "response_decode"
                response = json.loads(response_body)
                decoded = time.monotonic()
                if trace:
                    trace.mark("decoded", decoded)
                if decoded > deadline:
                    raise socket.timeout()
            except (FrameTimeout, socket.timeout) as error:
                failed = time.monotonic()
                if isinstance(error, FrameTimeout):
                    stage = "response_" + error.stage
                if trace:
                    print(json.dumps(trace.failure(stage, deadline, sent, failed)), flush=True)
                raise SdkRpcTimeout(stage, deadline, sent, failed - started) from error
            if response.get("ok") is not True:
                raise LocomotionFault("ORIGINAL_SDK_REQUEST_FAILED")
            value = response["value"]
            if halt_started_unix_ns is not None:
                self.last_halt_rpc = {
                    "sdk_snapshot_sequence": value["sequence"],
                    "rpc_started_unix_ns": halt_started_unix_ns,
                    "deadline_monotonic": deadline,
                    "request_sent_monotonic": sent,
                    "marks": trace.marks,
                }
            return value

    def validate_sample(self, sample, received):
        if sample["session"] != self.session or sample["sequence"] <= self.last_sequence:
            raise LocomotionFault("ORIGINAL_SDK_SOURCE_IDENTITY_INVALID")
        if sample.get("fault"):
            raise LocomotionFault("ORIGINAL_SDK_WORKER_FAULT: " + sample["fault"])
        if not 0 <= received - sample["snapshot_monotonic"] <= self.config["vendor_sdk_target_max_age_s"]:
            raise LocomotionFault("ORIGINAL_SDK_TARGET_SNAPSHOT_STALE")
        positions = sample["positions"]
        if set(positions) != self.names or not all(math.isfinite(v) for v in positions.values()):
            raise LocomotionFault("ORIGINAL_SDK_TARGETS_INVALID")
        if any(not self.limits[n][0] <= value <= self.limits[n][1] for n, value in positions.items()):
            raise LocomotionFault("ORIGINAL_SDK_TARGET_OUTSIDE_ACTUAL_URDF_LIMITS")
        return positions

    def recover_stopped(self):
        """Single SDK loop owner, new socket, no replay of the timed-out request."""
        if not self.recoverable:
            raise LocomotionFault("SDK_RECOVERY_UNSUPPORTED")
        self.recoverable = False
        self.sock = self.connect()
        try:
            metadata = self.rpc({"op": "metadata"})
            self.validate_metadata(metadata)
            if metadata["initial"]["session"] != self.session:
                raise LocomotionFault("ORIGINAL_SDK_WORKER_CHANGED")
            started = time.monotonic()
            sample = self.rpc({"op": "halt"})
            received = time.monotonic()
            self.validate_sample(sample, received)
            previous_stop = self.latest["stop_count"] if self.latest else 0
            if sample["snapshot_monotonic"] < started or sample["stop_count"] <= previous_stop:
                raise LocomotionFault("ORIGINAL_SDK_STOP_UNCONFIRMED")
        except (OSError, ValueError, KeyError, RuntimeError):
            self.sock.close()
            raise
        with self.intent:
            self.pending = None
            self.work = {"active": False, "command": None, "force_halt": False}
        self.latest = sample
        self.last_sequence = sample["sequence"]
        self.fault = None
        self.ready = False
        self.started = received
        self.sim_elapsed = 0.
        self.wall_started = None
        self.clock_ratio = None
        self.last_clock_fault = None

    def accept_command(self, source_id, forward_m_s, yaw_rad_s):
        # Admission belongs to MotionAuthority. Retain its actual source ID,
        # not a new command fabricated on each physics tick.
        with self.intent:
            if self.pending is not None:
                self.replacements += 1
            self.pending = {"source_id": source_id, "x_cm_s": forward_m_s * 100,
                            "yaw_rad_s": yaw_rad_s}

    def command(self, forward_m_s, yaw_rad_s, received_monotonic):
        if not all(math.isfinite(v) for v in (forward_m_s, yaw_rad_s, received_monotonic)):
            raise LocomotionFault("NONFINITE_SDK_COMMAND")
        if abs(forward_m_s) > self.config["maximum_forward_m_s"] or abs(yaw_rad_s) > self.config["maximum_yaw_rad_s"]:
            raise LocomotionFault("SDK_COMMAND_OUT_OF_RANGE")
        with self.intent:
            active = any((forward_m_s, yaw_rad_s))
            pending = self.pending
            if not active and pending is not None and any((pending["x_cm_s"], pending["yaw_rad_s"])):
                pending = None
            if self.halt_pending:
                # The stop sample takes this tick. Keep a fresh epoch's intent for the next one.
                self.pending = pending
                return
            self.work = {"active": active, "command": pending, "force_halt": False}
            self.pending = None

    def claim_work(self):
        """Commit one SDK request after honoring any halt admitted since staging."""
        with self.intent:
            if not self.halt_pending:
                return self.work, None
            self.work = {"active": False, "command": None, "force_halt": True}
            halt_id = self.pending_halt_id
            self.pending_halt_id = None
            self.halt_pending = False
            return self.work, halt_id

    def request_halt(self, receipt_id=None):
        with self.intent:
            self.pending = None
            self.halt_pending = True
            if receipt_id is not None:
                self.pending_halt_id = receipt_id

    def has_pending_halt(self):
        with self.intent:
            return self.halt_pending

    def stop(self):
        # Nonblocking domain revocation. Next control tick sends zero; the
        # original worker independently halts on a missing heartbeat in 300 ms.
        self.request_halt()

    def record_stop_target_publication(self, *, stop_advance_ms=0.):
        if not self.latest:
            return
        event = self.latest.get("last_motion_stop")
        count = event.get("stop_count") if isinstance(event, dict) else None
        if type(count) is not int or not 0 < count <= self.latest["stop_count"]:
            return
        first = not self.last_published_stop_target or self.last_published_stop_target["stop_count"] < count
        positions = self.latest["positions"]
        previous = self.last_changed_stop_target
        changed = first or previous is None or previous["joint_positions_rad"] != positions
        already_refreshed = (self.last_fully_refreshed_stop_target is not None and
                             self.last_fully_refreshed_stop_target["stop_count"] >= count)
        if not changed and already_refreshed:
            return
        accepted_times = self.latest.get("accepted_pulse_monotonic_by_joint")
        after = event.get("callback_returned_monotonic")
        refreshed = (
            not already_refreshed and isinstance(accepted_times, dict) and accepted_times.keys() == positions.keys() and
            isinstance(after, (int, float)) and
            all(isinstance(stamp, (int, float)) and stamp > after for stamp in accepted_times.values())
        )
        if not changed and not refreshed:
            return
        policy = self.latest.get("servo_policy")
        publication = {
            "sdk_session": self.latest["session"],
            "stop_count": count,
            "sdk_snapshot_sequence": self.latest["sequence"],
            "pulse_sequence": policy.get("pulse_sequence") if isinstance(policy, dict) else None,
            "published_unix_ns": time.time_ns(),
            "published_monotonic": time.monotonic(),
            "started_before_regular_tick_ms": stop_advance_ms,
            "joint_positions_rad": dict(positions),
            "accepted_pulse_monotonic_by_joint": accepted_times,
            "accepted_pulse_duration_s_by_joint": self.latest.get("accepted_pulse_duration_s_by_joint"),
        }
        if first:
            if self.last_halt_rpc and self.last_halt_rpc["sdk_snapshot_sequence"] == self.latest["sequence"]:
                publication["halt_rpc"] = self.last_halt_rpc
            self.last_published_stop_target = publication
        if refreshed:
            self.last_fully_refreshed_stop_target = publication
        if changed:
            self.last_changed_stop_target = publication

    def status(self):
        return {"method": self.method, "ready": self.ready and not self.fault,
                "fault": self.fault, "sdk_sha256": self.metadata["sdk_sha256"],
                "driver_sha256": self.metadata["driver_sha256"], "native_x86_port": False,
                "profile": self.metadata["profile"],
                "profile_key": self.metadata["profile_key"],
                "callback": self.metadata["callback"],
                "servo_policy": self.latest.get("servo_policy") if self.latest else self.metadata["servo_policy"],
                "board_sha256": self.metadata["board_sha256"],
                "latest_sdk_target": ({**{k: self.latest[k] for k in (
                    "session", "sequence", "snapshot_monotonic", "timestamp_basis",
                    "command_count", "stop_count")},
                    "age_s": time.monotonic() - self.latest["snapshot_monotonic"]} if self.latest else None),
                "intent_replacements": self.replacements,
                "confirmed_halt": self.confirmed_halt,
                "last_motion_stop": self.latest.get("last_motion_stop") if self.latest else None,
                "last_published_stop_target": self.last_published_stop_target,
                "last_fully_refreshed_stop_target": self.last_fully_refreshed_stop_target,
                "last_changed_stop_target": self.last_changed_stop_target,
                "max_sdk_rpc_s": self.rpc_max_s, "sim_to_wall_ratio": self.clock_ratio,
                "last_clock_fault": self.last_clock_fault,
                "last_rpc_timeout": self.rpc_failure}

    def step(self, elapsed_sim_s, measured_joints, feedback_age_s, now_monotonic):
        try:
            if self.fault:
                raise LocomotionFault(self.fault)
            if not 0 < elapsed_sim_s <= self.config["maximum_step_s"]:
                raise LocomotionFault("SDK_SIMULATION_STEP_INVALID")
            if not 0 <= feedback_age_s <= self.config["feedback_timeout_s"]:
                raise LocomotionFault("SDK_JOINT_FEEDBACK_STALE")
            if self.wall_started is None:
                self.wall_started = now_monotonic
            self.sim_elapsed += elapsed_sim_s
            wall_elapsed = now_monotonic - self.wall_started
            if wall_elapsed >= 1:
                self.clock_ratio = self.sim_elapsed / wall_elapsed
                if not self.minimum_clock_ratio <= self.clock_ratio <= self.maximum_clock_ratio:
                    self.last_clock_fault = {
                        "ratio": self.clock_ratio,
                        "sim_elapsed_s": self.sim_elapsed,
                        "wall_elapsed_s": wall_elapsed,
                        "minimum_ratio": self.minimum_clock_ratio,
                        "maximum_ratio": self.maximum_clock_ratio,
                    }
                    print(json.dumps({"event": "sdk_clock_envelope_failed", **self.last_clock_fault}), flush=True)
                    raise LocomotionFault("ORIGINAL_SDK_WALL_SIM_CLOCK_ENVELOPE_EXCEEDED")
            work, halt_id = self.claim_work()
            active = work["active"]
            previous_stop = self.latest["stop_count"] if self.latest else 0
            started = time.monotonic()
            sample = self.rpc({"op": "sample", **work, "include_diagnostics": False})
            received = time.monotonic()
            self.rpc_max_s = max(self.rpc_max_s, received - started)
            positions = self.validate_sample(sample, received)
            if not self.names <= set(measured_joints):
                raise LocomotionFault("ORIGINAL_SDK_FEEDBACK_JOINTS_MISSING")
            if not self.ready:
                self.ready = all(abs(measured_joints[n] - v) <= self.config["joint_ready_tolerance_rad"]
                                 for n, v in positions.items())
                if not self.ready and received - self.started > 8:
                    raise LocomotionFault("ORIGINAL_SDK_INITIAL_STANCE_NOT_REACHED")
            confirmed_halt = work["force_halt"]
            if confirmed_halt and (active or work["command"] is not None or
                                   sample["snapshot_monotonic"] < started or sample["stop_count"] <= previous_stop):
                raise LocomotionFault("ORIGINAL_SDK_STOP_UNCONFIRMED")
            self.last_sequence = sample["sequence"]
            self.latest = sample
            if halt_id is not None:
                self.confirmed_halt = {
                    "request_id": halt_id,
                    "session": sample["session"],
                    "sequence": sample["sequence"],
                    "stop_count": sample["stop_count"],
                }
            return JointTargets(positions, self.method, bool(active), halt_confirmed=confirmed_halt)
        except (OSError, ValueError, KeyError, RuntimeError) as error:
            self.recoverable = isinstance(error, SdkRpcTimeout)
            if self.recoverable:
                self.rpc_failure = {"stage": error.stage, "elapsed_s": error.elapsed_s,
                                    "deadline_monotonic": error.deadline_monotonic,
                                    "request_sent_monotonic": error.request_sent_monotonic,
                                    "limit_s": self.config["vendor_sdk_io_timeout_s"]}
            self.fault = str(error)
            self.ready = False
            self.stop()
            self.sock.close()
            raise LocomotionFault("ORIGINAL_SDK_FAILED: " + str(error)) from error

    def close(self):
        try:
            self.rpc({"op": "halt"})
        except (OSError, ValueError, RuntimeError):
            pass
        self.sock.close()
