"""Pure NumPy coordinate and Sim(3) geometry helpers for Unified World 3DGS mapping."""

from __future__ import annotations

import math
from typing import Tuple

import numpy as np


def _normalize(v: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(v))
    if norm < 1e-9:
        raise ValueError("Zero-length vector cannot be normalized")
    return v / norm


def camera_pose_to_twc(
    x: float,
    y: float,
    z: float,
    yaw_deg: float = 0.0,
    pitch_deg: float = 0.0,
) -> np.ndarray:
    """Build 4x4 OpenCV camera-to-world matrix (+X right, +Y down, +Z forward)."""
    yaw = math.radians(float(yaw_deg))
    pitch = math.radians(float(pitch_deg))

    forward = np.array(
        [
            math.sin(yaw) * math.cos(pitch),
            -math.sin(pitch),
            math.cos(yaw) * math.cos(pitch),
        ],
        dtype=np.float32,
    )
    forward = _normalize(forward)
    world_down = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    right = np.cross(world_down, forward)
    if float(np.linalg.norm(right)) < 1e-6:
        right = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    else:
        right = _normalize(right)
    down = _normalize(np.cross(forward, right))

    twc = np.eye(4, dtype=np.float32)
    twc[:3, 0] = right
    twc[:3, 1] = down
    twc[:3, 2] = forward
    twc[:3, 3] = np.array([float(x), float(y), float(z)], dtype=np.float32)
    return twc


def twc_to_camera_pose(twc: np.ndarray) -> dict[str, float]:
    """Extract (x, y, z, yaw_deg, pitch_deg) from a 4x4 OpenCV camera-to-world matrix."""
    arr = np.asarray(twc, dtype=np.float64)
    if arr.shape != (4, 4):
        raise ValueError(f"Expected 4x4 matrix, got {arr.shape}")
    forward = arr[:3, 2]
    norm = float(np.linalg.norm(forward))
    if norm > 1e-9:
        forward = forward / norm
    yaw_deg = math.degrees(math.atan2(float(forward[0]), float(forward[2])))
    pitch_deg = math.degrees(math.asin(max(-1.0, min(1.0, -float(forward[1])))))
    return {
        "x": float(arr[0, 3]),
        "y": float(arr[1, 3]),
        "z": float(arr[2, 3]),
        "yaw_deg": float(yaw_deg),
        "pitch_deg": float(pitch_deg),
    }


def rotmat_to_quat_xyzw(R: np.ndarray) -> np.ndarray:
    """Convert 3x3 rotation matrix to unit quaternion [qx, qy, qz, qw] (pypose order)."""
    R = np.asarray(R, dtype=np.float64)
    trace = float(np.trace(R))
    if trace > 0.0:
        s = 2.0 * math.sqrt(trace + 1.0)
        qw = 0.25 * s
        qx = (R[2, 1] - R[1, 2]) / s
        qy = (R[0, 2] - R[2, 0]) / s
        qz = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = 2.0 * math.sqrt(max(1e-12, 1.0 + R[0, 0] - R[1, 1] - R[2, 2]))
        qw = (R[2, 1] - R[1, 2]) / s
        qx = 0.25 * s
        qy = (R[0, 1] + R[1, 0]) / s
        qz = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = 2.0 * math.sqrt(max(1e-12, 1.0 + R[1, 1] - R[0, 0] - R[2, 2]))
        qw = (R[0, 2] - R[2, 0]) / s
        qx = (R[0, 1] + R[1, 0]) / s
        qy = 0.25 * s
        qz = (R[1, 2] + R[2, 1]) / s
    else:
        s = 2.0 * math.sqrt(max(1e-12, 1.0 + R[2, 2] - R[0, 0] - R[1, 1]))
        qw = (R[1, 0] - R[0, 1]) / s
        qx = (R[0, 2] + R[2, 0]) / s
        qy = (R[1, 2] + R[2, 1]) / s
        qz = 0.25 * s
    q = np.array([qx, qy, qz, qw], dtype=np.float32)
    q_norm = float(np.linalg.norm(q))
    return q / max(q_norm, 1e-12)


