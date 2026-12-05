"""Session-owned manual-query snapshots; no inferred motor command execution."""

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field


class ProbeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    frame_id: str = Field(min_length=1, max_length=150)
    instruction: str = Field(min_length=1, max_length=2000)
    request_key: str = Field(min_length=1, max_length=100)


def waypoint_router(probes, authorized, *, prefix="/api"):
    router = APIRouter(prefix=prefix + "/waypoints")

    @router.get("")
    def overview(owner=Depends(authorized)):
        return probes.overview(owner)

    @router.get("/backend")
    def backend(owner=Depends(authorized)):
        return probes.backend()

    @router.post("", status_code=202)
    def submit(body: ProbeRequest, owner=Depends(authorized)):
        return probes.submit(owner, body.frame_id, body.instruction, body.request_key)

    @router.post("/{job_id}/cancel")
    def cancel(job_id: str, owner=Depends(authorized)):
        return probes.cancel(owner, job_id)

    @router.get("/{job_id}/image")
    def image(job_id: str, owner=Depends(authorized)):
        return Response(probes.image(owner, job_id), media_type="image/jpeg")

    return router
