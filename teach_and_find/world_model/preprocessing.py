"""Isotropic camera rectification and gait-blur quality gating for Unified World ingestion."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
import numpy as np


@dataclass
class FrameQuality:
    accepted: bool
    reason: Optional[str]
    sharpness: float
    luma: float
    motion_delta: Optional[float]


class IsotropicRectifier:
    """Warp anisotropic/distorted camera images to exact square-pixel pinhole (fx == fy)."""

    def __init__(self, width: int, height: int, calibration: List[float]):
        self.width = int(width)
        self.height = int(height)
        fx, fy, cx, cy = [float(v) for v in calibration[:4]]
        dist = np.array([float(v) for v in calibration[4:]], dtype=np.float64) if len(calibration) > 4 else np.zeros(4)

        needs_remap = (
            abs(fx - fy) / max(1e-6, max(fx, fy)) > 0.005
            or bool(np.any(np.abs(dist) > 1e-6))
            or abs(cx - self.width * 0.5) > 2.0
            or abs(cy - self.height * 0.5) > 2.0
        )
        self.remapped = needs_remap
        if needs_remap:
            k_orig = np.array([[fx, 0.0, cx], [0.0, fy, cy], [0.0, 0.0, 1.0]], dtype=np.float64)
            f_iso = 0.5 * (fx + fy)
            self.k_iso = np.array(
                [[f_iso, 0.0, self.width * 0.5], [0.0, f_iso, self.height * 0.5], [0.0, 0.0, 1.0]],
                dtype=np.float64,
            )
            self.mapx, self.mapy = cv2.initUndistortRectifyMap(
                k_orig,
                dist,
                None,
                self.k_iso,
                (self.width, self.height),
                cv2.CV_32FC1,
            )
            self.calibration_out = [float(f_iso), float(f_iso), float(self.width * 0.5), float(self.height * 0.5)]
        else:
            self.k_iso = np.array([[fx, 0.0, cx], [0.0, fy, cy], [0.0, 0.0, 1.0]], dtype=np.float64)
            self.mapx = None
            self.mapy = None
            self.calibration_out = [fx, fy, cx, cy]

    def apply(self, rgb: np.ndarray) -> np.ndarray:
        if self.mapx is None or self.mapy is None:
            return rgb
        return cv2.remap(rgb, self.mapx, self.mapy, cv2.INTER_LINEAR)


def assess_frame_quality(
    rgb: np.ndarray,
    *,
    prev_gray: Optional[np.ndarray] = None,
    min_sharpness: float = 35.0,
    min_luma: float = 18.0,
    min_motion_delta: float = 0.0,
) -> Tuple[FrameQuality, np.ndarray]:
    """Evaluate frame sharpness, brightness, and optional temporal change."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    luma = float(np.mean(gray))
    motion_delta: Optional[float] = None
    if prev_gray is not None and prev_gray.shape == gray.shape:
        motion_delta = float(np.mean(np.abs(gray.astype(np.float32) - prev_gray.astype(np.float32))))

    if luma < min_luma:
        return FrameQuality(False, "TOO_DARK", sharpness, luma, motion_delta), gray
    if sharpness < min_sharpness:
        return FrameQuality(False, "MOTION_BLUR", sharpness, luma, motion_delta), gray
    if prev_gray is not None and min_motion_delta > 0.0 and motion_delta is not None and motion_delta < min_motion_delta:
        return FrameQuality(False, "STATIC_FRAME", sharpness, luma, motion_delta), gray
    return FrameQuality(True, None, sharpness, luma, motion_delta), gray
