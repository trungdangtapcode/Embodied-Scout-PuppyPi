"""Bind a live map to the camera evidence that actually produced its pixels."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import math

import cv2
import numpy as np

from teach_and_find.camera import CameraFrame
from teach_and_find.errors import AssistantError


def _invalid(message: str) -> AssistantError:
    return AssistantError("WORLD_CAMERA_CALIBRATION", message)


@dataclass(frozen=True)
class Calibration:
    width: int
    height: int
    values: tuple[float, ...]

    def __post_init__(self):
        if (not 64 <= self.width <= 4096 or not 64 <= self.height <= 4096
                or len(self.values) not in (4, 8, 9, 12)
                or not all(map(math.isfinite, self.values))
                or min(self.values[:2]) <= 0
                or not 0 <= self.values[2] < self.width or not 0 <= self.values[3] < self.height):
            raise _invalid("Invalid image geometry, focal length, principal point or distortion.")

    def payload(self) -> dict:
        return {"width": self.width, "height": self.height, "calibration": list(self.values)}

    @property
    def revision(self) -> str:
        encoded = json.dumps(self.payload(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode()).hexdigest()

    def matches(self, payload: dict | None) -> bool:
        if not payload or self.width != payload.get("width") or self.height != payload.get("height"):
            return False
        # Checkpoints written before k3 was retained may have an implicit zero fifth term.
        other = tuple(payload.get("calibration") or ())
        return len(other) in (4, 8, 9, 12) and self.values + (0.,) * (12 - len(self.values)) == (
            other + (0.,) * (12 - len(other))
        )


def _physical_info(prov: dict, intr: dict) -> None:
    if (prov.get("ros_version") != 1 or intr.get("source") != "ros1_camera_info"
            or not prov.get("camera_id") or not prov.get("session_id")
            or not prov.get("ros_frame_id") or prov["ros_frame_id"] != intr.get("frame_id")
            or not str(prov.get("image_topic", "")).endswith("/image_raw")
            or not intr.get("topic") or prov.get("ros_stamp_ns") != intr.get("stamp_ns")
            or not str(prov.get("ros_stamp_ns")).isdigit() or int(prov["ros_stamp_ns"]) <= 0
            or intr.get("distortion_model") != "plumb_bob"
            or not isinstance(intr.get("D"), list) or len(intr["D"]) != 5):
        reason = prov.get("calibration_error") or "missing or mismatched CameraInfo"
        raise _invalid(f"Raw image needs matching ROS CameraInfo ({reason}). Check the camera relay.")


def calibration_for(sample: CameraFrame, shape: tuple, *, physical: bool) -> Calibration | None:
    prov = sample.provenance
    intr = prov.get("intrinsics") or {}
    if not isinstance(intr, dict):
        raise _invalid("Malformed camera intrinsics.")
    if physical:
        _physical_info(prov, intr)
    elif not intr:
        return None
    if (intr.get("height"), intr.get("width")) != shape[:2]:
        raise _invalid("CameraInfo dimensions differ from the decoded JPEG.")
    if intr.get("distortion_model") not in (None, "", "plumb_bob", "rational_polynomial"):
        raise _invalid("Unsupported lens model.")
    try:
        k = tuple(map(float, intr["K"]))
        d = tuple(map(float, intr.get("D", [])))
    except (KeyError, TypeError, ValueError, OverflowError) as err:
        raise _invalid("Malformed camera matrix or distortion.") from err
    if len(k) != 9 or (k[1], k[3], *k[6:]) != (0., 0., 0., 0., 1.):
        raise _invalid("Unsupported camera projection matrix.")
    return Calibration(shape[1], shape[0], (k[0], k[4], k[2], k[5], *d))


@dataclass(frozen=True)
class CameraInput:
    sample: CameraFrame
    jpeg: bytes
    rgb: np.ndarray
    calibration: Calibration | None
    physical: bool

    @classmethod
    def read(cls, robot) -> CameraInput:
        if robot is None:
            raise AssistantError("CAMERA_UNAVAILABLE", "No local camera available.")
        sample, jpeg = robot.frame(require_fresh=True)
        bgr = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR) if jpeg else None
        if bgr is None:
            raise AssistantError("CAMERA_UNAVAILABLE", "Cannot decode the current camera JPEG.")
        mode = getattr(getattr(robot, "device", None), "mode", None)
        physical = mode == "physical" or sample.provenance.get("ros_version") == 1
        calibration = calibration_for(sample, bgr.shape, physical=physical)
        if mode == "simulation" and calibration is None:
            raise _invalid("Simulator camera intrinsics unavailable.")
        return cls(sample, jpeg, cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), calibration, physical)

    @property
    def timestamp(self) -> float:
        if self.physical:
            return int(self.sample.provenance["ros_stamp_ns"]) / 1e9
        value = self.sample.captured_at
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return value.timestamp() if isinstance(value, datetime) else float(value)

    def source(self) -> dict:
        p = self.sample.provenance
        return {
            "frame_id": self.sample.frame_id, "camera_id": p.get("camera_id"),
            "relay_session": p.get("session_id"), "robot_id": p.get("robot_id"),
            "ros_stamp_ns": p.get("ros_stamp_ns"), "ros_frame_id": p.get("ros_frame_id"),
            "image_topic": p.get("image_topic"), "camera_info_topic": (p.get("intrinsics") or {}).get("topic"),
            "calibration_sha256": self.calibration.revision if self.calibration else None,
        }

    def check_map(self, worker: dict) -> None:
        raw = worker.get("raw_intrinsics")
        if self.physical and not raw:
            raise _invalid("The worker must report the raw map calibration. Update the worker or create a map.")
        if raw and self.calibration and not self.calibration.matches(raw):
            raise _invalid("The live camera calibration differs from this map. Use a compatible map.")
