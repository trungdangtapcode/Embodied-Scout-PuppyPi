"""2D occupancy grid and multi-agent frontier extraction from 3DGS Gaussians in Frame W."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import cv2
import numpy as np


def estimate_floor_y(xyz: np.ndarray, camera_positions: Optional[np.ndarray] = None) -> float:
    """Estimate floor Y coordinate (OpenCV +Y is down) from floor Gaussians below camera plane."""
    cam_y = float(np.median(camera_positions[:, 1])) if camera_positions is not None and len(camera_positions) > 0 else 0.0
    below = xyz[xyz[:, 1] > cam_y + 0.02, 1]
    if len(below) < 20:
        return cam_y + 0.12
    # Most floor Gaussians sit tightly around the flat floor band (p65 ignores sparse reflections below floor)
    return float(np.percentile(below, 60))


def build_occupancy_grid(
    xyz: np.ndarray,
    opacity: np.ndarray,
    *,
    camera_positions: Optional[np.ndarray] = None,
    resolution: float = 0.05,
    min_opacity: float = 0.25,
    floor_band: float = 0.035,
    obs_min_above_floor: float = 0.03,
    obs_max_above_floor: float = 0.55,
    robot_radius: float = 0.14,
    known_cam_height_m: Optional[float] = None,
) -> Dict[str, Any]:
    """Project opaque 3DGS Gaussians in Unified World W onto a 2D (x, z) NavGrid."""
    xyz = np.asarray(xyz, dtype=np.float32)
    opacity = np.asarray(opacity, dtype=np.float32).reshape(-1)
    valid = (
        np.isfinite(xyz).all(axis=1)
        & (opacity >= min_opacity)
        & (np.abs(xyz[:, 0]) < 30.0)
        & (np.abs(xyz[:, 1]) < 15.0)
        & (np.abs(xyz[:, 2]) < 30.0)
    )
    pts = xyz[valid]
    if len(pts) < 10:
        return {
            "width": 0,
            "height": 0,
            "resolution": float(resolution),
            "origin_x": 0.0,
            "origin_z": 0.0,
            "y_floor": 0.12,
            "metric_scale_est": 1.0,
            "cells": [],
            "frontiers": [],
        }

    y_floor = estimate_floor_y(pts, camera_positions)
    cam_y = float(np.median(camera_positions[:, 1])) if camera_positions is not None and len(camera_positions) > 0 else 0.0
    apparent_cam_height = max(0.02, y_floor - cam_y)
    metric_scale = (float(known_cam_height_m) / apparent_cam_height) if known_cam_height_m else 1.0

    flr_mask = np.abs(pts[:, 1] - y_floor) <= floor_band
    obs_mask = (pts[:, 1] < y_floor - obs_min_above_floor) & (pts[:, 1] > y_floor - obs_max_above_floor)
    flr_pts = pts[flr_mask]
    obs_pts = pts[obs_mask]

    all_xz = pts[:, [0, 2]]
    if camera_positions is not None and len(camera_positions) > 0:
        all_xz = np.concatenate([all_xz, camera_positions[:, [0, 2]]], axis=0)
    min_x = float(np.floor((all_xz[:, 0].min() - 0.5) / resolution) * resolution)
    max_x = float(np.ceil((all_xz[:, 0].max() + 0.5) / resolution) * resolution)
    min_z = float(np.floor((all_xz[:, 1].min() - 0.5) / resolution) * resolution)
    max_z = float(np.ceil((all_xz[:, 1].max() + 0.5) / resolution) * resolution)

    width = max(8, min(512, int(round((max_x - min_x) / resolution))))
    height = max(8, min(512, int(round((max_z - min_z) / resolution))))

    floor_counts = np.zeros((height, width), dtype=np.int32)
    obs_counts = np.zeros((height, width), dtype=np.int32)

    def _accumulate(p_arr: np.ndarray, target: np.ndarray) -> None:
        if len(p_arr) == 0:
            return
        ix = np.floor((p_arr[:, 0] - min_x) / resolution).astype(np.int32)
        iz = np.floor((p_arr[:, 2] - min_z) / resolution).astype(np.int32)
        ok = (ix >= 0) & (ix < width) & (iz >= 0) & (iz < height)
        np.add.at(target, (iz[ok], ix[ok]), 1)

    _accumulate(flr_pts, floor_counts)
    _accumulate(obs_pts, obs_counts)

    grid = np.full((height, width), -1, dtype=np.int8)
    grid[floor_counts >= 1] = 0
    # Mark immediate footprint around trajectory cameras as free unless occupied
    if camera_positions is not None:
        cam_r_cells = max(1, int(round(0.12 / resolution)))
        for cp in camera_positions:
            cx = int(round((cp[0] - min_x) / resolution))
            cz = int(round((cp[2] - min_z) / resolution))
            cv2.circle(grid, (cx, cz), cam_r_cells, 0, -1)
    grid[obs_counts >= 2] = 100

    # Smooth isolated single-cell pinholes inside floor
    free_u8 = (grid == 0).astype(np.uint8)
    occ_u8 = (grid == 100).astype(np.uint8)
    rad_px = max(1, int(round(robot_radius / resolution)))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rad_px + 1, 2 * rad_px + 1))
    inflated_occ = cv2.dilate(occ_u8, kernel) > 0

    nav_dict = {
        "width": width,
        "height": height,
        "resolution": float(resolution),
        "origin_x": min_x,
        "origin_z": min_z,
        "y_floor": round(y_floor, 4),
        "metric_scale_est": round(metric_scale, 4),
        "floor_gaussians": int(flr_mask.sum()),
        "obstacle_gaussians": int(obs_mask.sum()),
    }
    frontiers = _extract_frontiers(grid, inflated_occ, min_x, min_z, resolution, free_u8)
    nav_dict["cells"] = grid.tolist()
    nav_dict["frontiers"] = frontiers
    return nav_dict


def _extract_frontiers(
    grid: np.ndarray,
    inflated_occ: np.ndarray,
    origin_x: float,
    origin_z: float,
    resolution: float,
    free_u8: np.ndarray,
    max_frontiers: int = 8,
) -> List[Dict[str, float]]:
    """Find clusters of free cells bordering unknown space outside C-space obstacles."""
    unk = (grid == -1).astype(np.uint8)
    unk_dil = cv2.dilate(unk, np.ones((3, 3), dtype=np.uint8)) > 0
    cand = (free_u8 > 0) & unk_dil & (~inflated_occ)
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(cand.astype(np.uint8), connectivity=8)
    out: List[Dict[str, float]] = []
    H, W = grid.shape
    for lbl in range(1, num_labels):
        area = int(stats[lbl, cv2.CC_STAT_AREA])
        if area < 3:
            continue
        cx_px, cz_px = float(centroids[lbl, 0]), float(centroids[lbl, 1])
        wx = origin_x + (cx_px + 0.5) * resolution
        wz = origin_z + (cz_px + 0.5) * resolution
        # Estimate outward direction toward neighboring unknown pixels
        gx, gz = int(round(cx_px)), int(round(cz_px))
        x0, x1 = max(0, gx - 3), min(W, gx + 4)
        z0, z1 = max(0, gz - 3), min(H, gz + 4)
        sub_unk = unk[z0:z1, x0:x1]
        ys, xs = np.nonzero(sub_unk)
        if len(xs) > 0:
            dx = float(xs.mean() + x0 - cx_px)
            dz = float(ys.mean() + z0 - cz_px)
            yaw_deg = math.degrees(math.atan2(dx, dz))
        else:
            yaw_deg = 0.0
        out.append(
            {
                "x": round(wx, 3),
                "z": round(wz, 3),
                "yaw_deg": round(yaw_deg, 1),
                "size_cells": area,
            }
        )
    out.sort(key=lambda f: f["size_cells"], reverse=True)
    return out[:max_frontiers]


def allocate_agent_frontiers(
    frontiers: List[Dict[str, float]],
    agent_poses: Dict[str, Dict[str, float]],
    min_agent_separation_m: float = 0.70,
) -> Dict[str, Optional[Dict[str, float]]]:
    """Assign distinct frontier goals to multiple robots greedily to avoid redundant overlap."""
    assignments: Dict[str, Optional[Dict[str, float]]] = {}
    chosen_pts: List[tuple[float, float]] = []
    remaining = list(frontiers)

    for aid in sorted(agent_poses.keys()):
        ap = agent_poses[aid]
        ax, az = float(ap.get("x", 0.0)), float(ap.get("z", 0.0))
        best = None
        best_score = -1e9
        for cand in remaining:
            cx, cz = cand["x"], cand["z"]
            if any(math.hypot(cx - px, cz - pz) < min_agent_separation_m for px, pz in chosen_pts):
                continue
            dist = math.hypot(cx - ax, cz - az)
            # Prefer large unexplored frontiers close to this robot
            score = float(cand["size_cells"]) * 0.25 - dist
            if score > best_score:
                best_score = score
                best = cand
        assignments[aid] = best
        if best is not None:
            chosen_pts.append((best["x"], best["z"]))
            remaining.remove(best)
    return assignments
