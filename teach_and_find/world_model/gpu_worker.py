"""Unified World Coordinate System GPU worker wrapping upstream InternRobotics/ARTDECO."""

from __future__ import annotations

import argparse
from base64 import b64encode
from copy import copy
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import time
from typing import Any, Dict, List, Optional
import uuid

import cv2
from fastapi import Body, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse, Response
import numpy as np
from pydantic import BaseModel, Field, ValidationError
import pypose as pp
import torch
import torch.nn.functional as F
import uvicorn

try:
    from teach_and_find.world_model.geometry import (
        camera_pose_to_twc,
        ransac_sim3,
        rotmat_to_quat_xyzw,
        twc_to_camera_pose,
    )
    from teach_and_find.world_model.nav_grid import allocate_agent_frontiers, build_occupancy_grid
    from teach_and_find.world_model.preprocessing import IsotropicRectifier, assess_frame_quality
except ImportError:
    from geometry import (  # type: ignore[no-redef]
        camera_pose_to_twc,
        ransac_sim3,
        rotmat_to_quat_xyzw,
        twc_to_camera_pose,
    )
    from nav_grid import allocate_agent_frontiers, build_occupancy_grid  # type: ignore[no-redef]
    from preprocessing import IsotropicRectifier, assess_frame_quality  # type: ignore[no-redef]

# Ensure compiled curope RoPE2D extension resolves before dust3r/croco imports
for _croco_cand in (
    Path("/workspace/ARTDECO/VSLAM/thirdparty/mast3r/dust3r/croco"),
    Path(__file__).resolve().parents[2] / ".upstream/ARTDECO/VSLAM/thirdparty/mast3r/dust3r/croco",
):
    if _croco_cand.is_dir() and str(_croco_cand) not in sys.path:
        sys.path.insert(0, str(_croco_cand))
        break

# Upstream ARTDECO modules (container WORKDIR or PYTHONPATH includes /workspace/ARTDECO)
from dataloaders.CameraModel import PinholeCamera
from Reconstruct.scene.keyframe import Keyframe
from Reconstruct.scene.scene_models.h3dgsv3 import SceneModel
from VSLAM.CameraTracker import CameraTracker
from VSLAM.ImageFrame import ImageFrame
from VSLAM.mast3r_slam.geometry import constrain_points_to_ray
from VSLAM.mast3r_slam.global_opt import FactorGraph
from VSLAM.utils_config import load_config
from VSLAM.utils_mast3r import (
    load_mast3r,
    load_retriever,
    mast3r_inference_mono,
    mast3r_match_asymmetric,
)


HTTP_KEEP_ALIVE_S = 60


def build_artdeco_args(
    *,
    num_key_iterations: int = 20,
    num_common_iterations: int = 10,
    downsampling: float = 1.0,
) -> argparse.Namespace:
    """Build upstream-compatible ARTDECO args Namespace using dataloaders/args defaults."""
    import dataloaders.args as artdeco_args

    saved_argv = list(sys.argv)
    try:
        sys.argv = [
            "gpu_worker.py",
            "-s",
            ".",
            "-d",
            "selfCaptured",
            "--downsampling",
            str(downsampling),
            "--test_hold",
            "0",
            "--use_all_frames",
            "--base_model",
            "h3dgsv3",
            "--num_key_iterations",
            str(num_key_iterations),
            "--num_common_iterations",
            str(num_common_iterations),
            "--save_at_finetune_iteration",
            "0",
            "--local_feat_dim",
            "16",
            "--global_feat_dim",
            "16",
            "--visible_threshold",
            "0",
            "--gs_add_ratio",
            "1.0",
            "--covariance_filter",
            "--point_fusion_frontend",
            "--accurate_loop_closure",
            "--viewer_mode",
            "none",
        ]
        args = artdeco_args.get_args()
        args.model_path = ""
        return args
    finally:
        sys.argv = saved_argv


def _sim3_from_twc_se3(twc_np: np.ndarray, device: str, scale: float = 1.0) -> pp.Sim3:
    q = rotmat_to_quat_xyzw(twc_np[:3, :3])
    t = twc_np[:3, 3].astype(np.float32)
    vec = torch.tensor(
        [[t[0], t[1], t[2], q[0], q[1], q[2], q[3], float(scale)]],
        dtype=torch.float32,
        device=device,
    )
    return pp.quat2unit(pp.Sim3(vec))


def _decode_jpeg_to_rgb(jpeg_bytes: bytes) -> np.ndarray:
    arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError("Failed to decode JPEG image bytes")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def _encode_rgb_to_jpeg(rgb: np.ndarray, quality: int = 85) -> bytes:
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
    if not ok:
        raise RuntimeError("Failed to encode rendered RGB image to JPEG")
    return buf.tobytes()


