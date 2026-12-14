"""Unit and route tests for Unified World geometry, transport, and Scout endpoints."""

from __future__ import annotations

from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import math
import socket
import threading
import time

import cv2
from fastapi.testclient import TestClient
import numpy as np
import pytest

from teach_and_find.config import (
    AssistantSettings,
    MobileSettings,
    Settings,
    TelemetrySettings,
    WorldModelSettings,
)
from teach_and_find.mobile.api import create_app
from teach_and_find.world_model.geometry import (
    camera_pose_to_twc,
    ransac_sim3,
    rotmat_to_quat_xyzw,
    twc_to_camera_pose,
    umeyama_sim3,
)
from teach_and_find.world_model.nav_grid import allocate_agent_frontiers, build_occupancy_grid
from teach_and_find.world_model.preprocessing import IsotropicRectifier, assess_frame_quality
from teach_and_find.world_model.service import WorldWorkerClient


def test_camera_pose_roundtrip_and_quat():
    for yaw in [0.0, 42.5, -90.0, 165.0]:
        for pitch in [0.0, 15.0, -20.0]:
            twc = camera_pose_to_twc(1.2, -0.3, 2.7, yaw_deg=yaw, pitch_deg=pitch)
            assert twc.shape == (4, 4)
            assert abs(np.linalg.det(twc[:3, :3]) - 1.0) < 1e-5
            back = twc_to_camera_pose(twc)
            assert abs(back["x"] - 1.2) < 1e-5
            assert abs(back["y"] + 0.3) < 1e-5
            assert abs(back["z"] - 2.7) < 1e-5
            assert abs(back["yaw_deg"] - yaw) < 1e-3
            assert abs(back["pitch_deg"] - pitch) < 1e-3
            q = rotmat_to_quat_xyzw(twc[:3, :3])
            assert abs(float(np.linalg.norm(q)) - 1.0) < 1e-5


def test_ransac_sim3_recovers_transform_with_outliers():
    rng = np.random.default_rng(7)
    src = rng.uniform(-2.0, 2.0, size=(120, 3))
    twc = camera_pose_to_twc(0.5, -0.2, 0.8, yaw_deg=25.0, pitch_deg=-5.0)
    R_gt = twc[:3, :3]
    t_gt = np.array([0.45, -0.15, 0.65], dtype=np.float32)
    s_gt = 1.75
    dst = s_gt * (src @ R_gt.T) + t_gt
    # Inject 25% gross outliers
    dst[:30] += rng.uniform(-8.0, 8.0, size=(30, 3))

    R, t, s, inliers = ransac_sim3(src, dst, num_iters=300, inlier_thresh=0.05, seed=1)
    assert int(inliers.sum()) >= 85
    assert abs(s - s_gt) < 0.02
    assert float(np.linalg.norm(t - t_gt)) < 0.02
    assert float(np.linalg.norm(R - R_gt)) < 0.02

    R_clean, t_clean, s_clean = umeyama_sim3(src[30:], dst[30:])
    assert abs(s_clean - s_gt) < 1e-4
    assert float(np.linalg.norm(t_clean - t_gt)) < 1e-4
    assert float(np.linalg.norm(R_clean - R_gt)) < 1e-4


def test_worker_client_requires_loopback_origin():
    with pytest.raises(ValueError, match="loopback"):
        WorldWorkerClient(WorldModelSettings(enabled=True, worker_url="http://192.168.1.5:18575"))
    with pytest.raises(ValueError, match="loopback"):
        WorldWorkerClient(WorldModelSettings(enabled=True, worker_url="https://127.0.0.1:18575"))


class _StubRuntime:
    def __init__(self, jpeg_bytes: bytes):
        self._jpeg = jpeg_bytes
        self._fid = 0
        self.telemetry_sink = None
        self.audit_sink = None
        self.tracking_feed = None

    def start(self):
        return None

    def close(self):
        return None

    def status(self, *_args):
        return {"connected": True, "control": {}, "camera": {}}

    def advance_frame(self):
        self._fid += 1

    def frame(self, *_args, **_kwargs):
        from types import SimpleNamespace

        h, w = cv2.imdecode(np.frombuffer(self._jpeg, np.uint8), cv2.IMREAD_COLOR).shape[:2]
        return (
            SimpleNamespace(
                age=lambda *_: 0.1,
                provenance={"intrinsics": {"width": w, "height": h, "K": [w, 0., w/2, 0., h, h/2, 0., 0., 1.]}},
                frame_id=f"f-{self._fid}",
                width=640,
                height=480,
                captured_at=f"2026-12-12T10:00:{self._fid:02d}.500000+00:00",
            ),
            self._jpeg,
        )


