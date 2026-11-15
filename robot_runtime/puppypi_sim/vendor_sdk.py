"""Original SDK target transport; no project gait or inverse kinematics."""

import json
import math
import socket
import struct
import threading
import time
import xml.etree.ElementTree as ET

from .gait import JointTargets, LocomotionFault


def receive(sock, count):
    data = bytearray()
    while len(data) < count:
        part = sock.recv(count - len(data))
        if not part:
            raise ConnectionError("Original SDK worker disconnected")
        data.extend(part)
    return bytes(data)


class VendorSdkBackend:
    method = "original_hiwonder_arm_sdk_and_original_joint_mapping_qemu_v1"

    def __init__(self, config, urdf):
        self.config = config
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
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(config["vendor_sdk_io_timeout_s"])
        self.sock.connect(config["vendor_sdk_socket"])
        self.metadata = self.rpc({"op": "metadata"})
        if (self.metadata.get("protocol_version") != 3
                or self.metadata["sdk_sha256"] != config["vendor_sdk_sha256"]
                or self.metadata["driver_sha256"] != config["vendor_sdk_driver_sha256"]
                or self.metadata["method"] != self.method
                or self.metadata.get("profile_key") != config["vendor_sdk_profile"]
                or self.metadata.get("callback") != config["vendor_sdk_callback"]
                or self.metadata.get("board_sha256") != config["vendor_sdk_board_sha256"]
                or self.metadata.get("servo_policy", {}).get("method") != config["vendor_sdk_servo_policy"]):
            self.sock.close()
            raise LocomotionFault("ORIGINAL_SDK_IDENTITY_MISMATCH")
        self.session = self.metadata["initial"]["session"]
        self.names = set(self.metadata["initial"]["positions"])
        if len(self.names) != 8:
            raise LocomotionFault("ORIGINAL_SDK_JOINT_LAYOUT_INVALID")
        self.last_sequence = 0
        self.pending = None
        self.replacements = 0
        self.velocity = (0., 0.)
        self.halt_pending = False
        self.work = {"active": False, "command": None, "force_halt": False}
        self.ready = False
        self.fault = None
        self.started = time.monotonic()
        self.sim_elapsed = 0.
        self.wall_started = None
        self.clock_ratio = None
        self.latest = None
        self.rpc_max_s = 0.

    def rpc(self, payload):
        body = json.dumps({"version": 3,
                           "deadline_monotonic": time.monotonic() + self.config["vendor_sdk_io_timeout_s"],
                           **payload}, allow_nan=False).encode()
        with self.io:
            self.sock.sendall(struct.pack("!I", len(body)) + body)
            size = struct.unpack("!I", receive(self.sock, 4))[0]
            if not 0 < size <= 32768:
                raise LocomotionFault("INVALID_SDK_RESPONSE_LENGTH")
            response = json.loads(receive(self.sock, size))
        if response.get("ok") is not True:
            raise LocomotionFault("ORIGINAL_SDK_REQUEST_FAILED")
        return response["value"]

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
        self.velocity = forward_m_s, yaw_rad_s
        with self.intent:
            active = any(self.velocity)
            pending = self.pending
            if not active and pending is not None and any((pending["x_cm_s"], pending["yaw_rad_s"])):
                pending = None
            self.work = {"active": bool(active), "command": pending, "force_halt": self.halt_pending}
            self.pending = None
            self.halt_pending = False

    def request_halt(self):
        with self.intent:
            self.pending = None
            self.halt_pending = True

    def stop(self):
        # Nonblocking domain revocation. Next control tick sends zero; the
        # original worker independently halts on a missing heartbeat in 300 ms.
        self.request_halt()
        self.velocity = (0., 0.)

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
                "max_sdk_rpc_s": self.rpc_max_s, "sim_to_wall_ratio": self.clock_ratio}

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
                if not .75 <= self.clock_ratio <= 1.25:
                    raise LocomotionFault("ORIGINAL_SDK_WALL_SIM_CLOCK_ENVELOPE_EXCEEDED")
            work = self.work
            active = work["active"]
            if work["force_halt"] and work["command"] is None:
                active = False
            started = time.monotonic()
            sample = self.rpc({"op": "sample", **work, "active": bool(active)})
            received = time.monotonic()
            self.rpc_max_s = max(self.rpc_max_s, received - started)
            if sample["session"] != self.session or sample["sequence"] <= self.last_sequence:
                raise LocomotionFault("ORIGINAL_SDK_SOURCE_IDENTITY_INVALID")
            age = received - sample["snapshot_monotonic"]
            if not 0 <= age <= self.config["vendor_sdk_target_max_age_s"]:
                raise LocomotionFault("ORIGINAL_SDK_TARGET_SNAPSHOT_STALE")
            positions = sample["positions"]
            if set(positions) != self.names or not all(math.isfinite(v) for v in positions.values()):
                raise LocomotionFault("ORIGINAL_SDK_TARGETS_INVALID")
            if any(not self.limits[n][0] <= value <= self.limits[n][1] for n, value in positions.items()):
                raise LocomotionFault("ORIGINAL_SDK_TARGET_OUTSIDE_ACTUAL_URDF_LIMITS")
            if not self.names <= set(measured_joints):
                raise LocomotionFault("ORIGINAL_SDK_FEEDBACK_JOINTS_MISSING")
            if not self.ready:
                self.ready = all(abs(measured_joints[n] - v) <= self.config["joint_ready_tolerance_rad"]
                                 for n, v in positions.items())
                if not self.ready and received - self.started > 8:
                    raise LocomotionFault("ORIGINAL_SDK_INITIAL_STANCE_NOT_REACHED")
            self.last_sequence = sample["sequence"]
            self.latest = sample
            return JointTargets(positions, self.method, bool(active))
        except (OSError, ValueError, KeyError, RuntimeError) as error:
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