def _colorize_depth_jpeg(
    depth_2d: torch.Tensor,
    valid_mask: Optional[torch.Tensor] = None,
    *,
    quality: int = 80,
) -> tuple[bytes, List[float]]:
    """Colorize a 2D metric/ray depth map via TURBO colormap on inverse depth."""
    z = depth_2d.detach().float()
    valid = torch.isfinite(z) & (z > 0.02) & (z < 25.0)
    if valid_mask is not None:
        valid = valid & valid_mask.detach().bool()
    if int(valid.sum().item()) < 16:
        blank = np.zeros((max(8, int(z.shape[0])), max(8, int(z.shape[1])), 3), dtype=np.uint8)
        ok, buf = cv2.imencode(".jpg", blank, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
        return (buf.tobytes() if ok else b""), [0.0, 0.0]

    z_vals = z[valid]
    z_min = float(torch.quantile(z_vals, 0.02).item())
    z_max = float(torch.quantile(z_vals, 0.98).item())
    inv = 1.0 / z.clamp(min=0.05, max=25.0)
    inv_vals = inv[valid]
    lo = float(torch.quantile(inv_vals, 0.02).item())
    hi = float(torch.quantile(inv_vals, 0.98).item())
    span = max(1e-5, hi - lo)
    norm = ((inv - lo) / span).clamp(0.0, 1.0)
    gray_u8 = (norm * 255.0).to(torch.uint8).cpu().numpy()
    color_bgr = cv2.applyColorMap(gray_u8, cv2.COLORMAP_TURBO)
    valid_np = valid.cpu().numpy()
    color_bgr[~valid_np] = (14, 18, 24)
    ok, buf = cv2.imencode(".jpg", color_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
    if not ok:
        raise RuntimeError("Failed to encode rendered depth map to JPEG")
    return buf.tobytes(), [round(z_min, 3), round(z_max, 3)]


class WorldKeyframes:
    """In-memory SharedKeyframes-compatible store in Unified World Frame W."""

    def __init__(self, config: dict, h: int, w: int, K_slam: torch.Tensor, buffer: int = 1024, device: str = "cpu"):
        self.h = h
        self.w = w
        self.buffer = buffer
        self.dtype = torch.float32
        self.device = device
        self.config = config
        self.lock = threading.RLock()
        self.frames: List[Optional[ImageFrame]] = [None] * buffer
        self.T_WC = pp.identity_Sim3(buffer, 1, device=device, dtype=self.dtype).data
        self.K = K_slam.clone().to(device=device, dtype=self.dtype)
        self.n = 0

    def __len__(self) -> int:
        return self.n

    def __getitem__(self, idx: int) -> ImageFrame:
        src = self.frames[idx]
        if src is None:
            raise IndexError(f"Keyframe {idx} missing")
        out = ImageFrame(
            int(src.frame_id),
            int(src.cam_id),
            float(src.frame_time),
            src.img.clone(),
            pp.Sim3(self.T_WC[idx].clone()),
            K=self.K.clone() if self.config["use_calib"] else src.K,
        )
        out.X_canon = src.X_canon.clone() if src.X_canon is not None else None
        out.C = src.C.clone() if src.C is not None else None
        out.N = int(src.N)
        out.N_updates = int(src.N_updates)
        return out

    def __setitem__(self, idx: int, value: ImageFrame) -> None:
        self.n = max(self.n, idx + 1)
        cloned = ImageFrame(
            int(value.frame_id),
            int(value.cam_id),
            float(value.frame_time),
            value.img.detach().to(self.device),
            pp.Sim3(value.T_WC.data.detach().to(self.device)),
            K=self.K if self.config["use_calib"] else value.K,
        )
        cloned.X_canon = value.X_canon.detach().to(self.device) if value.X_canon is not None else None
        cloned.C = value.C.detach().to(self.device) if value.C is not None else None
        cloned.N = int(value.N)
        cloned.N_updates = int(value.N_updates)
        self.frames[idx] = cloned
        self.T_WC[idx] = value.T_WC.data.detach().to(self.device)

    def append(self, value: ImageFrame) -> int:
        idx = self.n
        self[idx] = value
        return idx

    def last_keyframe(self) -> Optional[ImageFrame]:
        if self.n == 0:
            return None
        return self[self.n - 1]

    def update_T_WCs(self, T_WCs: pp.Sim3, idx: torch.Tensor) -> None:
        idx_list = idx.detach().cpu().tolist() if isinstance(idx, torch.Tensor) else list(idx)
        for pos, kf_i in enumerate(idx_list):
            t_data = T_WCs.data[pos].detach().to(self.device)
            self.T_WC[int(kf_i)] = t_data
            if self.frames[int(kf_i)] is not None:
                self.frames[int(kf_i)].T_WC = pp.Sim3(t_data.clone())


class AgentKeyframeView:
    """Per-session view into WorldKeyframes so CameraTracker tracks against this agent's anchor."""

    def __init__(self, world_kfs: WorldKeyframes):
        self.world_kfs = world_kfs
        self.active_kf_idx: Optional[int] = None

    def __len__(self) -> int:
        return 0 if self.active_kf_idx is None else 1

    def last_keyframe(self) -> Optional[ImageFrame]:
        if self.active_kf_idx is None:
            return None
        return self.world_kfs[self.active_kf_idx]

    def __getitem__(self, _idx: int) -> ImageFrame:
        if self.active_kf_idx is None:
            raise IndexError("Session has no active keyframe")
        return self.world_kfs[self.active_kf_idx]

    def __setitem__(self, _idx: int, value: ImageFrame) -> None:
        if self.active_kf_idx is None:
            raise IndexError("Session has no active keyframe")
        self.world_kfs[self.active_kf_idx] = value


@dataclass
class BufferedObs:
    timestamp: float
    rgb: np.ndarray
    T_SC: pp.Sim3
    is_slam_kf: bool
    is_important: bool
    is_test: bool
    local_kf_idx: int
    X_canon: Optional[torch.Tensor] = None
    C: Optional[torch.Tensor] = None
    feat: Optional[torch.Tensor] = None
    pos: Optional[torch.Tensor] = None


@dataclass(frozen=True)
class DepthPreview:
    seq: int
    frame_id: int
    jpeg: bytes
    depth_range: tuple[float, float]


@dataclass
class AgentSession:
    agent_id: str
    session_id: str
    mode: str  # "origin" | "manual_align" | "auto_reloc" | "auto_merge"
    state: str  # "UNALIGNED" | "ALIGNED" | "ACTIVE" | "PAUSED"
    kf_view: AgentKeyframeView
    tracker: CameraTracker
    local_kfs: Optional[WorldKeyframes] = None
    local_tracker: Optional[CameraTracker] = None
    local_embeddings: Dict[int, tuple[torch.Tensor, torch.Tensor]] = field(default_factory=dict)
    local_buffer: List[BufferedObs] = field(default_factory=list)
    local_frame_idx: int = 0
    frames_processed: int = 0
    lost_count: int = 0
    consecutive_lost: int = 0
    last_lost: bool = False
    last_pose_world: Optional[List[List[float]]] = None
    last_frame_time: float = 0.0
    T_W_from_S: Optional[pp.Sim3] = None
    blur_skipped: int = 0
    last_sharpness: Optional[float] = None
    depth: Optional[DepthPreview] = None
    last_source: Optional[dict] = None
    last_integrated_source: Optional[dict] = None

    def check_camera(self, expected_session_id: Optional[str], source: Optional[dict]) -> None:
        if expected_session_id is not None and expected_session_id != self.session_id:
            raise HTTPException(409, "Map or mapping session changed. Start a new stream.")
        if source and not expected_session_id:
            raise HTTPException(422, "A camera frame must target an explicit mapping session.")
        if not self.last_source:
            return
        keys = ("camera_id", "relay_session", "robot_id", "ros_frame_id", "image_topic",
                "camera_info_topic", "calibration_sha256")
        if not source or any(source.get(k) != self.last_source.get(k) for k in keys):
            raise HTTPException(409, "Camera source changed. Start a new session and align it.")
        if self.last_source.get("ros_stamp_ns"):
            if int(source.get("ros_stamp_ns") or 0) <= int(self.last_source["ros_stamp_ns"]):
                raise HTTPException(409, "ROS capture time did not advance.")


class UnifiedWorldEngine:
    """Single-GPU engine coordinating MASt3R-SLAM sessions, checkpoints, and 3DGS mapping."""

    def __init__(
        self,
        *,
        device: str = "cuda:0",
        config_path: str = "config/base.yaml",
        mast3r_path: Optional[str] = None,
        checkpoint_root: str = "results/world_checkpoints",
    ):
        self.lock = threading.RLock()
        self.device = device
        self.config = load_config(config_path)
        self.args = build_artdeco_args()
        self.checkpoint_root = Path(checkpoint_root)
        self.checkpoint_root.mkdir(parents=True, exist_ok=True)

        if mast3r_path is None:
            mast3r_path = (
                "models/mast3r_hf"
                if Path("models/mast3r_hf").exists()
                else "models/MASt3R_ViTLarge_BaseDecoder_512_catmlpdpt_metric.pth"
            )
        self.mast3r_path = mast3r_path
        self.mast3r_model = load_mast3r(path=mast3r_path, device=device)

        self.camera: Optional[PinholeCamera] = None
        self.rectifier: Optional[IsotropicRectifier] = None
        self.intrinsics: Optional[dict] = None
        self.raw_intrinsics: Optional[dict] = None
        self.world_kfs: Optional[WorldKeyframes] = None
        self.retrieval_db = None
        self.factor_graph: Optional[FactorGraph] = None
        self.scene_model: Optional[SceneModel] = None
        self.embeddings: Dict[int, list[torch.Tensor]] = {}
        self.related_frames: Dict[int, List[int]] = {}
        self.sessions: Dict[str, AgentSession] = {}

        self.map_id: str = ""
        self.map_instance_id: str = ""
        self.global_frame_counter: int = 0
        self.total_map_time_s: float = 0.0
        self._last_status: Optional[dict] = None
        self._cached_scene: Optional[tuple[tuple, dict]] = None
        self._cached_nav_grid: Optional[tuple[tuple, dict]] = None

    def _fresh_retrieval_index(self, args, keyframes):
        """Keep one loaded ARTDECO retriever per worker, with a new index per map.

        RetrievalDatabase (ARTDECO bb654395) loads MASt3R whitening, the ASMK
        codebook and Pi3 in its constructor. Only the five map-owned fields
        below contain observations. Use the upstream builder and graph class
        so scoring, feature extraction and vocabulary stay unchanged.
        """
        if self.retrieval_db is None:
            return load_retriever(args, self.config, self.mast3r_model, keyframes, device=self.device)
        db = copy(self.retrieval_db)
        db.args = args
        db.is_accurate_loop_closure = args.accurate_loop_closure
        db.keyframes = keyframes
        db.ivf_builder = db.asmk.create_ivf_builder()
        db.kf_counter = 0
        db.kf_ids = []
        db.sim_Graph = type(db.sim_Graph)()
        return db

    def init_new_map(
        self,
        *,
        width: int,
        height: int,
        calibration: List[float],
        map_id: Optional[str] = None,
        num_key_iterations: int = 20,
        num_common_iterations: int = 10,
    ) -> dict:
        with self.lock:
            if (len(calibration) not in (4, 8, 9, 12) or not np.isfinite(calibration).all()
                    or min(calibration[:2]) <= 0
                    or not 0 <= calibration[2] < width or not 0 <= calibration[3] < height):
                raise HTTPException(422, "Invalid raw camera calibration.")
            args = build_artdeco_args(
                num_key_iterations=num_key_iterations,
                num_common_iterations=num_common_iterations,
            )
            raw_intrinsics = {
                "width": int(width),
                "height": int(height),
                "calibration": [float(v) for v in calibration],
            }
            rectifier = IsotropicRectifier(int(width), int(height), calibration)
            iso_calib = rectifier.calibration_out
            intrinsics = {
                "width": int(width),
                "height": int(height),
                "calibration": iso_calib,
            }
            camera = PinholeCamera(
                args.max_size_slam,
                args.downsampling,
                int(width),
                int(height),
                iso_calib,
                optimize_focal=args.optimize_focal,
            )
            keyframes = WorldKeyframes(
                self.config,
                camera.H_slam,
                camera.W_slam,
                camera.K_slam,
                device="cpu",
            )
            retrieval = self._fresh_retrieval_index(args, keyframes)
            graph = FactorGraph(
                self.config,
                self.mast3r_model,
                keyframes,
                camera.K_slam.clone().to(self.device),
                self.device,
            )
            scene = SceneModel(
                camera.W_map,
                camera.H_map,
                camera.K_map.clone().to(self.device),
                args,
                device=self.device,
            )
            # A failed allocation must not mix an old scene and a new camera.
            self.args = args
            self.raw_intrinsics = raw_intrinsics
            self.intrinsics = intrinsics
            self.rectifier = rectifier
            self.camera = camera
            self.world_kfs = keyframes
            self.retrieval_db = retrieval
            self.factor_graph = graph
            self.scene_model = scene
            self.embeddings = {}
            self.related_frames = {}
            self.sessions = {}
            self.map_id = map_id or f"world-{uuid.uuid4().hex[:8]}"
            self.map_instance_id = uuid.uuid4().hex
            self.global_frame_counter = 0
            self.total_map_time_s = 0.0
            self._cached_scene = None
            self._cached_nav_grid = None
            torch.cuda.empty_cache()
            return self.status_locked()

    def _require_map(self) -> None:
        if self.scene_model is None or self.world_kfs is None or self.camera is None:
            raise HTTPException(status_code=409, detail="World map not initialized. Call /maps/new or /maps/load first.")

    def _make_tracker(self, kf_view: WorldKeyframes | AgentKeyframeView) -> CameraTracker:
        assert self.camera is not None
        min_disp = max(self.args.min_displacement * self.camera.W_slam, 30)
        return CameraTracker(
            self.args,
            self.config,
            min_disp,
            self.args.thres_keyframe,
            self.mast3r_model,
            kf_view,
            self.camera.H_slam,
            self.camera.W_slam,
            self.camera.K_slam.clone().to(self.device),
            self.device,
        )

    def start_session(self, agent_id: str, mode: str = "auto") -> dict:
        with self.lock:
            self._require_map()
            assert self.world_kfs is not None
            has_world = len(self.world_kfs) > 0
            if mode == "auto":
                resolved_mode = "manual_align" if has_world else "origin"
            else:
                resolved_mode = mode
            if resolved_mode == "origin" and has_world:
                raise HTTPException(
                    status_code=409,
                    detail="World map already has keyframes; use manual_align, auto_reloc, or auto_merge.",
                )

            kf_view = AgentKeyframeView(self.world_kfs)
            tracker = self._make_tracker(kf_view)
            local_kfs = None
            local_tracker = None
            if resolved_mode == "origin":
                initial_state = "ACTIVE"
            elif resolved_mode == "auto_merge":
                initial_state = "UNALIGNED"
                local_kfs = WorldKeyframes(
                    self.config,
                    self.camera.H_slam,
                    self.camera.W_slam,
                    self.camera.K_slam,
                    buffer=128,
                    device="cpu",
                )
                local_tracker = self._make_tracker(local_kfs)
            else:
                initial_state = "UNALIGNED"

            session = AgentSession(
                agent_id=agent_id,
                session_id=uuid.uuid4().hex[:10],
                mode=resolved_mode,
                state=initial_state,
                kf_view=kf_view,
                tracker=tracker,
                local_kfs=local_kfs,
                local_tracker=local_tracker,
            )
            self.sessions[agent_id] = session
            return self._session_summary(session)

    def pause_session(self, agent_id: str) -> dict:
        with self.lock:
            session = self._get_session(agent_id)
            if session.state == "ACTIVE":
                session.state = "PAUSED"
            return self._session_summary(session)

    def resume_session(self, agent_id: str) -> dict:
        with self.lock:
            session = self._get_session(agent_id)
            if session.state == "UNALIGNED" and session.mode not in {"origin", "auto_merge"}:
                raise HTTPException(
                    status_code=409,
                    detail="Session is UNALIGNED. Align robot pose on UI or auto-relocalize first.",
                )
            session.state = "ACTIVE" if session.kf_view.active_kf_idx is not None or session.mode in {"origin", "auto_merge"} else "ALIGNED"
            return self._session_summary(session)

    def _get_session(self, agent_id: str) -> AgentSession:
        if agent_id not in self.sessions:
            raise HTTPException(status_code=404, detail=f"Unknown session agent_id: {agent_id}")
        return self.sessions[agent_id]

    @torch.no_grad()
    def render_view(self, twc_np: np.ndarray, width: Optional[int] = None, height: Optional[int] = None) -> dict:
        with self.lock:
            self._require_map()
            assert self.scene_model is not None and self.camera is not None
            W = int(width or self.scene_model.width)
            H = int(height or self.scene_model.height)
            if len(self.scene_model.xyz) == 0:
                raise HTTPException(status_code=409, detail="3DGS model has 0 Gaussians yet.")
            Tcw = torch.linalg.inv(torch.tensor(twc_np, dtype=torch.float32, device=self.device))
            pkg = self.scene_model.render(W, H, Tcw, bg=torch.zeros(3, device=self.device))
            rgb = (pkg["render"].clamp(0, 1).permute(1, 2, 0).detach().cpu().numpy() * 255.0).astype(np.uint8)
            invdepth_t = pkg["invdepth"][0]
            invdepth = invdepth_t.detach().cpu().numpy()
            valid_coverage = float((invdepth > 1e-3).mean())
            valid_d = (invdepth_t > 0.02) & torch.isfinite(invdepth_t)
            depth_m = torch.where(valid_d, 1.0 / invdepth_t.clamp_min(1e-4), torch.zeros_like(invdepth_t))
            depth_jpg, depth_range = _colorize_depth_jpeg(depth_m, valid_d, quality=82)
            return {
                "jpeg_b64": b64encode(_encode_rgb_to_jpeg(rgb, quality=88)).decode("ascii"),
                "depth_jpeg_b64": b64encode(depth_jpg).decode("ascii"),
                "depth_range_m": depth_range,
                "coverage": valid_coverage,
                "width": W,
                "height": H,
                "pose": twc_to_camera_pose(twc_np),
            }

    def _compute_match_pairs_to_ref(
        self,
        live_frame: ImageFrame,
        ref_frame: ImageFrame,
        X_ref_metric: torch.Tensor,
        C_ref_metric: torch.Tensor,
    ) -> Optional[dict]:
        """Match live_frame vs metric reference frame via MASt3R and solve Sim(3) via RANSAC + LM."""
        assert self.camera is not None and self.mast3r_model is not None
        (
            idx_l2r,
            valid_match_r,
            Xll,
            Cll,
            Qll,
            _Xrl,
            _Crl,
            Qrl,
            feat_live,
            pos_live,
        ) = mast3r_match_asymmetric(self.config, self.mast3r_model, live_frame, ref_frame)

        live_frame.update_pointmap(Xll, Cll)
        idx_l2r_flat = idx_l2r[0]
        valid_r_flat = valid_match_r[0]
        Qr = torch.sqrt(torch.clamp(Qll[idx_l2r_flat], min=0.0) * torch.clamp(Qrl, min=0.0))

        img_size = live_frame.img.shape[-2:]
        K_slam = self.camera.K_slam.to(self.device)
        Xl_ray = constrain_points_to_ray(img_size, Xll[None], K_slam).squeeze(0)
        Xr_ray = constrain_points_to_ray(img_size, X_ref_metric[None], K_slam).squeeze(0)
        Cl_avg = live_frame.get_average_conf()
        Cr_avg = C_ref_metric

        t_cfg = self.config["tracking"]
        valid_opt = (
            valid_r_flat
            & (Cl_avg[idx_l2r_flat] > t_cfg["C_conf"])
            & (Cr_avg > 0.5)
            & (Qr > t_cfg["Q_conf"])
            & (Xr_ray[..., 2:3] > 0.05)
            & (Xr_ray[..., 2:3] < 40.0)
            & (Xl_ray[..., 2:3][idx_l2r_flat] > 0.02)
        )
        mask_1d = valid_opt.squeeze(-1)
        n_corr = int(mask_1d.sum().item())
        match_frac = float(n_corr) / float(mask_1d.numel())
        if n_corr < 100 or match_frac < 0.03:
            return {
                "accepted": False,
                "reason": "INSUFFICIENT_MATCHES",
                "correspondences": n_corr,
                "match_frac": match_frac,
            }

        src_pts = Xl_ray[idx_l2r_flat][mask_1d].detach().cpu().numpy()
        dst_pts = Xr_ray[mask_1d].detach().cpu().numpy()
        if src_pts.shape[0] > 3000:
            step = max(1, src_pts.shape[0] // 3000)
            src_pts = src_pts[::step]
            dst_pts = dst_pts[::step]

        try:
            R_rl, t_rl, s_rl, inlier_mask = ransac_sim3(src_pts, dst_pts, num_iters=250, inlier_thresh=0.08)
        except ValueError as err:
            return {
                "accepted": False,
                "reason": f"RANSAC_FAILED:{err}",
                "correspondences": n_corr,
                "match_frac": match_frac,
            }

        inlier_count = int(inlier_mask.sum())
        inlier_ratio = float(inlier_count) / float(len(inlier_mask))
        if inlier_count < 40 or inlier_ratio < 0.30 or not (0.15 <= s_rl <= 6.0):
            return {
                "accepted": False,
                "reason": "LOW_GEOMETRIC_INLIERS",
                "correspondences": n_corr,
                "match_frac": match_frac,
                "inlier_count": inlier_count,
                "inlier_ratio": inlier_ratio,
                "scale": float(s_rl),
            }

        # Compose initial Sim3: T_WC_live_init = T_WC_ref * T_CrCl_ransac
        q_rl = rotmat_to_quat_xyzw(R_rl)
        T_CrCl_init = pp.quat2unit(
            pp.Sim3(
                torch.tensor(
                    [[t_rl[0], t_rl[1], t_rl[2], q_rl[0], q_rl[1], q_rl[2], q_rl[3], float(s_rl)]],
                    dtype=torch.float32,
                    device=self.device,
                )
            )
        )
        T_WC_ref = pp.quat2unit(ref_frame.T_WC.to(self.device))
        T_WC_live_init = T_WC_ref.mul(T_CrCl_init)

        # Refine using upstream CameraTracker LM Sim(3) optimizer
        tmp_tracker = self._make_tracker(self.world_kfs)
        live_frame.T_WC = T_WC_live_init
        # Temporarily store X_ref_metric as canonical on a lightweight clone for get_points_poses
        ref_eval = ImageFrame(
            ref_frame.frame_id,
            ref_frame.cam_id,
            ref_frame.frame_time,
            ref_frame.img,
            T_WC_ref,
            K=K_slam,
        )
        ref_eval.update_pointmap(X_ref_metric, C_ref_metric)
        (Xf, Xf_cov, Xk, Xk_cov, T_WCf, T_WCk, _Cf, _Ck, meas_k, valid_meas_k) = (
            tmp_tracker.get_points_poses(live_frame, ref_eval, idx_l2r_flat, img_size)
        )
        try:
            T_WCf_opt, T_CrCl_opt = tmp_tracker.opt_pose_calib_sim3(
                Xf, Xf_cov, Xk, Xk_cov, T_WCf, T_WCk, Qr, valid_opt, meas_k, valid_meas_k, idx_l2r_flat, img_size
            )
        except Exception as err:
            return {
                "accepted": False,
                "reason": f"LM_OPT_FAILED:{err}",
                "correspondences": n_corr,
                "match_frac": match_frac,
                "inlier_count": inlier_count,
                "inlier_ratio": inlier_ratio,
            }

        T_WCf_opt = pp.quat2unit(T_WCf_opt)
        scale_opt = float(T_WCf_opt.data[0, 7].item())
        if not np.isfinite(scale_opt) or scale_opt < 0.15 or scale_opt > 6.0:
            return {
                "accepted": False,
                "reason": "SCALE_OUT_OF_RANGE",
                "correspondences": n_corr,
                "match_frac": match_frac,
                "inlier_count": inlier_count,
                "inlier_ratio": inlier_ratio,
                "scale": scale_opt,
            }

        return {
            "accepted": True,
            "T_WC": T_WCf_opt,
            "T_CrCl": T_CrCl_opt,
            "idx_l2r": idx_l2r,
            "feat": feat_live,
            "pos": pos_live,
            "correspondences": n_corr,
            "match_frac": match_frac,
            "inlier_count": inlier_count,
            "inlier_ratio": inlier_ratio,
            "scale": scale_opt,
        }

    def _render_3dgs_as_ref_frame(self, twc_coarse: np.ndarray) -> tuple[Optional[ImageFrame], Optional[torch.Tensor], Optional[torch.Tensor], float]:
        """Render RGB + metric Depth from SceneModel at T_WC_coarse as a SLAM reference ImageFrame."""
        assert self.scene_model is not None and self.camera is not None
        W_map, H_map = self.scene_model.width, self.scene_model.height
        W_slam, H_slam = self.camera.W_slam, self.camera.H_slam
        K_slam = self.camera.K_slam.to(self.device)

        Tcw = torch.linalg.inv(torch.tensor(twc_coarse, dtype=torch.float32, device=self.device))
        pkg = self.scene_model.render(W_map, H_map, Tcw, bg=torch.zeros(3, device=self.device))
        invdepth = pkg["invdepth"][0]  # H_map x W_map
        valid_render = (invdepth > 0.02) & torch.isfinite(invdepth)
        coverage = float(valid_render.float().mean().item())
        if coverage < 0.08:
            return None, None, None, coverage

        rgb_map = (pkg["render"].clamp(0, 1).permute(1, 2, 0).detach().cpu().numpy() * 255.0).astype(np.uint8)
        ref_slam_img = self.camera.to_slam(rgb_map, device=self.device)

        depth_map = torch.where(valid_render, 1.0 / invdepth.clamp_min(1e-4), torch.zeros_like(invdepth))
        depth_slam = F.interpolate(
            depth_map[None, None], size=(H_slam, W_slam), mode="nearest"
        )[0, 0]
        valid_slam = F.interpolate(
            valid_render[None, None].float(), size=(H_slam, W_slam), mode="nearest"
        )[0, 0] > 0.5

        u = torch.arange(W_slam, device=self.device, dtype=torch.float32)
        v = torch.arange(H_slam, device=self.device, dtype=torch.float32)
        grid_u, grid_v = torch.meshgrid(u, v, indexing="xy")
        fx, fy = K_slam[0, 0], K_slam[1, 1]
        cx, cy = K_slam[0, 2], K_slam[1, 2]
        x3 = (grid_u - cx) / fx * depth_slam
        y3 = (grid_v - cy) / fy * depth_slam
        z3 = depth_slam
        X_ref = torch.stack([x3, y3, z3], dim=-1).reshape(-1, 3)
        C_ref = torch.where(valid_slam.reshape(-1, 1), torch.full((H_slam * W_slam, 1), 5.0, device=self.device), torch.zeros((H_slam * W_slam, 1), device=self.device))

        T_WC_ref = _sim3_from_twc_se3(twc_coarse, self.device, scale=1.0)
        ref_frame = ImageFrame(-1, 0, 0.0, ref_slam_img, T_WC_ref, K=K_slam)
        ref_frame.update_pointmap(X_ref, C_ref)
        return ref_frame, X_ref, C_ref, coverage

    def _query_retrieval_candidates(self, query_frame: ImageFrame, feat: torch.Tensor, k: int) -> List[int]:
        """Run ASMK + Pi3 retrieval without permanently inserting query_frame into world_kfs."""
        assert self.retrieval_db is not None and self.world_kfs is not None
        db_n = int(self.retrieval_db.ivf_builder.ivf.n_images)
        if db_n == 0:
            return []
        prev_slot = self.world_kfs.frames[db_n]
        cpu_query = ImageFrame(
            int(query_frame.frame_id),
            int(query_frame.cam_id),
            float(query_frame.frame_time),
            query_frame.img.detach().cpu(),
            pp.Sim3(query_frame.T_WC.data.detach().cpu()),
            K=query_frame.K.detach().cpu() if query_frame.K is not None else None,
        )
        self.world_kfs.frames[db_n] = cpu_query
        try:
            return list(
                self.retrieval_db.update(
                    feat,
                    add_after_query=False,
                    k=min(k, db_n),
                    min_thresh=self.config["retrieval"]["min_thresh"],
                )
            )
        finally:
            self.world_kfs.frames[db_n] = prev_slot

    def _check_dimensions(self, rgb: np.ndarray) -> None:
        if self.rectifier is None or rgb.shape[:2] != (self.rectifier.height, self.rectifier.width):
            raise HTTPException(422, "JPEG dimensions differ from the raw map calibration.")

    def _apply_rectifier(self, rgb: np.ndarray) -> np.ndarray:
        self._check_dimensions(rgb)
        return self.rectifier.apply(rgb)

    @torch.no_grad()
    def align_session(
        self,
        agent_id: str,
        jpeg_bytes: bytes,
        *,
        coarse_pose: Optional[dict] = None,
        auto_reloc: bool = False,
        activate: bool = True,
        expected_session_id: Optional[str] = None,
        source: Optional[dict] = None,
    ) -> dict:
        with self.lock:
            self._require_map()
            assert self.camera is not None and self.world_kfs is not None and self.scene_model is not None
            session = self._get_session(agent_id)
            session.check_camera(expected_session_id, source)
            if len(self.world_kfs) == 0:
                raise HTTPException(status_code=409, detail="Cannot align against empty map.")

            rgb = self._apply_rectifier(_decode_jpeg_to_rgb(jpeg_bytes))
            img_slam = self.camera.to_slam(rgb, device=self.device)
            K_slam = self.camera.K_slam.to(self.device)
            live_frame = ImageFrame(
                self.global_frame_counter,
                0,
                time.time(),
                img_slam,
                pp.identity_Sim3(1, device=self.device),
                K=K_slam,
            )

            best_res: Optional[dict] = None
            ref_kf_idx_for_factor: Optional[int] = None

            if auto_reloc or coarse_pose is None:
                img_in = live_frame.img[None]
                img_shape = torch.tensor(img_in.shape[2:])[None].to(self.device)
                feat, _pos, _ = self.mast3r_model._encode_image(img_in, img_shape)
                cand_inds = self._query_retrieval_candidates(live_frame, feat, k=5)
                if not cand_inds:
                    return {"accepted": False, "reason": "NO_RETRIEVAL_CANDIDATES"}
                for idx in cand_inds[:3]:
                    cand_kf = self.world_kfs[int(idx)].to(self.device)
                    X_metric = cand_kf.T_WC.data[0, 7].item() * cand_kf.X_canon
                    res = self._compute_match_pairs_to_ref(live_frame, cand_kf, X_metric, cand_kf.get_average_conf())
                    if res and res.get("accepted"):
                        if best_res is None or res["inlier_count"] > best_res["inlier_count"]:
                            best_res = res
                            ref_kf_idx_for_factor = int(idx)
                if best_res is None:
                    return res or {"accepted": False, "reason": "AUTO_RELOC_MATCH_FAILED"}
            else:
                twc_coarse = camera_pose_to_twc(
                    coarse_pose["x"],
                    coarse_pose["y"],
                    coarse_pose["z"],
                    coarse_pose.get("yaw_deg", 0.0),
                    coarse_pose.get("pitch_deg", 0.0),
                )
                ref_frame, X_ref, C_ref, coverage = self._render_3dgs_as_ref_frame(twc_coarse)
                if ref_frame is None or X_ref is None or C_ref is None:
                    return {
                        "accepted": False,
                        "reason": "NO_3DGS_COVERAGE_AT_POSE",
                        "coverage": coverage,
                    }
                best_res = self._compute_match_pairs_to_ref(live_frame, ref_frame, X_ref, C_ref)
                if not best_res or not best_res.get("accepted"):
                    return best_res or {"accepted": False, "reason": "VISUAL_ALIGNMENT_REJECTED"}

                # Find nearest world keyframe to add a factor graph anchor link if overlapping
                cam_pos = torch.tensor(twc_coarse[:3, 3], dtype=torch.float32, device=self.device)
                best_dist = float("inf")
                for idx in range(len(self.world_kfs)):
                    d = float(torch.norm(self.world_kfs[idx].T_WC.data[0, :3].to(self.device) - cam_pos).item())
                    if d < best_dist:
                        best_dist = d
                        ref_kf_idx_for_factor = idx

            # Promote aligned live frame as an anchor World keyframe
            T_WC_opt: pp.Sim3 = best_res["T_WC"]
            live_frame.T_WC = T_WC_opt
            new_kf_idx = self.world_kfs.append(live_frame)
            self.embeddings[new_kf_idx] = [best_res["feat"], best_res["pos"]]
            self.retrieval_db.update(
                best_res["feat"],
                add_after_query=True,
                k=self.config["retrieval"]["k"],
                min_thresh=self.config["retrieval"]["min_thresh"],
            )
            if ref_kf_idx_for_factor is not None and self.factor_graph is not None:
                self.factor_graph.add_factors(
                    [ref_kf_idx_for_factor],
                    [new_kf_idx],
                    self.config["local_opt"]["min_match_frac"],
                    self.embeddings,
                )

            # Reset session tracker onto this newly locked World keyframe
            session.kf_view.active_kf_idx = new_kf_idx
            session.tracker = self._make_tracker(session.kf_view)
            session.tracker.last_embedding = [best_res["feat"], best_res["pos"]]
            self.states_sync_session_pose(session, T_WC_opt)
            session.T_W_from_S = T_WC_opt
            session.state = "ACTIVE" if activate else "ALIGNED"
            session.consecutive_lost = 0
            session.last_lost = False

            # Also add this aligned view as a keyframe into SceneModel so replay covers the join point
            img_size = (self.camera.H_slam, self.camera.W_slam)
            K_slam = self.camera.K_slam.to(self.device)
            pts = constrain_points_to_ray(img_size, live_frame.X_canon[None], K_slam).squeeze(0)
            pts_world_scale = (pts * T_WC_opt.data[0, 7].item()).reshape(self.camera.H_slam, self.camera.W_slam, 3)
            conf = (live_frame.get_average_conf() > 1.0).squeeze(-1).reshape(self.camera.H_slam, self.camera.W_slam)
            dense_point = torch.cat([pts_world_scale, conf[..., None]], dim=-1)
            self._commit_to_scene_model(
                rgb=rgb,
                timestamp=live_frame.frame_time,
                frame_id=self.global_frame_counter,
                T_WC=T_WC_opt,
                dense_point=dense_point,
                world_kf_idx=new_kf_idx,
                is_slam_keyframe=True,
                is_important=True,
                is_test=False,
                T_CkC=None,
                last_kf_frame_id=live_frame.frame_id,
            )
            self._update_session_depth(session, pts_world_scale[..., 2], self.global_frame_counter)
            session.last_source = session.last_integrated_source = source
            self.global_frame_counter += 1

            Twc_mat = pp.SE3(T_WC_opt.data[:, :7]).matrix()[0].detach().cpu().numpy()
            render_preview = self.render_view(Twc_mat)
            self.status_locked()
            return {
                "accepted": True,
                "agent_id": agent_id,
                "state": session.state,
                "world_kf_idx": new_kf_idx,
                "correspondences": best_res["correspondences"],
                "match_frac": best_res["match_frac"],
                "inlier_count": best_res["inlier_count"],
                "inlier_ratio": best_res["inlier_ratio"],
                "scale": best_res["scale"],
                "refined_pose": render_preview["pose"],
                "rendered_preview_b64": render_preview["jpeg_b64"],
                "depth_preview_b64": render_preview.get("depth_jpeg_b64"),
                "depth_range_m": render_preview.get("depth_range_m"),
            }

    def _update_session_depth(self, session: AgentSession, depth_2d: torch.Tensor, frame_id: int) -> None:
        jpeg_bytes, z_range = _colorize_depth_jpeg(depth_2d)
        seq = session.depth.seq + 1 if session.depth else 1
        session.depth = DepthPreview(seq, int(frame_id), jpeg_bytes, tuple(z_range))

    def states_sync_session_pose(self, session: AgentSession, T_WC: pp.Sim3) -> None:
        mat = pp.SE3(T_WC.data[:, :7]).matrix()[0].detach().cpu().tolist()
        session.last_pose_world = mat

    def _commit_to_scene_model(
        self,
        *,
        rgb: np.ndarray,
        timestamp: float,
        frame_id: int,
        T_WC: pp.Sim3,
        dense_point: torch.Tensor,
        world_kf_idx: int,
        is_slam_keyframe: bool,
        is_important: bool,
        is_test: bool,
        T_CkC: Optional[torch.Tensor],
        last_kf_frame_id: Optional[int],
    ) -> None:
        assert self.scene_model is not None and self.camera is not None
        t0 = time.perf_counter()
        mapper_index = len(self.scene_model.keyframes)
        self.related_frames.setdefault(world_kf_idx, []).append(mapper_index)

        Twc = pp.SE3(T_WC.data[:, :7].to(self.device))
        Twc = pp.quat2unit(Twc)
        Tcw = Twc.Inv().matrix()[0]
        image_for_mapper = self.camera.to_map(rgb, device=self.device)
        kf_map = Keyframe(
            image_for_mapper,
            f"{timestamp:08.4f}.jpg",
            bool(is_test),
            Tcw,
            mapper_index,
            frame_id,
            world_kf_idx,
            last_kf_frame_id if last_kf_frame_id is not None else frame_id,
            is_slam_keyframe,
            torch.tensor([self.camera.K_map[0, 0].item()], device=self.device),
            self.args,
            T_CkCf=T_CkC.to(self.device) if T_CkC is not None else None,
            point_map=dense_point[..., :3].to(self.device),
            point_conf=dense_point[..., 3].to(self.device),
            device_mapper=self.device,
        )

        # Propagate global BA pose updates cleanly across all existing SceneModel keyframes
        if is_slam_keyframe and len(self.scene_model.keyframes) > 0 and self.world_kfs is not None:
            n_cur = len(self.scene_model.keyframes)
            old_c2ws = torch.zeros(n_cur, 4, 4, device=self.device)
            new_c2ws = torch.zeros(n_cur, 4, 4, device=self.device)
            cam_centres = torch.zeros(n_cur, 3, device=self.device)
            for idx_m, frame_m in enumerate(self.scene_model.keyframes):
                old_Rt = frame_m.get_Rt().to(self.device)
                old_c2ws[idx_m] = torch.linalg.inv(old_Rt)
                frame_slam = self.world_kfs[frame_m.last_keyframe_index]
                T_WCk = pp.quat2unit(pp.SE3(frame_slam.T_WC.data[:, :7])).to(self.device)
                if frame_m.is_slam_keyframe or frame_m.T_CkCf is None:
                    T_WCf = T_WCk
                else:
                    T_sim_k = pp.Sim3(frame_slam.T_WC.data).to(self.device)
                    T_WCf_sim = T_sim_k.mul(pp.Sim3(frame_m.T_CkCf.data).to(self.device))
                    T_WCf = pp.SE3(pp.quat2unit(T_WCf_sim).data[:, :7])
                new_Rt = T_WCf.Inv().matrix()[0]
                frame_m.set_Rt(new_Rt.to(old_Rt.device))
                view_m = frame_m.get_Rt().transpose(0, 1).to(self.device)
                cam_centres[idx_m] = view_m.detach().inverse()[3, :3]
                new_c2ws[idx_m] = torch.linalg.inv(new_Rt)
            if len(self.scene_model.xyz) > 0:
                self.scene_model.rigid_transform_gs(old_c2ws, new_c2ws, cam_centres)

        self.scene_model.add_keyframe(kf_map)
        if is_important:
            self.scene_model.add_new_gaussians()
        num_iters = self.args.num_key_iterations if is_important else self.args.num_common_iterations
        if num_iters > 0 and len(self.scene_model.xyz) > 0:
            with torch.enable_grad():
                self.scene_model.optimization_loop(num_iters, is_important)
        self.total_map_time_s += time.perf_counter() - t0

    def _compute_dense_point(self, kf: ImageFrame, last_kf: ImageFrame, idx_k2l: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        assert self.camera is not None
        K_slam = self.camera.K_slam.to(self.device)
        Xkk = kf.X_canon
        idx_flat = idx_k2l[0]
        H, W = kf.img.shape[-2:]
        Twk = kf.T_WC
        Twl = last_kf.T_WC
        Tlk = Twl.Inv().mul(Twk)
        Xkk_calib = constrain_points_to_ray((H, W), Xkk[None], K_slam).squeeze(0)
        Xkk_match = Xkk_calib[idx_flat]
        Xkl_match = Tlk.Act(Xkk_match).reshape(H, W, 3)

        pkl = Xkl_match / Xkl_match[..., 2:].clamp_min(1e-6)
        pkl_es = (K_slam[None, None, ...] @ pkl[..., None]).squeeze(-1)[..., :2]
        uk, vk = torch.meshgrid(
            torch.arange(W, device=self.device),
            torch.arange(H, device=self.device),
            indexing="xy",
        )
        pll = torch.stack([uk, vk], dim=-1).float()
        resi = torch.norm(pkl_es - pll, dim=-1).reshape(-1)
        valid_pixel = 3.0
        conf_valid = torch.where(resi < valid_pixel, 1.0, 1.0 / (resi - valid_pixel + 1.0))

        Xkw = Twk.Act(Xkk_match)
        Tkw_se3 = pp.SE3(Twk.data[:, :7]).Inv()
        Xkk_match_map = Tkw_se3.Act(Xkw)
        Xkk_map_sorted = Tkw_se3.Act(Twk.Act(Xkk_calib))
        valid_range = (idx_flat >= 0) & (idx_flat < H * W)
        Xkk_map_sorted[idx_flat[valid_range]] = Xkk_match_map[valid_range]
        return Xkk_map_sorted.reshape(H, W, 3), conf_valid.reshape(H, W)

    @torch.no_grad()
    def ingest_frame(
        self,
        agent_id: str,
        jpeg_bytes: bytes,
        *,
        timestamp: Optional[float] = None,
        is_test: bool = False,
        expected_session_id: Optional[str] = None,
        source: Optional[dict] = None,
    ) -> dict:
        with self.lock:
            self._require_map()
            assert self.camera is not None and self.world_kfs is not None and self.scene_model is not None and self.factor_graph is not None
            session = self._get_session(agent_id)
            session.check_camera(expected_session_id, source)
            if session.state == "PAUSED":
                return {**self._session_summary(session), "skipped": "PAUSED"}

            rgb = _decode_jpeg_to_rgb(jpeg_bytes)
            self._check_dimensions(rgb)
            session.last_source = source
            ts = float(timestamp if timestamp is not None else time.time())
            qual, _ = assess_frame_quality(rgb, min_sharpness=20.0, min_luma=12.0)
            session.last_sharpness = round(qual.sharpness, 1)
            if not qual.accepted and session.frames_processed > 0:
                session.blur_skipped += 1
                return {**self._session_summary(session), "skipped": qual.reason, "sharpness": qual.sharpness}
            rgb = self._apply_rectifier(rgb)

            if session.mode == "auto_merge" and session.state == "UNALIGNED":
                result = self._ingest_unaligned_auto_merge(session, rgb, ts, is_test=is_test)
                if result.get("merged"):
                    session.last_integrated_source = source
                    result["last_integrated_source"] = source
                return result

            if session.state != "ACTIVE":
                raise HTTPException(
                    status_code=409,
                    detail=f"Session '{agent_id}' is {session.state}; align before streaming frames.",
                )

            img_slam = self.camera.to_slam(rgb, device=self.device)
            K_slam = self.camera.K_slam.to(self.device)
            frame_id = self.global_frame_counter

            if session.kf_view.active_kf_idx is None:
                # Frame 0 establishes World Frame W
                T_WC = pp.identity_Sim3(1, device=self.device)
                frame = ImageFrame(frame_id, 0, ts, img_slam, T_WC, K=K_slam)
                X_init, C_init, feat, pos = mast3r_inference_mono(self.mast3r_model, frame)
                frame.update_pointmap(X_init, C_init)
                world_kf_idx = self.world_kfs.append(frame)
                session.kf_view.active_kf_idx = world_kf_idx
                session.tracker.last_embedding = [feat, pos]
                self.embeddings[world_kf_idx] = [feat, pos]
                self.retrieval_db.update(
                    feat,
                    add_after_query=True,
                    k=self.config["retrieval"]["k"],
                    min_thresh=self.config["retrieval"]["min_thresh"],
                )
                point = constrain_points_to_ray((self.camera.H_slam, self.camera.W_slam), X_init[None], K_slam).squeeze(0).reshape(self.camera.H_slam, self.camera.W_slam, 3)
                point_valid = (frame.get_average_conf() > 1.5).squeeze(-1).reshape(self.camera.H_slam, self.camera.W_slam)
                dense_point = torch.cat([point, point_valid[..., None]], dim=-1)
                self._commit_to_scene_model(
                    rgb=rgb,
                    timestamp=ts,
                    frame_id=frame_id,
                    T_WC=T_WC,
                    dense_point=dense_point,
                    world_kf_idx=world_kf_idx,
                    is_slam_keyframe=True,
                    is_important=True,
                    is_test=is_test,
                    T_CkC=None,
                    last_kf_frame_id=frame_id,
                )
                self._update_session_depth(session, point[..., 2], frame_id)
                self.states_sync_session_pose(session, T_WC)
                session.frames_processed += 1
                session.consecutive_lost = 0
                session.last_lost = False
                session.last_frame_time = ts
                session.last_integrated_source = source
                self.global_frame_counter += 1
                self.status_locked()
                return {**self._session_summary(session), "frame_id": frame_id, "lost": False, "is_keyframe": True}

            last_kf_idx = session.kf_view.active_kf_idx
            prev_kf = self.world_kfs[last_kf_idx].to(self.device)
            T_WC_init = pp.quat2unit(pp.Sim3(prev_kf.T_WC.data).to(self.device))
            frame = ImageFrame(frame_id, 0, ts, img_slam, T_WC_init, K=K_slam)
            lost, is_kf, is_kf_map = session.tracker.track(frame)

            if lost:
                session.lost_count += 1
                # Prevent failed correspondence estimate from poisoning subsequent frames
                session.tracker.reset_idx_f2k()
                emb_prev = self.embeddings.get(last_kf_idx)
                if emb_prev is not None:
                    session.tracker.last_embedding = emb_prev
                # Attempt immediate ASMK relocalization before reporting lost
                reloc_res = self._try_reloc_frame(session, frame, prev_kf_idx=last_kf_idx)
                if reloc_res is None:
                    session.consecutive_lost += 1
                    session.last_lost = True
                    self.global_frame_counter += 1
                    self.status_locked()
                    return {**self._session_summary(session), "frame_id": frame_id, "lost": True, "is_keyframe": False}
                frame = reloc_res["frame"]
                last_kf_idx = int(reloc_res["ref_kf_idx"])
                prev_kf = self.world_kfs[last_kf_idx].to(self.device)
                emb_ref = self.embeddings.get(last_kf_idx)
                if emb_ref is not None:
                    session.tracker.last_embedding = emb_ref
                is_kf = True
                is_kf_map = True

            if is_kf:
                new_kf_idx = self.world_kfs.append(frame)
                session.kf_view.active_kf_idx = new_kf_idx
                (
                    idx_k2l,
                    _valid_match,
                    Xkk,
                    Ckk,
                    _Qkk,
                    _Xlk,
                    _Clk,
                    _Qlk,
                    feat_k,
                    pos_k,
                ) = mast3r_match_asymmetric(
                    self.config,
                    self.mast3r_model,
                    frame,
                    prev_kf,
                    embeddings_j=self.embeddings.get(last_kf_idx),
                )
                self.embeddings[new_kf_idx] = [feat_k, pos_k]
                session.tracker.last_embedding = [feat_k, pos_k]
                session.tracker.reset_idx_f2k()
                frame.update_pointmap(Xkk, Ckk)
                self.world_kfs[new_kf_idx] = frame

                retrieval_inds = self.retrieval_db.update(
                    feat_k,
                    add_after_query=True,
                    k=self.config["retrieval"]["k"],
                    min_thresh=self.config["retrieval"]["min_thresh"],
                )
                kf_neighbors = set(retrieval_inds)
                kf_neighbors.add(last_kf_idx)
                kf_neighbors.discard(new_kf_idx)
                kf_neighbors = [i for i in kf_neighbors if i in self.embeddings]
                if kf_neighbors:
                    self.factor_graph.add_factors(
                        kf_neighbors,
                        [new_kf_idx] * len(kf_neighbors),
                        self.config["local_opt"]["min_match_frac"],
                        self.embeddings,
                    )
                    self.factor_graph.solve_GN_calib()
                frame = self.world_kfs[new_kf_idx].to(self.device)
                prev_kf = self.world_kfs[last_kf_idx].to(self.device)
                point, point_valid = self._compute_dense_point(frame, prev_kf, idx_k2l)
                dense_point = torch.cat([point, point_valid[..., None]], dim=-1)
                self._commit_to_scene_model(
                    rgb=rgb,
                    timestamp=ts,
                    frame_id=frame_id,
                    T_WC=frame.T_WC,
                    dense_point=dense_point,
                    world_kf_idx=new_kf_idx,
                    is_slam_keyframe=True,
                    is_important=bool(is_kf_map or is_test),
                    is_test=is_test,
                    T_CkC=prev_kf.T_WC.Inv().mul(frame.T_WC).cpu(),
                    last_kf_frame_id=prev_kf.frame_id,
                )
            else:
                (
                    idx_k2l,
                    _valid_match,
                    Xkk,
                    Ckk,
                    _Qkk,
                    _Xlk,
                    _Clk,
                    _Qlk,
                    _feat,
                    _pos,
                ) = mast3r_match_asymmetric(
                    self.config,
                    self.mast3r_model,
                    frame,
                    prev_kf,
                    embeddings_j=self.embeddings.get(last_kf_idx),
                )
                frame.update_pointmap(Xkk, Ckk)
                point, point_valid = self._compute_dense_point(frame, prev_kf, idx_k2l)
                dense_point = torch.cat([point, point_valid[..., None]], dim=-1)
                self._commit_to_scene_model(
                    rgb=rgb,
                    timestamp=ts,
                    frame_id=frame_id,
                    T_WC=frame.T_WC,
                    dense_point=dense_point,
                    world_kf_idx=last_kf_idx,
                    is_slam_keyframe=False,
                    is_important=bool(is_kf_map or is_test),
                    is_test=is_test,
                    T_CkC=prev_kf.T_WC.Inv().mul(frame.T_WC).cpu(),
                    last_kf_frame_id=prev_kf.frame_id,
                )

            self._update_session_depth(session, point[..., 2], frame_id)
            self.states_sync_session_pose(session, frame.T_WC)
            session.frames_processed += 1
            session.consecutive_lost = 0
            session.last_lost = False
            session.last_frame_time = ts
            session.last_integrated_source = source
            self.global_frame_counter += 1
            self.status_locked()
            return {
                **self._session_summary(session),
                "frame_id": frame_id,
                "lost": False,
                "relocalized": bool(lost),
                "is_keyframe": bool(is_kf),
            }

    def _try_reloc_frame(self, session: AgentSession, frame: ImageFrame, prev_kf_idx: int) -> Optional[dict]:
        assert self.retrieval_db is not None and self.world_kfs is not None
        img_in = frame.img[None]
        img_shape = torch.tensor(img_in.shape[2:])[None].to(self.device)
        feat, _pos, _ = self.mast3r_model._encode_image(img_in, img_shape)
        cands = self._query_retrieval_candidates(frame, feat, k=self.config["retrieval"]["k"])
        for idx in cands:
            cand_kf = self.world_kfs[int(idx)].to(self.device)
            X_metric = cand_kf.T_WC.data[0, 7].item() * cand_kf.X_canon
            res = self._compute_match_pairs_to_ref(frame, cand_kf, X_metric, cand_kf.get_average_conf())
            if res and res.get("accepted"):
                frame.T_WC = res["T_WC"]
                session.kf_view.active_kf_idx = int(idx)
                return {"frame": frame, "ref_kf_idx": int(idx)}
        return None

    def _ingest_unaligned_auto_merge(
        self,
        session: AgentSession,
        rgb: np.ndarray,
        ts: float,
        *,
        is_test: bool = False,
    ) -> dict:
        """Track locally in Session S_B until visual overlap merges S_B into World W."""
        assert self.camera is not None and session.local_kfs is not None and session.local_tracker is not None and self.world_kfs is not None
        img_slam = self.camera.to_slam(rgb, device=self.device)
        K_slam = self.camera.K_slam.to(self.device)
        lid = session.local_frame_idx
        session.local_frame_idx += 1

        if len(session.local_kfs) == 0:
            T_SC = pp.identity_Sim3(1, device=self.device)
            frame = ImageFrame(lid, 0, ts, img_slam, T_SC, K=K_slam)
            X_init, C_init, feat, pos = mast3r_inference_mono(self.mast3r_model, frame)
            frame.update_pointmap(X_init, C_init)
            lkf_idx = session.local_kfs.append(frame)
            session.local_embeddings[lkf_idx] = (feat, pos)
            session.local_tracker.last_embedding = [feat, pos]
            is_kf = True
            is_imp = True
        else:
            prev = session.local_kfs.last_keyframe().to(self.device)
            frame = ImageFrame(lid, 0, ts, img_slam, pp.Sim3(prev.T_WC.data).to(self.device), K=K_slam)
            lost, is_kf, is_imp = session.local_tracker.track(frame)
            if lost:
                return {**self._session_summary(session), "buffered": len(session.local_buffer), "lost": True}
            if is_kf:
                lkf_idx = session.local_kfs.append(frame)
                X_cur, C_cur, feat, pos = mast3r_inference_mono(self.mast3r_model, frame)
                frame.update_pointmap(X_cur, C_cur)
                session.local_kfs[lkf_idx] = frame
                session.local_embeddings[lkf_idx] = (feat, pos)
            else:
                lkf_idx = len(session.local_kfs) - 1
                feat, pos = None, None

        if len(session.local_buffer) >= 64:
            session.local_buffer.pop(0)
        session.local_buffer.append(
            BufferedObs(
                timestamp=ts,
                rgb=rgb,
                T_SC=pp.Sim3(frame.T_WC.data.clone()),
                is_slam_kf=bool(is_kf),
                is_important=bool(is_imp),
                is_test=is_test,
                local_kf_idx=lkf_idx,
                X_canon=frame.X_canon.detach().clone(),
                C=frame.C.detach().clone(),
                feat=feat,
                pos=pos,
            )
        )
        z_local = constrain_points_to_ray((self.camera.H_slam, self.camera.W_slam), frame.X_canon[None], K_slam).squeeze(0).reshape(self.camera.H_slam, self.camera.W_slam, 3)[..., 2]
        self._update_session_depth(session, z_local, lid)
        session.frames_processed += 1
        session.last_frame_time = ts

        # Check overlap against World keyframes when a local keyframe completes (or every 5 frames)
        if len(self.world_kfs) > 0 and (is_kf or len(session.local_buffer) % 5 == 0):
            img_in = frame.img[None]
            img_shape = torch.tensor(img_in.shape[2:])[None].to(self.device)
            q_feat, _q_pos, _ = self.mast3r_model._encode_image(img_in, img_shape)
            cands = self._query_retrieval_candidates(frame, q_feat, k=5)
            for w_idx in cands[:3]:
                cand_kf = self.world_kfs[int(w_idx)].to(self.device)
                X_metric = cand_kf.T_WC.data[0, 7].item() * cand_kf.X_canon
                res = self._compute_match_pairs_to_ref(frame, cand_kf, X_metric, cand_kf.get_average_conf())
                if res and res.get("accepted"):
                    T_WC_now = res["T_WC"]
                    T_W_from_S = T_WC_now.mul(frame.T_WC.Inv())
                    self._merge_local_session_into_world(session, T_W_from_S, int(w_idx))
                    return {
                        **self._session_summary(session),
                        "merged": True,
                        "matched_world_kf": int(w_idx),
                        "inlier_count": res["inlier_count"],
                    }

        return {
            **self._session_summary(session),
            "merged": False,
            "buffered": len(session.local_buffer),
        }

    def _merge_local_session_into_world(self, session: AgentSession, T_W_from_S: pp.Sim3, matched_world_kf: int) -> None:
        assert self.camera is not None and self.world_kfs is not None and self.factor_graph is not None and self.retrieval_db is not None
        session.T_W_from_S = T_W_from_S
        session.state = "ACTIVE"
        local_to_world_kf: Dict[int, int] = {}
        K_slam = self.camera.K_slam.to(self.device)
        img_size = (self.camera.H_slam, self.camera.W_slam)

        for obs in session.local_buffer:
            T_WC_w = pp.quat2unit(T_W_from_S.mul(obs.T_SC.to(self.device)))
            img_slam = self.camera.to_slam(obs.rgb, device=self.device)
            fid = self.global_frame_counter
            self.global_frame_counter += 1
            kf = ImageFrame(fid, 0, obs.timestamp, img_slam, T_WC_w, K=K_slam)
            if obs.X_canon is not None and obs.C is not None:
                kf.update_pointmap(obs.X_canon.to(self.device), obs.C.to(self.device))
            else:
                X_m, C_m, _f, _p = mast3r_inference_mono(self.mast3r_model, kf)
                kf.update_pointmap(X_m, C_m)

            if obs.is_slam_kf or obs.local_kf_idx not in local_to_world_kf:
                w_idx = self.world_kfs.append(kf)
                local_to_world_kf[obs.local_kf_idx] = w_idx
                if obs.feat is not None and obs.pos is not None:
                    self.embeddings[w_idx] = [obs.feat, obs.pos]
                    self.retrieval_db.update(
                        obs.feat,
                        add_after_query=True,
                        k=self.config["retrieval"]["k"],
                        min_thresh=self.config["retrieval"]["min_thresh"],
                    )
                last_w_idx = matched_world_kf if len(local_to_world_kf) == 1 else list(local_to_world_kf.values())[-2]
                if last_w_idx in self.embeddings and w_idx in self.embeddings:
                    self.factor_graph.add_factors(
                        [last_w_idx],
                        [w_idx],
                        self.config["local_opt"]["min_match_frac"],
                        self.embeddings,
                    )
            else:
                w_idx = local_to_world_kf[obs.local_kf_idx]

            pts = constrain_points_to_ray(img_size, kf.X_canon[None], K_slam).squeeze(0)
            pts_w_scale = (pts * T_WC_w.data[0, 7].item()).reshape(self.camera.H_slam, self.camera.W_slam, 3)
            conf = (kf.get_average_conf() > 1.2).squeeze(-1).reshape(self.camera.H_slam, self.camera.W_slam)
            dense = torch.cat([pts_w_scale, conf[..., None]], dim=-1)
            self._commit_to_scene_model(
                rgb=obs.rgb,
                timestamp=obs.timestamp,
                frame_id=fid,
                T_WC=T_WC_w,
                dense_point=dense,
                world_kf_idx=w_idx,
                is_slam_keyframe=obs.is_slam_kf,
                is_important=obs.is_important,
                is_test=obs.is_test,
                T_CkC=None,
                last_kf_frame_id=fid,
            )
            session.kf_view.active_kf_idx = w_idx
            self.states_sync_session_pose(session, T_WC_w)

        session.tracker = self._make_tracker(session.kf_view)
        last_w = session.kf_view.active_kf_idx
        if last_w is not None and last_w in self.embeddings:
            session.tracker.last_embedding = self.embeddings[last_w]
        session.local_buffer.clear()

    def save_checkpoint(self, name: Optional[str] = None) -> dict:
        with self.lock:
            self._require_map()
            assert self.scene_model is not None and self.world_kfs is not None
            ckpt_name = name or self.map_id or f"world-{int(time.time())}"
            out_dir = self.checkpoint_root / ckpt_name
            out_dir.mkdir(parents=True, exist_ok=True)
            metrics = self.scene_model.save(str(out_dir), max(1e-3, self.total_map_time_s), max(1, self.global_frame_counter))

            slam_kfs_data = []
            for idx in range(len(self.world_kfs)):
                kf = self.world_kfs[idx]
                feat_pair = self.embeddings.get(idx)
                slam_kfs_data.append(
                    {
                        "frame_id": kf.frame_id,
                        "cam_id": kf.cam_id,
                        "frame_time": kf.frame_time,
                        "img": kf.img.detach().cpu(),
                        "T_WC": kf.T_WC.data.detach().cpu(),
                        "X_canon": kf.X_canon.detach().cpu(),
                        "C": kf.C.detach().cpu(),
                        "N": kf.N,
                        "N_updates": kf.N_updates,
                        "feat": feat_pair[0].detach().cpu() if feat_pair else None,
                        "pos": feat_pair[1].detach().cpu() if feat_pair else None,
                    }
                )

            scene_kfs_data = []
            for kf_m in self.scene_model.keyframes:
                scene_kfs_data.append(
                    {
                        "image_0": kf_m.image_pyr[0].detach().cpu(),
                        "image_name": kf_m.image_name,
                        "is_test": kf_m.is_test,
                        "Rt": kf_m.get_Rt().detach().cpu(),
                        "index": kf_m.index,
                        "global_frame_id": kf_m.global_frame_id,
                        "last_keyframe_index": kf_m.last_keyframe_index,
                        "last_keyframe_frame_id": kf_m.last_keyframe_frame_id,
                        "is_slam_keyframe": kf_m.is_slam_keyframe,
                        "f": kf_m.f.detach().cpu(),
                        "T_CkCf": kf_m.T_CkCf.detach().cpu() if kf_m.T_CkCf is not None else None,
                        "point_map": kf_m.point_map.squeeze(0).permute(1, 2, 0).detach().cpu(),
                        "mono_depth_conf": kf_m.mono_depth_conf.squeeze(0).squeeze(0).detach().cpu(),
                        "exposure": kf_m.exposure.detach().cpu(),
                    }
                )

            opt_state = {}
            for k, v in self.scene_model.optimizer.params.items():
                entry = {}
                if "exp_avg" in v:
                    entry["exp_avg"] = v["exp_avg"].detach().cpu()
                if "exp_avg_sq" in v:
                    entry["exp_avg_sq"] = v["exp_avg_sq"].detach().cpu()
                if "lr" in v:
                    lr_val = v["lr"]
                    entry["lr"] = lr_val.detach().cpu() if isinstance(lr_val, torch.Tensor) else float(lr_val)
                opt_state[k] = entry

            state_payload = {
                "version": 2,
                "map_id": self.map_id,
                "intrinsics": self.intrinsics,
                "raw_intrinsics": self.raw_intrinsics,
                "global_frame_counter": self.global_frame_counter,
                "total_map_time_s": self.total_map_time_s,
                "gaussian_params": {k: v["val"].detach().cpu() for k, v in self.scene_model.gaussian_params.items()},
                "optimizer_state": opt_state,
                "mlp_cov": self.scene_model.mlp_cov.state_dict(),
                "num_clusters": int(self.scene_model.num_clusters),
                "registered_hashes": self.scene_model.registered_hashes.detach().cpu(),
                "slam_kfs": slam_kfs_data,
                "scene_kfs": scene_kfs_data,
                "related_frames": self.related_frames,
            }
            ckpt_path = out_dir / "vslam_state.pt"
            torch.save(state_payload, ckpt_path)
            return {
                "checkpoint": ckpt_name,
                "path": str(out_dir),
                "metrics": metrics,
                **self.status_locked(),
            }

    def load_checkpoint(self, name: str) -> dict:
        with self.lock:
            ckpt_dir = self.checkpoint_root / name
            ckpt_path = ckpt_dir / "vslam_state.pt"
            if not ckpt_path.exists():
                raise HTTPException(status_code=404, detail=f"Checkpoint '{name}' missing vslam_state.pt")
            payload = torch.load(ckpt_path, map_location="cpu", weights_only=False)
            intr = payload.get("raw_intrinsics") or payload["intrinsics"]
            self.init_new_map(
                width=intr["width"],
                height=intr["height"],
                calibration=intr["calibration"],
                map_id=payload.get("map_id", name),
            )
            assert self.scene_model is not None and self.world_kfs is not None and self.retrieval_db is not None

            for key, tensor in payload["gaussian_params"].items():
                self.scene_model.gaussian_params[key]["val"] = tensor.to(self.device)
                self.scene_model.gaussian_params[key].pop("exp_avg", None)
                self.scene_model.gaussian_params[key].pop("exp_avg_sq", None)
            self.scene_model.mlp_cov.load_state_dict({k: v.to(self.device) for k, v in payload["mlp_cov"].items()})
            self.scene_model.mlp_params = {
                "mlp_cov_" + n.replace(".", "_"): {"val": p, "lr": self.args.mlp_cov_lr_init}
                for n, p in self.scene_model.mlp_cov.named_parameters()
            }
            self.scene_model.num_clusters = int(payload["num_clusters"])
            self.scene_model.registered_hashes = payload["registered_hashes"].to(self.device)
            self.scene_model.reset_optimizer()
            opt_state = payload.get("optimizer_state", {})
            for key, entry in opt_state.items():
                if key not in self.scene_model.optimizer.params:
                    continue
                target_param = self.scene_model.optimizer.params[key]
                if "exp_avg" in entry:
                    target_param["exp_avg"] = entry["exp_avg"].to(self.device)
                if "exp_avg_sq" in entry:
                    target_param["exp_avg_sq"] = entry["exp_avg_sq"].to(self.device)
                if "lr" in entry:
                    lr_val = entry["lr"]
                    target_param["lr"] = lr_val.to(self.device) if isinstance(lr_val, torch.Tensor) else float(lr_val)
            # Ensure per-Gaussian lr tensor for keys in lr_dict (e.g. xyz) matches loaded val shape
            n_gs = int(self.scene_model.xyz.shape[0])
            for lr_key, lr_meta in self.scene_model.lr_dict.items():
                if lr_key in self.scene_model.gaussian_params:
                    val_t = self.scene_model.gaussian_params[lr_key]["val"]
                    cur_lr = self.scene_model.gaussian_params[lr_key].get("lr")
                    if not isinstance(cur_lr, torch.Tensor) or cur_lr.shape != val_t.shape:
                        self.scene_model.gaussian_params[lr_key]["lr"] = torch.full_like(
                            val_t, float(lr_meta["lr_init"])
                        )

            for item in payload["scene_kfs"]:
                kf_m = Keyframe(
                    item["image_0"].to(self.device),
                    item["image_name"],
                    item["is_test"],
                    item["Rt"].to(self.device),
                    item["index"],
                    item["global_frame_id"],
                    item["last_keyframe_index"],
                    item["last_keyframe_frame_id"],
                    item["is_slam_keyframe"],
                    item["f"].to(self.device),
                    self.args,
                    T_CkCf=item["T_CkCf"].to(self.device) if item["T_CkCf"] is not None else None,
                    point_map=item["point_map"].to(self.device),
                    point_conf=item["mono_depth_conf"].to(self.device),
                    device_mapper=self.device,
                )
                with torch.no_grad():
                    kf_m.exposure.copy_(item["exposure"].to(self.device))
                self.scene_model.add_keyframe(kf_m)

            K_slam = self.camera.K_slam.to(self.device)
            for idx, skf in enumerate(payload["slam_kfs"]):
                frame = ImageFrame(
                    skf["frame_id"],
                    skf["cam_id"],
                    skf["frame_time"],
                    skf["img"].to(self.device),
                    pp.Sim3(skf["T_WC"].to(self.device)),
                    K=K_slam,
                )
                frame.X_canon = skf["X_canon"].to(self.device)
                frame.C = skf["C"].to(self.device)
                frame.N = skf["N"]
                frame.N_updates = skf["N_updates"]
                self.world_kfs[idx] = frame
                if skf["feat"] is not None and skf["pos"] is not None:
                    feat_gpu = skf["feat"].to(self.device)
                    pos_gpu = skf["pos"].to(self.device)
                    self.embeddings[idx] = [feat_gpu, pos_gpu]
                    self.retrieval_db.update(
                        feat_gpu,
                        add_after_query=True,
                        k=self.config["retrieval"]["k"],
                        min_thresh=self.config["retrieval"]["min_thresh"],
                    )

            self.related_frames = {int(k): list(v) for k, v in payload["related_frames"].items()}
            self.global_frame_counter = int(payload["global_frame_counter"])
            self.total_map_time_s = float(payload["total_map_time_s"])
            self._cached_scene = None
            self._cached_nav_grid = None
            return {"loaded": name, **self.status_locked()}

    def scene_preview(self, max_points: int = 8000) -> dict:
        acquired = self.lock.acquire(blocking=False)
        if not acquired:
            if self._cached_scene is not None and self._cached_scene[0][0] == self.map_id:
                return self._cached_scene[1]
            self.lock.acquire()
        try:
            self._require_map()
            assert self.scene_model is not None and self.world_kfs is not None
            cache_key = (self.map_id, self.global_frame_counter, int(max_points), len(self.sessions))
            if self._cached_scene is not None and self._cached_scene[0] == cache_key:
                return {**self.status_locked(), "points": self._cached_scene[1]["points"], "cameras": self._cached_scene[1]["cameras"]}

            pts_out: List[List[float]] = []
            if len(self.scene_model.xyz) > 0:
                xyz = self.scene_model.xyz.detach()
                # Convert SH degree-0 DC coefficients back to RGB [0..1]
                c0 = 0.28209479177387814
                rgb = (self.scene_model.f_dc.detach()[:, 0, :] * c0 + 0.5).clamp(0.0, 1.0)
                opacity = self.scene_model.opacity.detach().squeeze(-1)
                mask = opacity > 0.1
                if int(mask.sum().item()) > 0:
                    xyz = xyz[mask]
                    rgb = rgb[mask]
                n_pts = int(xyz.shape[0])
                if n_pts > max_points:
                    stride = max(1, n_pts // max_points)
                    xyz = xyz[::stride][:max_points]
                    rgb = rgb[::stride][:max_points]
                combined = torch.cat([xyz, rgb], dim=-1).cpu().numpy()
                pts_out = np.round(combined, 4).tolist()

            cameras = []
            for idx in range(len(self.world_kfs)):
                kf = self.world_kfs[idx]
                twc = pp.SE3(kf.T_WC.data[:, :7]).matrix()[0].detach().cpu().numpy()
                cameras.append({"kf_idx": idx, "frame_id": kf.frame_id, **twc_to_camera_pose(twc)})

            out = {
                **self.status_locked(),
                "points": pts_out,
                "cameras": cameras,
            }
            self._cached_scene = (cache_key, out)
            return out
        finally:
            self.lock.release()

    def nav_grid(self, *, resolution: float = 0.05, known_cam_height_m: Optional[float] = None) -> dict:
        acquired = self.lock.acquire(blocking=False)
        if not acquired:
            if self._cached_nav_grid is not None and self._cached_nav_grid[0][0] == self.map_id:
                return self._cached_nav_grid[1]
            self.lock.acquire()
        try:
            self._require_map()
            assert self.scene_model is not None and self.world_kfs is not None
            cache_key = (
                self.map_id,
                self.global_frame_counter,
                round(float(resolution), 4),
                round(float(known_cam_height_m), 4) if known_cam_height_m is not None else None,
            )
            if self._cached_nav_grid is not None and self._cached_nav_grid[0] == cache_key:
                return self._cached_nav_grid[1]
            if len(self.scene_model.xyz) == 0:
                return {"width": 0, "height": 0, "resolution": resolution, "cells": [], "frontiers": [], "assignments": {}}
            xyz = self.scene_model.xyz.detach().cpu().numpy()
            opacity = self.scene_model.opacity.detach().cpu().numpy()
            cam_pos = []
            for idx in range(len(self.world_kfs)):
                twc = pp.SE3(self.world_kfs[idx].T_WC.data[:, :7]).matrix()[0].detach().cpu().numpy()
                cam_pos.append(twc[:3, 3])
            cam_arr = np.asarray(cam_pos, dtype=np.float32) if cam_pos else None
            grid = build_occupancy_grid(
                xyz,
                opacity,
                camera_positions=cam_arr,
                resolution=resolution,
                known_cam_height_m=known_cam_height_m,
            )
            agent_poses = {}
            for aid, s in self.sessions.items():
                if s.last_pose_world is not None:
                    agent_poses[aid] = twc_to_camera_pose(np.array(s.last_pose_world))
            grid["assignments"] = allocate_agent_frontiers(grid.get("frontiers", []), agent_poses)
            out = {**grid, "map_id": self.map_id}
            self._cached_nav_grid = (cache_key, out)
            return out
        finally:
            self.lock.release()

    def list_checkpoints(self) -> List[dict]:
        items = []
        for entry in sorted(self.checkpoint_root.iterdir()):
            if not entry.is_dir():
                continue
            ckpt = entry / "vslam_state.pt"
            meta = entry / "metadata.json"
            info = {"name": entry.name, "resumable": ckpt.exists(), "has_metadata": meta.exists()}
            if meta.exists():
                try:
                    m = json.loads(meta.read_text())
                    info["num_keyframes"] = m.get("num keyframes")
                except Exception:
                    pass
            items.append(info)
        return items

    def _session_summary(self, s: AgentSession) -> dict:
        pose = None
        if s.last_pose_world is not None:
            pose = twc_to_camera_pose(np.array(s.last_pose_world))
        return {
            "agent_id": s.agent_id,
            "session_id": s.session_id,
            "mode": s.mode,
            "state": s.state,
            "frames_processed": s.frames_processed,
            "lost_count": s.lost_count,
            "consecutive_lost": s.consecutive_lost,
            "last_lost": s.last_lost,
            "last_source": s.last_source,
            "last_integrated_source": s.last_integrated_source,
            "active_kf_idx": s.kf_view.active_kf_idx,
            "buffered_frames": len(s.local_buffer),
            "blur_skipped": s.blur_skipped,
            "last_sharpness": s.last_sharpness,
            "depth_seq": s.depth.seq if s.depth else 0,
            "depth_range_m": s.depth.depth_range if s.depth else None,
            "pose": pose,
        }

    def status_locked(self) -> dict:
        fps = self.global_frame_counter / self.total_map_time_s if self.total_map_time_s > 0.0 else 0.0
        out = {
            "ready": True,
            "busy": False,
            "device": self.device,
            "frame_transport": "jpeg-v1",
            "http_keep_alive_s": HTTP_KEEP_ALIVE_S,
            "map_id": self.map_id,
            "map_instance_id": self.map_instance_id,
            "raw_intrinsics": self.raw_intrinsics,
            "intrinsics": self.intrinsics,
            "frames": self.global_frame_counter,
            "world_keyframes": len(self.world_kfs) if self.world_kfs is not None else 0,
            "retrieval_images": int(self.retrieval_db.ivf_builder.ivf.n_images) if self.retrieval_db else 0,
            "cuda_allocated_bytes": torch.cuda.memory_allocated(self.device),
            "map_keyframes": len(self.scene_model.keyframes) if self.scene_model is not None else 0,
            "gaussians": int(self.scene_model.n_active_gaussians) if self.scene_model is not None else 0,
            "map_time_s": round(self.total_map_time_s, 3),
            "fps": round(fps, 3),
            "sessions": {aid: self._session_summary(s) for aid, s in self.sessions.items()},
        }
        self._last_status = out
        return out

    def status_snapshot(self) -> dict:
        if self.lock.acquire(blocking=False):
            try:
                return self.status_locked()
            finally:
                self.lock.release()
        if self._last_status is not None:
            return {**self._last_status, "busy": True}
        return {
            "ready": True,
            "busy": True,
            "device": self.device,
            "map_id": self.map_id,
            "map_instance_id": self.map_instance_id,
            "raw_intrinsics": self.raw_intrinsics,
            "intrinsics": self.intrinsics,
            "frames": self.global_frame_counter,
            "world_keyframes": 0,
            "map_keyframes": 0,
            "gaussians": 0,
            "map_time_s": round(self.total_map_time_s, 3),
            "fps": 0.0,
            "sessions": {},
        }


# --- FastAPI Transport Models & Application ---


class NewMapBody(BaseModel):
    width: int = Field(ge=64, le=4096)
    height: int = Field(ge=64, le=4096)
    calibration: List[float] = Field(min_length=4, max_length=12)
    map_id: Optional[str] = None
    num_key_iterations: int = Field(default=12, ge=1, le=200)
    num_common_iterations: int = Field(default=4, ge=0, le=200)


class SaveLoadBody(BaseModel):
    name: Optional[str] = None


class StartSessionBody(BaseModel):
    agent_id: str = Field(min_length=1, max_length=64)
    mode: str = "auto"


class PoseBody(BaseModel):
    x: float
    y: float
    z: float
    yaw_deg: float = 0.0
    pitch_deg: float = 0.0
    width: Optional[int] = None
    height: Optional[int] = None


class CameraSource(BaseModel):
    frame_id: str = Field(min_length=1, max_length=256)
    camera_id: Optional[str] = None
    relay_session: Optional[str] = None
    robot_id: Optional[str] = None
    ros_stamp_ns: Optional[str] = Field(default=None, pattern=r"^[0-9]{1,20}$")
    ros_frame_id: Optional[str] = None
    image_topic: Optional[str] = None
    camera_info_topic: Optional[str] = None
    calibration_sha256: Optional[str] = None


class CameraRequest(BaseModel):
    jpeg_b64: str
    expected_session_id: Optional[str] = None
    source: Optional[CameraSource] = None


class AlignSessionBody(CameraRequest):
    coarse_pose: Optional[PoseBody] = None
    auto_reloc: bool = False
    activate: bool = True


class FrameIngestBody(CameraRequest):
    timestamp: Optional[float] = None
    is_test: bool = False


class LiveFrameMetadata(BaseModel):
    timestamp: float = Field(allow_inf_nan=False)
    expected_session_id: str = Field(min_length=1, max_length=64)
    source: CameraSource
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


def create_worker_app(engine: UnifiedWorldEngine) -> FastAPI:
    app = FastAPI(title="ARTDECO Unified World Worker", version="1.0")

    @app.get("/health")
    def health():
        return engine.status_snapshot()

    @app.get("/maps/checkpoints")
    def checkpoints():
        return {"checkpoints": engine.list_checkpoints()}

    @app.post("/maps/new")
    def new_map(body: NewMapBody):
        return engine.init_new_map(
            width=body.width,
            height=body.height,
            calibration=body.calibration,
            map_id=body.map_id,
            num_key_iterations=body.num_key_iterations,
            num_common_iterations=body.num_common_iterations,
        )

    @app.post("/maps/save")
    def save_map(body: SaveLoadBody):
        return engine.save_checkpoint(body.name)

    @app.post("/maps/load")
    def load_map(body: SaveLoadBody):
        if not body.name:
            raise HTTPException(status_code=400, detail="Checkpoint name is required")
        return engine.load_checkpoint(body.name)

    @app.get("/maps/scene_preview")
    def scene_preview(max_points: int = 8000):
        return engine.scene_preview(max_points=max_points)

    @app.get("/maps/nav_grid")
    def nav_grid(resolution: float = 0.05, known_cam_height_m: Optional[float] = None):
        return engine.nav_grid(resolution=resolution, known_cam_height_m=known_cam_height_m)

    @app.post("/maps/render_view")
    def render_view(body: PoseBody):
        twc = camera_pose_to_twc(body.x, body.y, body.z, body.yaw_deg, body.pitch_deg)
        return engine.render_view(twc, width=body.width, height=body.height)

    @app.post("/sessions/start")
    def start_session(body: StartSessionBody):
        return engine.start_session(body.agent_id, mode=body.mode)

    @app.post("/sessions/{agent_id}/pause")
    def pause_session(agent_id: str):
        return engine.pause_session(agent_id)

    @app.post("/sessions/{agent_id}/resume")
    def resume_session(agent_id: str):
        return engine.resume_session(agent_id)

    @app.post("/sessions/{agent_id}/align")
    def align_session(agent_id: str, body: AlignSessionBody):
        from base64 import b64decode

        raw = b64decode(body.jpeg_b64)
        pose_dict = body.coarse_pose.model_dump() if body.coarse_pose is not None else None
        return engine.align_session(
            agent_id,
            raw,
            coarse_pose=pose_dict,
            auto_reloc=body.auto_reloc,
            activate=body.activate,
            expected_session_id=body.expected_session_id,
            source=body.source.model_dump() if body.source else None,
        )

    @app.get("/sessions/{agent_id}/depth.jpg")
    def session_depth(agent_id: str, session_id: Optional[str] = None, after_seq: int = 0):
        session = engine.sessions.get(agent_id)
        if session is None:
            raise HTTPException(status_code=404, detail=f"Unknown session agent_id: {agent_id}")
        if session_id is not None and session_id != session.session_id:
            raise HTTPException(409, "The depth session changed.")
        preview = session.depth
        if not preview or not preview.jpeg or preview.seq <= after_seq:
            return Response(status_code=204, headers={"Cache-Control": "no-store"})
        headers = {
            "Cache-Control": "no-store",
            "X-Depth-Session": session.session_id,
            "X-Depth-Seq": str(preview.seq),
            "X-Depth-Frame-Id": str(preview.frame_id),
            "X-Depth-Range": json.dumps(preview.depth_range),
        }
        return Response(content=preview.jpeg, media_type="image/jpeg", headers=headers)

    @app.post("/sessions/{agent_id}/frame.jpg")
    def live_frame(
        agent_id: str,
        raw: bytes = Body(media_type="image/jpeg"),
        x_frame_metadata: str = Header(max_length=4096),
    ):
        try:
            body = LiveFrameMetadata.model_validate_json(x_frame_metadata)
        except ValidationError as error:
            raise HTTPException(422, "Invalid camera metadata.") from error
        digest = hashlib.sha256(raw).hexdigest()
        if digest != body.sha256:
            raise HTTPException(422, "Camera JPEG digest mismatch.")
        start = time.monotonic()
        result = engine.ingest_frame(
            agent_id, raw, timestamp=body.timestamp, is_test=False,
            expected_session_id=body.expected_session_id, source=body.source.model_dump(),
        )
        return {**result, "jpeg_sha256": digest, "worker_ms": round(1000 * (time.monotonic() - start), 2)}

    @app.post("/sessions/{agent_id}/frame")
    def ingest_frame(agent_id: str, body: FrameIngestBody):
        from base64 import b64decode

        raw = b64decode(body.jpeg_b64)
        return engine.ingest_frame(
            agent_id, raw, timestamp=body.timestamp, is_test=body.is_test,
            expected_session_id=body.expected_session_id,
            source=body.source.model_dump() if body.source else None,
        )

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="ARTDECO Unified World GPU Worker")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=18575)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--config", default="config/base.yaml")
    parser.add_argument("--checkpoint-dir", default="results/world_checkpoints")
    parser.add_argument("--autoload", default="", help="Optional checkpoint name to load on startup")
    cli = parser.parse_args()

    engine = UnifiedWorldEngine(
        device=cli.device,
        config_path=cli.config,
        checkpoint_root=cli.checkpoint_dir,
    )
    if cli.autoload:
        engine.load_checkpoint(cli.autoload)
    app = create_worker_app(engine)
    uvicorn.run(app, host=cli.host, port=cli.port, log_level="info", timeout_keep_alive=HTTP_KEEP_ALIVE_S)


if __name__ == "__main__":
    main()