def _start_stub_worker():
    state = {"calls": [], "paused": False, "aligned": False}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            return None

        def _reply(self, code: int, obj: dict):
            raw = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            state["calls"].append(("GET", self.path))
            if self.path == "/health":
                self._reply(
                    200,
                    {
                        "ready": True,
                        "map_id": "m1",
                        "gaussians": 100,
                        "world_keyframes": 2,
                        "sessions": {"puppypi_1": {"state": "PAUSED" if state["paused"] else "ACTIVE"}},
                    },
                )
            elif self.path == "/maps/checkpoints":
                self._reply(200, {"checkpoints": [{"name": "ckpt1", "resumable": True, "num_keyframes": 2}]})
            elif self.path.startswith("/maps/scene_preview"):
                self._reply(200, {"ready": True, "points": [[0, 0, 1, 1, 0, 0]], "cameras": []})
            elif self.path == "/sessions/puppypi_1/depth.jpg":
                jpg = b"\xff\xd8\xff\xe0DEPTH\xff\xd9"
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(jpg)))
                self.send_header("X-Depth-Seq", "3")
                self.send_header("X-Depth-Frame-Id", "12")
                self.end_headers()
                self.wfile.write(jpg)
            else:
                self._reply(404, {"detail": "not found"})

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length) or b"{}")
            state["calls"].append(("POST", self.path, body))
            if self.path == "/maps/new":
                self._reply(200, {"ready": True, "map_id": body.get("map_id", "m1"), "gaussians": 0})
            elif self.path == "/maps/save":
                self._reply(200, {"checkpoint": body.get("name", "ckpt1"), "ready": True})
            elif self.path == "/maps/load":
                self._reply(200, {"loaded": body.get("name"), "ready": True})
            elif self.path == "/maps/render_view":
                self._reply(200, {"jpeg_b64": "ZmFrZQ==", "coverage": 0.9, "pose": body})
            elif self.path == "/sessions/start":
                self._reply(200, {"agent_id": body["agent_id"], "state": "ACTIVE", "mode": body["mode"]})
            elif self.path.endswith("/pause"):
                state["paused"] = True
                self._reply(200, {"agent_id": "puppypi_1", "state": "PAUSED"})
            elif self.path.endswith("/resume"):
                state["paused"] = False
                self._reply(200, {"agent_id": "puppypi_1", "state": "ACTIVE"})
            elif self.path.endswith("/align"):
                coarse = body.get("coarse_pose") or {}
                if coarse.get("x", 0) > 10:
                    self._reply(200, {"accepted": False, "reason": "NO_3DGS_COVERAGE_AT_POSE"})
                else:
                    state["aligned"] = True
                    self._reply(200, {"accepted": True, "inlier_count": 320, "scale": 1.02, "refined_pose": coarse})
            elif self.path.endswith("/frame"):
                self._reply(200, {"agent_id": "puppypi_1", "state": "ACTIVE", "frame_id": 0, "lost": False})
            else:
                self._reply(404, {"detail": "not found"})

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, state


def _make_settings(tmp_path, *, world_enabled: bool, worker_url: str = "http://127.0.0.1:18575") -> Settings:
    return Settings(
        assistant=AssistantSettings(data_dir=str(tmp_path), evidence_wal=False),
        mobile=MobileSettings(pairing_token="test-token"),
        telemetry=TelemetrySettings(enabled=False),
        world_model=WorldModelSettings(enabled=world_enabled, worker_url=worker_url, stream_hz=20.0),
    )


def test_world_model_disabled_returns_explicit_state(tmp_path):
    cfg = _make_settings(tmp_path, world_enabled=False)
    app = create_app(cfg, runtime=_StubRuntime(b"jpg"))
    with TestClient(app, headers={"Origin": "http://testserver"}) as client:
        assert client.post("/api/session", json={"token": "test-token"}).status_code == 200
        ov = client.get("/api/world-model")
        assert ov.status_code == 200
        assert ov.json()["local"]["enabled"] is False
        assert ov.json()["worker"]["reason"] == "WORLD_MODEL_DISABLED"

        denied = client.post("/api/world-model/maps/new", json={"map_id": "x"})
        assert denied.status_code == 503
        assert denied.json()["error"]["code"] == "WORLD_MODEL_DISABLED"


