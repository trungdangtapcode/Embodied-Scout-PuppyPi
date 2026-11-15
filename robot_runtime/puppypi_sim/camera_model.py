"""Source-bound camera calibration and original OpenCV Brown-model remapping.

Gazebo renders an ideal image using K. OpenCV maps distorted output pixels into
that image using the acquired K/D. This is a project sensor adapter; mount pose,
exposure, noise and the physical calibration's current validity are unverified.
"""

import hashlib
import json
from pathlib import Path

import cv2
import numpy as np


def load_camera_profile(name):
    if name == "authored_ideal_v1":
        return None
    if name != "pi_backup_brown_v1":
        raise ValueError("Unknown simulation camera profile: " + str(name))
    root = Path(__file__).with_name("camera_profiles")
    profile = json.loads((root / (name + ".json")).read_text())
    source = root / profile["source_file"]
    if hashlib.sha256(source.read_bytes()).hexdigest() != profile["source_sha256"]:
        raise RuntimeError("Camera calibration source checksum mismatch")
    return profile


class BrownCamera:
    def __init__(self, profile):
        self.profile = profile
        self.width, self.height = profile["width"], profile["height"]
        self.K = np.asarray(profile["K"], dtype=float).reshape(3, 3)
        self.D = np.asarray(profile["D"], dtype=float)
        u, v = np.meshgrid(np.arange(self.width), np.arange(self.height))
        pixels = np.stack((u, v), axis=-1).astype(np.float64).reshape(-1, 1, 2)
        # Output is distorted. Each output pixel must sample its undistorted
        # source location. initUndistortRectifyMap performs the opposite task.
        criteria = (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 50, 1e-10)
        major = cv2.__version__.split(".")[0]
        if major == "4":
            mapping = cv2.undistortPointsIter(pixels, self.K, self.D, None, self.K, criteria)
        elif major == "5":
            mapping = cv2.undistortPoints(pixels, self.K, self.D, P=self.K, criteria=criteria)
        else:
            raise RuntimeError("Unsupported OpenCV camera API version")
        raw_map = mapping.reshape(self.height, self.width, 2)
        # Render every ray needed by barrel distortion; using only the raw
        # sensor rectangle would introduce black borders absent from the lens.
        left = max(0, int(np.ceil(-raw_map[:, :, 0].min())) + 1)
        top = max(0, int(np.ceil(-raw_map[:, :, 1].min())) + 1)
        right = max(0, int(np.ceil(raw_map[:, :, 0].max() - self.width + 2)))
        bottom = max(0, int(np.ceil(raw_map[:, :, 1].max() - self.height + 2)))
        self.render_width = self.width + left + right
        self.render_height = self.height + top + bottom
        self.render_K = self.K.copy()
        self.render_K[0, 2] += left
        self.render_K[1, 2] += top
        self.map = (raw_map + np.array([left, top])).astype(np.float32)
        if not np.isfinite(self.map).all():
            raise ValueError("Nonfinite distortion remap")

    def render(self, ideal_bgr):
        if ideal_bgr.shape != (self.render_height, self.render_width, 3):
            raise ValueError("Rendered source dimensions differ from calibration")
        return cv2.remap(ideal_bgr, self.map, None, cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_CONSTANT, borderValue=0)

    def intrinsics(self):
        return {"width": self.width, "height": self.height,
                "K": self.K.reshape(-1).tolist(), "D": self.D.tolist(),
                "distortion_model": "plumb_bob", "frame_id": "virtual_camera_optical",
                "provenance": "Gazebo K projection + original OpenCV inverse Brown remap; backed-up calibration",
                "calibration_source_sha256": self.profile["source_sha256"],
                "physical_mount_validation": "UNVERIFIED",
                "ideal_render_resolution": [self.render_width, self.render_height]}
