"""Coordinate the local camera, ARTDECO worker and operator session lifecycle."""

from __future__ import annotations

import threading
from typing import Any, Optional
from urllib.parse import urlencode

from teach_and_find.errors import AssistantError
from teach_and_find.world_model.camera_input import Calibration, CameraInput
from teach_and_find.world_model.live_stream import LiveMapStream, camera_body
from teach_and_find.world_model.worker_client import WorldWorkerClient


class WorldModelService:
    """Coordinates live camera streaming, UI alignment, checkpoints, and multi-agent sessions."""

    def __init__(self, settings, robot, *, transport: Optional[WorldWorkerClient] = None, profiles=None):
        self.settings = settings
        self.profiles = profiles
        self.robot = robot
        self.client = transport or WorldWorkerClient(settings)
        # Serialize lifecycle operations only. Neither Drive nor status reads
        # acquire this lock, and the stream never holds it during ingestion.
        self.lifecycle = threading.RLock()
        self.stream = LiveMapStream(robot, self.client, settings.stream_hz)
        self._last_alignment = None
        self._closed = False

    @property
    def physical(self) -> bool:
        return getattr(getattr(self.robot, "device", None), "mode", None) == "physical"

    def close(self) -> None:
        with self.lifecycle:
            self._closed = True
            try:
                self.stream.stop()
            except AssistantError:
                # A cancelled in-flight HTTP request can finish on its original
                # session. Do not prevent independent robot shutdown.
                pass
            finally:
                if isinstance(self.client, WorldWorkerClient):
                    self.client.close()

    def _require_enabled(self) -> None:
        if self._closed or not self.settings.enabled:
            raise AssistantError("WORLD_MODEL_DISABLED", "3D World Model is disabled or closed.")

    def _local_status(self) -> dict[str, Any]:
        return {
            "enabled": bool(self.settings.enabled),
            "default_agent_id": self.settings.default_agent_id,
            "last_alignment": self._last_alignment,
            **self.stream.status(),
        }

    def overview(self) -> dict[str, Any]:
        local_status = self._local_status()
        if not self.settings.enabled:
            return {"local": local_status, "worker": {"ready": False, "reason": "WORLD_MODEL_DISABLED"}}

        try:
            worker_status = self.client.request_json("GET", "/health", timeout=5.0)
        except AssistantError as err:
            worker_status = {"ready": False, "error": err.code, "message": str(err)}
        return {"local": local_status, "worker": worker_status}

    def checkpoints(self) -> dict[str, Any]:
        self._require_enabled()
        return self.client.request_json("GET", "/maps/checkpoints", timeout=5.0)

    def _map_calibration(self, width, height, calibration) -> Calibration:
        manual = any(value is not None for value in (width, height, calibration))
        if self.physical and manual:
            raise AssistantError("WORLD_CAMERA_CALIBRATION", "Physical mapping requires live CameraInfo.")
        if manual:
            if width is None or height is None or calibration is None:
                raise AssistantError("WORLD_CAMERA_CALIBRATION", "Supply the complete calibration and dimensions.")
            return Calibration(width, height, tuple(calibration))
        if self.robot is not None:
            view = CameraInput.read(self.robot)
            if view.calibration:
                return view.calibration
            if view.rgb.shape[:2] != (self.settings.calib_height, self.settings.calib_width):
                raise AssistantError("WORLD_CAMERA_CALIBRATION", "Missing calibration for this image size.")
        return Calibration(
            self.settings.calib_width, self.settings.calib_height,
            (self.settings.calib_fx, self.settings.calib_fy, self.settings.calib_cx, self.settings.calib_cy),
        )

    def new_map(self, *, map_id=None, calibration=None, width=None, height=None) -> dict:
        with self.lifecycle:
            self._require_enabled()
            raw = self._map_calibration(width, height, calibration)
            self.stream.stop()
            result = self.client.request_json(
                "POST", "/maps/new", {**raw.payload(), "map_id": map_id}, timeout=15.0,
            )
            self.stream.reset()
            self._last_alignment = None
            if self.physical and not raw.matches(result.get("raw_intrinsics")):
                raise AssistantError("WORLD_CAMERA_CALIBRATION", "GPU did not confirm the raw camera calibration.")
            return result

    def save_map(self, *, name: Optional[str] = None) -> dict[str, Any]:
        self._require_enabled()
        return self.client.request_json("POST", "/maps/save", {"name": name}, timeout=60.0)

    def load_map(self, *, name: str) -> dict:
        with self.lifecycle:
            self._require_enabled()
            self.stream.stop()
            result = self.client.request_json("POST", "/maps/load", {"name": name}, timeout=60.0)
            self.stream.reset()
            self._last_alignment = None
            return result

    def scene_preview(self, *, max_points: int = 8000) -> dict[str, Any]:
        self._require_enabled()
        return self.client.request_json("GET", f"/maps/scene_preview?max_points={int(max_points)}", timeout=5.0)

    def nav_grid(self, *, resolution: float = 0.05, known_cam_height_m: Optional[float] = None) -> dict[str, Any]:
        self._require_enabled()
        q = f"/maps/nav_grid?resolution={float(resolution)}"
        if known_cam_height_m is not None:
            q += f"&known_cam_height_m={float(known_cam_height_m)}"
        return self.client.request_json("GET", q, timeout=5.0)

    def session_depth_jpeg(
        self, *, agent_id: Optional[str] = None, session_id: Optional[str] = None, after_seq: int = 0,
    ) -> tuple[bytes, dict[str, str]]:
        self._require_enabled()
        aid = agent_id or self.settings.default_agent_id
        query = {}
        if session_id:
            query["session_id"] = session_id
        if after_seq:
            query["after_seq"] = str(after_seq)
        suffix = "?" + urlencode(query) if query else ""
        return self.client.request_bytes("GET", f"/sessions/{aid}/depth.jpg{suffix}", timeout=2.5)

    def render_view(self, pose: dict[str, Any]) -> dict[str, Any]:
        self._require_enabled()
        return self.client.request_json("POST", "/maps/render_view", pose, timeout=10.0)

    def _session(self, aid: str) -> tuple[dict, dict]:
        health = self.client.request_json("GET", "/health", timeout=5.0)
        if not health.get("ready"):
            raise AssistantError("WORLD_MODEL_UNAVAILABLE", "The GPU worker is not ready.")
        session = (health.get("sessions") or {}).get(aid)
        if not session:
            raise AssistantError("WORLD_MODEL_REJECTED", "Start a mapping session first.")
        return health, session

    def start_session(self, *, agent_id=None, mode="auto") -> dict:
        with self.lifecycle:
            self._require_enabled()
            aid = agent_id or self.settings.default_agent_id
            if self.stream.agent == aid:
                self.stream.stop()
            result = self.client.request_json(
                "POST", "/sessions/start", {"agent_id": aid, "mode": mode}, timeout=10.0,
            )
            if self.stream.agent == aid:
                self.stream.reset()
            self._last_alignment = None
            return result

    def pause_session(self, *, agent_id=None) -> dict:
        with self.lifecycle:
            self._require_enabled()
            aid = agent_id or self.settings.default_agent_id
            if self.stream.agent == aid:
                self.stream.stop(paused=True)
            return self.client.request_json("POST", f"/sessions/{aid}/pause", {}, timeout=5.0)

    def resume_session(self, *, agent_id=None, start_local_stream=True) -> dict:
        with self.lifecycle:
            self._require_enabled()
            aid = agent_id or self.settings.default_agent_id
            if start_local_stream:
                result = self.start_local_stream(agent_id=aid)
                session = (result["worker"].get("sessions") or {}).get(aid)
                if not session:
                    raise AssistantError("WORLD_MODEL_UNAVAILABLE", "Cannot confirm the active session.")
                return session
            return self.client.request_json("POST", f"/sessions/{aid}/resume", {}, timeout=5.0)

    def align_session(
        self, *, agent_id=None, coarse_pose=None, auto_reloc=False, jpeg_b64=None, activate=True,
    ) -> dict:
        with self.lifecycle:
            self._require_enabled()
            aid = agent_id or self.settings.default_agent_id
            if jpeg_b64 is not None and self.physical:
                raise AssistantError("WORLD_CAMERA_CALIBRATION", "Use the live camera for physical alignment.")
            if self.stream.agent == aid:
                self.stream.stop()
            if jpeg_b64 is None:
                health, session = self._session(aid)
                view = CameraInput.read(self.robot)
                view.check_map(health)
                body = camera_body(view, session)
            else:
                body = {"jpeg_b64": jpeg_b64}
            result = self.client.request_json(
                "POST", f"/sessions/{aid}/align",
                {**body, "coarse_pose": coarse_pose, "auto_reloc": bool(auto_reloc), "activate": bool(activate)},
                timeout=25.0,
            )
            self._last_alignment = {
                k: v for k, v in result.items() if k not in {"rendered_preview_b64", "depth_preview_b64"}
            }
            if result.get("accepted") and self.stream.agent == aid:
                self.stream.reset()
            return result

    def ingest_external_frame(
        self,
        *,
        agent_id: str,
        jpeg_b64: str,
        timestamp: Optional[float] = None,
        is_test: bool = False,
    ) -> dict[str, Any]:
        self._require_enabled()
        if self.physical:
            raise AssistantError("WORLD_CAMERA_CALIBRATION", "Physical mapping only accepts the live camera.")
        return self.client.request_json(
            "POST",
            f"/sessions/{agent_id}/frame",
            {"jpeg_b64": jpeg_b64, "timestamp": timestamp, "is_test": bool(is_test)},
            timeout=20.0,
        )

    def start_local_stream(self, *, agent_id=None) -> dict:
        with self.lifecycle:
            self._require_enabled()
            aid = agent_id or self.settings.default_agent_id
            current = self.stream.status()
            if current["streaming_agent_id"] == aid and current["stream_state"] == "streaming":
                return self.overview()
            profile = self.profiles.read() if self.profiles else None
            self.stream.stop()
            health, session = self._session(aid)
            if session.get("state") == "UNALIGNED" and session.get("mode") != "auto_merge":
                raise AssistantError("SESSION_UNALIGNED", "Align this session or create an empty map first.")
            view = CameraInput.read(self.robot)
            view.check_map(health)
            if session.get("state") in {"PAUSED", "ALIGNED"}:
                resumed = self.client.request_json("POST", f"/sessions/{aid}/resume", {}, timeout=5.0)
                if session.get("session_id") and resumed.get("session_id") != session["session_id"]:
                    raise AssistantError("WORLD_MODEL_REJECTED", "Mapping session changed during resume.")
                session = {**session, **resumed}
                health["sessions"][aid] = session
            self.stream.start(aid, health, session, view, profile=profile)
            return {"worker": health, "local": self._local_status()}

    def stop_stream(self) -> None:
        with self.lifecycle:
            self.stream.stop()