def umeyama_sim3(
    src: np.ndarray,
    dst: np.ndarray,
    estimate_scale: bool = True,
) -> Tuple[np.ndarray, np.ndarray, float]:
    """Closed-form Umeyama Sim(3): find (R, t, s) minimizing ||dst - (s * R @ src + t)||^2."""
    src = np.asarray(src, dtype=np.float64)
    dst = np.asarray(dst, dtype=np.float64)
    if src.shape != dst.shape or src.ndim != 2 or src.shape[1] != 3 or src.shape[0] < 3:
        raise ValueError(f"Expected matching (N>=3, 3) arrays, got {src.shape} and {dst.shape}")

    n = src.shape[0]
    mu_s = src.mean(axis=0)
    mu_d = dst.mean(axis=0)
    src_c = src - mu_s
    dst_c = dst - mu_d

    var_s = float(np.mean(np.sum(src_c * src_c, axis=1)))
    if var_s < 1e-12:
        return np.eye(3, dtype=np.float32), (mu_d - mu_s).astype(np.float32), 1.0

    cov = (dst_c.T @ src_c) / float(n)
    U, D, Vt = np.linalg.svd(cov)
    S = np.eye(3, dtype=np.float64)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0.0:
        S[2, 2] = -1.0
    R = U @ S @ Vt

    if estimate_scale:
        scale = float(np.trace(np.diag(D) @ S) / var_s)
        scale = max(0.05, min(20.0, scale))
    else:
        scale = 1.0
    t = mu_d - scale * (R @ mu_s)
    return R.astype(np.float32), t.astype(np.float32), float(scale)


def ransac_sim3(
    src: np.ndarray,
    dst: np.ndarray,
    *,
    num_iters: int = 250,
    inlier_thresh: float = 0.08,
    min_scale: float = 0.15,
    max_scale: float = 6.0,
    seed: int = 0,
) -> Tuple[np.ndarray, np.ndarray, float, np.ndarray]:
    """RANSAC Umeyama Sim(3) over 3D point correspondences."""
    src = np.asarray(src, dtype=np.float64)
    dst = np.asarray(dst, dtype=np.float64)
    n = src.shape[0]
    if n < 6:
        raise ValueError(f"Need at least 6 correspondences for RANSAC Sim(3), got {n}")

    rng = np.random.default_rng(seed)
    best_inliers = np.zeros(n, dtype=bool)
    best_count = -1
    best_err = float("inf")
    best_R = np.eye(3, dtype=np.float32)
    best_t = np.zeros(3, dtype=np.float32)
    best_s = 1.0

    # Adaptive relative threshold scaled by median destination depth magnitude
    depth_scale = float(np.median(np.linalg.norm(dst, axis=1)))
    thresh = max(inlier_thresh, 0.04 * max(0.3, depth_scale))

    for _ in range(num_iters):
        idx = rng.choice(n, size=4, replace=False)
        try:
            R, t, s = umeyama_sim3(src[idx], dst[idx], estimate_scale=True)
        except ValueError:
            continue
        if s < min_scale or s > max_scale:
            continue
        pred = s * (src @ R.T) + t
        errs = np.linalg.norm(dst - pred, axis=1)
        inliers = errs < thresh
        cnt = int(inliers.sum())
        if cnt == 0:
            continue
        mean_err = float(errs[inliers].mean())
        if cnt > best_count or (cnt == best_count and mean_err < best_err):
            best_count = cnt
            best_err = mean_err
            best_inliers = inliers
            best_R, best_t, best_s = R, t, s

    if best_count >= 4:
        best_R, best_t, best_s = umeyama_sim3(src[best_inliers], dst[best_inliers], estimate_scale=True)
        pred = best_s * (src @ best_R.T) + best_t
        best_inliers = np.linalg.norm(dst - pred, axis=1) < thresh
        if int(best_inliers.sum()) >= 4:
            best_R, best_t, best_s = umeyama_sim3(
                src[best_inliers], dst[best_inliers], estimate_scale=True
            )

    return best_R, best_t, float(best_s), best_inliers