def test_world_model_unavailable_worker_returns_honest_overview(tmp_path):
    # Bind an unused port and immediately close it so /health hits connection refused cleanly.
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        dead_port = s.getsockname()[1]
    cfg = _make_settings(tmp_path, world_enabled=True, worker_url=f"http://127.0.0.1:{dead_port}")
    app = create_app(cfg, runtime=_StubRuntime(b"jpg"))
    with TestClient(app, headers={"Origin": "http://testserver"}) as client:
        assert client.post("/api/session", json={"token": "test-token"}).status_code == 200
        ov = client.get("/api/world-model")
        assert ov.status_code == 200
        body = ov.json()
        assert body["local"]["enabled"] is True
        assert body["worker"]["ready"] is False
        assert body["worker"]["error"] == "WORLD_MODEL_UNAVAILABLE"
        assert "unavailable" in body["worker"]["message"].lower()


def test_world_model_routes_stream_dedup_pause_and_align(tmp_path):
    server, state = _start_stub_worker()
    try:
        port = server.server_port
        runtime = _StubRuntime(cv2.imencode(".jpg", np.zeros((480, 640, 3), np.uint8))[1].tobytes())
        cfg = _make_settings(tmp_path, world_enabled=True, worker_url=f"http://127.0.0.1:{port}")
        app = create_app(cfg, runtime=runtime)
        with TestClient(app, headers={"Origin": "http://testserver"}) as client:
            assert client.post("/api/session", json={"token": "test-token"}).status_code == 200

            assert client.post("/api/world-model/maps/new", json={"map_id": "room1"}).status_code == 200
            assert client.post("/api/world-model/sessions/start", json={"agent_id": "puppypi_1", "mode": "origin"}).status_code == 200
            assert client.post("/api/world-model/stream/start", json={"agent_id": "puppypi_1"}).status_code == 200

            # Allow initial frame + duplicate skip check
            time.sleep(0.25)
            runtime.advance_frame()
            time.sleep(0.25)
            ov = client.get("/api/world-model").json()
            assert ov["local"]["submitted_frames"] >= 2
            assert ov["local"]["duplicate_skips"] >= 1

            # Pause, verify state, then verify stream/start auto-resumes PAUSED session
            assert client.post("/api/world-model/sessions/pause", json={"agent_id": "puppypi_1"}).status_code == 200
            assert client.get("/api/world-model").json()["local"]["stream_state"] == "paused"

            before_resume_sub = client.get("/api/world-model").json()["local"]["submitted_frames"]
            assert client.post("/api/world-model/stream/start", json={"agent_id": "puppypi_1"}).status_code == 200
            # Resume retains the cursor. A changed source, not a repeat of the
            # last pre-pause JPEG, must make it through to the worker.
            time.sleep(0.12)
            assert client.get("/api/world-model").json()["local"]["submitted_frames"] == before_resume_sub
            runtime._jpeg = cv2.imencode(".jpg", np.full((480, 640, 3), 180, np.uint8))[1].tobytes()
            runtime.advance_frame()
            time.sleep(0.2)
            assert state["paused"] is False
            after_resume_ov = client.get("/api/world-model").json()
            assert after_resume_ov["local"]["stream_state"] == "streaming"
            assert after_resume_ov["local"]["submitted_frames"] > before_resume_sub
            assert client.post("/api/world-model/sessions/pause", json={"agent_id": "puppypi_1"}).status_code == 200

            bad_align = client.post(
                "/api/world-model/sessions/align",
                json={"agent_id": "puppypi_1", "coarse_pose": {"x": 25.0, "y": 0.0, "z": 0.0, "yaw_deg": 0.0}},
            )
            assert bad_align.status_code == 200
            assert bad_align.json()["accepted"] is False

            good_align = client.post(
                "/api/world-model/sessions/align",
                json={"agent_id": "puppypi_1", "coarse_pose": {"x": 0.2, "y": 0.0, "z": 0.5, "yaw_deg": 10.0}},
            )
            assert good_align.status_code == 200
            assert good_align.json()["accepted"] is True
            assert good_align.json()["inlier_count"] == 320

            assert client.post("/api/world-model/maps/save", json={"name": "ckpt1"}).status_code == 200
            assert client.post("/api/world-model/maps/load", json={"name": "ckpt1"}).status_code == 200

            depth_resp = client.get("/api/world-model/sessions/puppypi_1/depth")
            assert depth_resp.status_code == 200
            assert depth_resp.headers["content-type"].startswith("image/jpeg")
            assert depth_resp.headers["x-depth-seq"] == "3"
            assert depth_resp.content == b"\xff\xd8\xff\xe0DEPTH\xff\xd9"

            missing_depth = client.get("/api/world-model/sessions/unknown_agent/depth")
            assert missing_depth.status_code == 409

            assert client.post("/api/world-model/stream/stop", json={}).status_code == 200
            assert state["calls"]
    finally:
        server.shutdown()
        server.server_close()


