"""Recording and external-camera transport, independent of model and motion APIs."""

import json
import asyncio
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field


class CaptureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    frame_id: str = Field(min_length=1, max_length=150)


def console_router(recordings, observer, authorized, *, prefix="/api"):
    router = APIRouter(prefix=prefix)
    upload_admission = asyncio.Lock()

    @router.get("/recordings")
    def overview(session=Depends(authorized)):
        return recordings.overview(session)

    @router.post("/recordings", status_code=201)
    def start(session=Depends(authorized)):
        return recordings.start(session)

    @router.post("/captures", status_code=201)
    def capture(body: CaptureRequest, session=Depends(authorized)):
        return recordings.capture(body.frame_id, session)

    @router.get("/recordings/{ident}")
    def detail(ident: str, session=Depends(authorized)):
        return recordings.detail(ident)

    @router.post("/recordings/{ident}/stop")
    def stop(ident: str, session=Depends(authorized)):
        return recordings.stop(ident, session)

    @router.delete("/recordings/{ident}")
    def delete(ident: str, session=Depends(authorized)):
        recordings.delete(ident)
        return {"deleted": True}

    @router.get("/recordings/{ident}/frames/{ordinal}")
    def frame(ident: str, ordinal: int, session=Depends(authorized)):
        return Response(recordings.image(ident, ordinal), media_type="image/jpeg")

    @router.get("/recordings/{ident}/export")
    def export(ident: str, session=Depends(authorized)):
        return Response(
            json.dumps(recordings.detail(ident), indent=2),
            media_type="application/json",
            headers={
                "Content-Disposition": 'attachment; filename="session-evidence.json"'
            },
        )

    @router.get("/observer")
    def observer_status(session=Depends(authorized)):
        with observer.lock:
            return observer.status()

    @router.post("/observer", status_code=201)
    def observer_start(session=Depends(authorized)):
        return observer.start(session)

    @router.delete("/observer/{ident}")
    def observer_stop(ident: str, session=Depends(authorized)):
        observer.stop(ident, session)
        return {"stopped": True}

    @router.put("/observer/{ident}/frames/{sequence}")
    async def observer_upload(
        ident: str,
        sequence: int,
        request: Request,
        captured_ms: float,
        session=Depends(authorized),
    ):
        import math
        from starlette.concurrency import run_in_threadpool

        if sequence < 0 or not math.isfinite(captured_ms) or captured_ms <= 0:
            raise HTTPException(422, "Invalid phone sequence or clock.")
        # Bound streaming bodies too; Content-Length alone is not admission control.
        if upload_admission.locked():
            raise HTTPException(409, "Another phone image upload is in progress.")
        async with upload_admission:
            try:
                async with asyncio.timeout(3.0):
                    body = bytearray()
                    async for chunk in request.stream():
                        if len(body) + len(chunk) > observer.cfg.observer_max_bytes:
                            raise HTTPException(413, "Phone image exceeds byte limit.")
                        body.extend(chunk)
            except TimeoutError:
                raise HTTPException(
                    408, "Phone image upload deadline exceeded."
                ) from None
            return await run_in_threadpool(
                observer.receive, ident, session, sequence, captured_ms, bytes(body)
            )

    @router.get("/observer/{ident}/frames/{sequence}")
    def observer_frame(ident: str, sequence: int, session=Depends(authorized)):
        jpeg, receipt_age_ms = observer.image(ident, sequence)
        return Response(
            jpeg,
            media_type="image/jpeg",
            headers={"X-Host-Receipt-Age-Ms": str(receipt_age_ms)},
        )

    return router
