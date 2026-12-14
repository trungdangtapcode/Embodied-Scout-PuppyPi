"""Session-owned manual-query snapshots; no inferred motor command execution."""

from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field


class ProbeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    frame_id: str = Field(min_length=1, max_length=150)
    instruction: str = Field(min_length=1, max_length=2000)
    request_key: str = Field(min_length=1, max_length=100)
    task: Literal["vlnce", "tracking"] = "vlnce"


class FollowRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    instruction: str = Field(min_length=1, max_length=2000)
    task: Literal["vlnce", "tracking"] = "vlnce"


class VendorFollowRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: Literal["red", "green", "blue", "apriltag"]


def waypoint_router(probes, authorized, *, prefix="/api"):
    router = APIRouter(prefix=prefix + "/waypoints")

    @router.get("")
    def overview(owner=Depends(authorized)):
        return probes.overview(owner)

    @router.get("/backend")
    def backend(task: Literal["vlnce", "tracking"] = "vlnce", owner=Depends(authorized)):
        return probes.backend(task)

    @router.post("", status_code=202)
    def submit(body: ProbeRequest, owner=Depends(authorized)):
        return probes.submit(owner, body.frame_id, body.instruction, body.request_key, task=body.task)

    @router.post("/follow")
    def follow_start(body: FollowRequest, owner=Depends(authorized)):
        return probes.start_follow(owner, body.instruction, task=body.task)

    @router.post("/follow/stop")
    def follow_stop(owner=Depends(authorized)):
        return probes.stop_follow(owner, reason="operator_stop")

    @router.post("/vendor-follow")
    def vendor_follow_start(body: VendorFollowRequest, owner=Depends(authorized)):
        return probes.start_vendor_follow(owner, body.target)

    @router.post("/vendor-follow/stop")
    def vendor_follow_stop(owner=Depends(authorized)):
        return probes.stop_vendor_follow()

    @router.post("/{job_id}/cancel")
    def cancel(job_id: str, owner=Depends(authorized)):
        return probes.cancel(owner, job_id)

    @router.get("/{job_id}/image")
    def image(job_id: str, owner=Depends(authorized)):
        return Response(probes.image(owner, job_id), media_type="image/jpeg")

    return router