def test_isotropic_rectifier_and_quality_gating():
    rect = IsotropicRectifier(640, 480, [388.2946, 445.4236, 267.9645, 219.2269])
    assert rect.remapped is True
    fx, fy, cx, cy = rect.calibration_out
    assert abs(fx - fy) < 1e-6
    assert abs(cx - 320.0) < 1e-6 and abs(cy - 240.0) < 1e-6

    # Sharp checkerboard vs severe gait blur vs dark frame
    img = np.zeros((240, 320, 3), dtype=np.uint8)
    for r in range(0, 240, 16):
        for c in range(0, 320, 16):
            if ((r // 16) + (c // 16)) % 2 == 0:
                img[r : r + 16, c : c + 16] = 200
    warped = IsotropicRectifier(320, 240, [200.0, 240.0, 150.0, 120.0]).apply(img)
    assert warped.shape == (240, 320, 3)

    q_ok, gray = assess_frame_quality(img, min_sharpness=35.0)
    assert q_ok.accepted is True and q_ok.sharpness > 100.0

    q_static, _ = assess_frame_quality(img, prev_gray=gray, min_motion_delta=2.0)
    assert q_static.accepted is False and q_static.reason == "STATIC_FRAME"

    blurred = cv2.GaussianBlur(img, (31, 31), 9.0)
    q_blur, _ = assess_frame_quality(blurred, min_sharpness=35.0)
    assert q_blur.accepted is False and q_blur.reason == "MOTION_BLUR"

    dark = np.full((240, 320, 3), 5, dtype=np.uint8)
    q_dark, _ = assess_frame_quality(dark, min_luma=12.0)
    assert q_dark.accepted is False and q_dark.reason == "TOO_DARK"


def test_nav_grid_and_multi_agent_frontier_allocation():
    # Construct synthetic floor at y_down=+0.12 plus 2 obstacle blocks and 2 explored openings
    rng = np.random.default_rng(3)
    gx, gz = np.meshgrid(np.linspace(-1.0, 1.0, 41), np.linspace(0.2, 2.2, 41))
    floor_pts = np.stack([gx.ravel(), np.full(gx.size, 0.12), gz.ravel()], axis=1)
    # Obstacle block on center-left (z=1.5, x=-0.3)
    ox, oz = np.meshgrid(np.linspace(-0.45, -0.15, 10), np.linspace(1.35, 1.65, 10))
    obs_pts = np.stack([ox.ravel(), np.full(ox.size, -0.05), oz.ravel()], axis=1)
    # Add small jitter to floor points so > 20 points fall below camera
    floor_pts[:, 1] += rng.normal(0.0, 0.005, size=len(floor_pts))
    xyz = np.concatenate([floor_pts, obs_pts], axis=0).astype(np.float32)
    op = np.full(len(xyz), 0.9, dtype=np.float32)

    grid = build_occupancy_grid(
        xyz,
        op,
        camera_positions=np.array([[0.0, 0.0, 0.3], [0.0, 0.0, 0.8]], dtype=np.float32),
        resolution=0.05,
        known_cam_height_m=0.12,
    )
    assert abs(grid["y_floor"] - 0.12) < 0.02
    assert abs(grid["metric_scale_est"] - 1.0) < 0.2
    assert grid["obstacle_gaussians"] == len(obs_pts)
    assert len(grid["frontiers"]) >= 2

    assign = allocate_agent_frontiers(
        grid["frontiers"],
        {"puppypi_1": {"x": -0.2, "z": 0.4}, "puppypi_2": {"x": 0.3, "z": 0.4}},
        min_agent_separation_m=0.70,
    )
    g1, g2 = assign["puppypi_1"], assign["puppypi_2"]
    assert g1 is not None and g2 is not None
    assert math.hypot(g1["x"] - g2["x"], g1["z"] - g2["z"]) >= 0.70


def test_world_model_stream_skips_stationary_jpegs(tmp_path):
    server, state = _start_stub_worker()
    try:
        base_img = np.zeros((120, 160, 3), dtype=np.uint8)
        base_img[20:60, 40:80] = 220
        ok0, buf0 = cv2.imencode(".jpg", base_img)
        assert ok0
        moved_img = np.zeros((120, 160, 3), dtype=np.uint8)
        moved_img[20:60, 90:130] = 220
        ok1, buf1 = cv2.imencode(".jpg", moved_img)
        assert ok1

        runtime = _StubRuntime(buf0.tobytes())
        cfg = _make_settings(tmp_path, world_enabled=True, worker_url=f"http://127.0.0.1:{server.server_port}")
        app = create_app(cfg, runtime=runtime)
        with TestClient(app, headers={"Origin": "http://testserver"}) as client:
            assert client.post("/api/session", json={"token": "test-token"}).status_code == 200
            assert client.post("/api/world-model/maps/new", json={"map_id": "m"}).status_code == 200
            assert client.post("/api/world-model/stream/start", json={"agent_id": "puppypi_1"}).status_code == 200
            time.sleep(0.15)
            runtime.advance_frame()  # frame 1 (always admitted to warm 2 anchor frames)
            time.sleep(0.15)
            runtime.advance_frame()  # frame 2 (identical stationary pixel bytes -> skipped locally)
            time.sleep(0.15)
            runtime.advance_frame()  # frame 3 (still identical -> skipped locally)
            time.sleep(0.15)

            mid = client.get("/api/world-model").json()
            assert mid["local"]["submitted_frames"] == 2
            assert mid["local"]["static_skips"] >= 2
            assert mid["local"]["duplicate_skips"] >= 2

            # Now move camera pixels -> frame 4 is submitted immediately
            runtime._jpeg = buf1.tobytes()
            runtime.advance_frame()
            time.sleep(0.2)
            after = client.get("/api/world-model").json()
            assert after["local"]["submitted_frames"] == 3
            assert client.post("/api/world-model/stream/stop", json={}).status_code == 200
    finally:
        server.shutdown()
        server.server_close()


def test_world_model_new_map_uses_provenance_intrinsics_and_jpeg_dims(tmp_path):
    server, state = _start_stub_worker()
    try:
        img = np.zeros((480, 640, 3), dtype=np.uint8)
        ok, buf = cv2.imencode(".jpg", img)
        assert ok

        class _ProvRuntime(_StubRuntime):
            def status(self, *_args):
                raise AssertionError("Calibration must come from the exact camera sample")

            def frame(self, *args, **kwargs):
                sample, jpeg = super().frame(*args, **kwargs)
                sample.provenance = {"intrinsics": {
                    "width": 640, "height": 480,
                    "K": [506.45, 0.0, 285.80, 0.0, 507.49, 222.56, 0.0, 0.0, 1.0],
                    "D": [-0.4663, 0.1826, 0.0032, 0.0009, -0.001],
                }}
                return sample, jpeg

        cfg = _make_settings(tmp_path, world_enabled=True, worker_url=f"http://127.0.0.1:{server.server_port}")
        app = create_app(cfg, runtime=_ProvRuntime(buf.tobytes()))
        with TestClient(app, headers={"Origin": "http://testserver"}) as client:
            assert client.post("/api/session", json={"token": "test-token"}).status_code == 200
            assert client.post("/api/world-model/maps/new", json={"map_id": "prov_test"}).status_code == 200
            new_calls = [b for m, p, b in state["calls"] if m == "POST" and p == "/maps/new"]
            assert len(new_calls) == 1
            body = new_calls[0]
            assert body["width"] == 640
            assert body["height"] == 480
            assert len(body["calibration"]) == 9
            assert body["calibration"][:4] == pytest.approx([506.45, 507.49, 285.80, 222.56])
            assert body["calibration"][4:] == pytest.approx([-0.4663, 0.1826, 0.0032, 0.0009, -0.001])
    finally:
        server.shutdown()
        server.server_close()
