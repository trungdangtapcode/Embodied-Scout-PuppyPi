"""Authenticated routes for ARTDECO Unified World 3DGS mapping."""

from __future__ import annotations

from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field


class NewMapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    map_id: Optional[str] = Field(default=None, max_length=80)
    width: Optional[int] = Field(default=None, ge=64, le=4096)
    height: Optional[int] = Field(default=None, ge=64, le=4096)
    calibration: Optional[List[float]] = Field(default=None, min_length=4, max_length=12)


class SaveMapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)


class LoadMapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)


class RenderViewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: float
    y: float
    z: float
    yaw_deg: float = 0.0
    pitch_deg: float = 0.0
    width: Optional[int] = Field(default=None, ge=64, le=2048)
    height: Optional[int] = Field(default=None, ge=64, le=2048)


class StartSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    agent_id: Optional[str] = Field(default=None, min_length=1, max_length=64)
    mode: Literal["auto", "origin", "manual_align", "auto_reloc", "auto_merge"] = "auto"


class SessionActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    agent_id: Optional[str] = Field(default=None, min_length=1, max_length=64)
    start_stream: bool = True


class AlignSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    agent_id: Optional[str] = Field(default=None, min_length=1, max_length=64)
    coarse_pose: Optional[RenderViewRequest] = None
    auto_reloc: bool = False
    jpeg_b64: Optional[str] = None
    activate: bool = True


class ExternalFrameRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    jpeg_b64: str
    timestamp: Optional[float] = None
    is_test: bool = False


def world_model_router(world_model, authorized, *, prefix="/api"):
    router = APIRouter(prefix=prefix + "/world-model")

    @router.get("")
    def overview(_owner=Depends(authorized)):
        return world_model.overview()

    @router.get("/checkpoints")
    def checkpoints(_owner=Depends(authorized)):
        return world_model.checkpoints()

    @router.post("/maps/new")
    def new_map(body: NewMapRequest, _owner=Depends(authorized)):
        return world_model.new_map(
            map_id=body.map_id,
            width=body.width,
            height=body.height,
            calibration=body.calibration,
        )

    @router.post("/maps/save")
    def save_map(body: SaveMapRequest, _owner=Depends(authorized)):
        return world_model.save_map(name=body.name)

    @router.post("/maps/load")
    def load_map(body: LoadMapRequest, _owner=Depends(authorized)):
        return world_model.load_map(name=body.name)

    @router.get("/scene")
    def scene_preview(max_points: int = Query(default=8000, ge=500, le=20000), _owner=Depends(authorized)):
        return world_model.scene_preview(max_points=max_points)

    @router.get("/nav-grid")
    def nav_grid(
        resolution: float = Query(default=0.05, ge=0.02, le=0.5),
        known_cam_height_m: Optional[float] = Query(default=None, ge=0.03, le=2.0),
        _owner=Depends(authorized),
    ):
        return world_model.nav_grid(resolution=resolution, known_cam_height_m=known_cam_height_m)

    @router.post("/render")
    def render_view(body: RenderViewRequest, _owner=Depends(authorized)):
        return world_model.render_view(body.model_dump())

    @router.post("/sessions/start")
    def start_session(body: StartSessionRequest, _owner=Depends(authorized)):
        return world_model.start_session(agent_id=body.agent_id, mode=body.mode)

    @router.post("/sessions/pause")
    def pause_session(body: SessionActionRequest, _owner=Depends(authorized)):
        return world_model.pause_session(agent_id=body.agent_id)

    @router.post("/sessions/resume")
    def resume_session(body: SessionActionRequest, _owner=Depends(authorized)):
        return world_model.resume_session(agent_id=body.agent_id, start_local_stream=body.start_stream)

    @router.post("/sessions/align")
    def align_session(body: AlignSessionRequest, _owner=Depends(authorized)):
        coarse = body.coarse_pose.model_dump() if body.coarse_pose is not None else None
        return world_model.align_session(
            agent_id=body.agent_id,
            coarse_pose=coarse,
            auto_reloc=body.auto_reloc,
            jpeg_b64=body.jpeg_b64,
            activate=body.activate,
        )

    @router.post("/stream/start")
    def start_stream(body: SessionActionRequest, _owner=Depends(authorized)):
        return world_model.start_local_stream(agent_id=body.agent_id)

    @router.post("/stream/stop")
    def stop_stream(_owner=Depends(authorized)):
        world_model.stop_stream()
        return world_model.overview()

    @router.get("/stream/receipts")
    def stream_receipts(_owner=Depends(authorized)):
        return {"receipts": world_model.stream.receipts()}

    @router.get("/sessions/{agent_id}/depth")
    def session_depth(
        agent_id: str,
        session_id: Optional[str] = Query(None, min_length=1, max_length=64),
        after_seq: int = Query(0, ge=0),
        _owner=Depends(authorized),
    ):
        raw, hdrs = world_model.session_depth_jpeg(
            agent_id=agent_id, session_id=session_id, after_seq=after_seq,
        )
        if not raw:
            return Response(status_code=204, headers={"Cache-Control": "no-store"})
        out_headers = {"Cache-Control": "no-store"}
        for name in ("Session", "Seq", "Frame-Id", "Range"):
            header = f"X-Depth-{name}"
            if header.lower() in hdrs:
                out_headers[header] = hdrs[header.lower()]
        return Response(content=raw, media_type="image/jpeg", headers=out_headers)

    @router.post("/sessions/{agent_id}/frame")
    def ingest_frame(agent_id: str, body: ExternalFrameRequest, _owner=Depends(authorized)):
        return world_model.ingest_external_frame(
            agent_id=agent_id,
            jpeg_b64=body.jpeg_b64,
            timestamp=body.timestamp,
            is_test=body.is_test,
        )

    return router
