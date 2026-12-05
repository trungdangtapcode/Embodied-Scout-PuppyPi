"""Authenticated read-only diagnostics and bounded interchange; no motion routes."""

import asyncio
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from starlette.concurrency import run_in_threadpool

from teach_and_find.telemetry.mcap import export_mcap, import_mcap


def telemetry_router(telemetry, authorized, failure=None, *, prefix="/api"):
    admission = asyncio.Semaphore(4)
    live_admission = asyncio.Semaphore(2)

    async def bounded_readers(request: Request):
        gate = live_admission if request.url.path.endswith("/telemetry/live") else admission
        if gate.locked():
            raise HTTPException(429, "Telemetry reader capacity reached; retry later.")
        async with gate:
            yield

    router = APIRouter(prefix=prefix + "/telemetry", dependencies=[Depends(bounded_readers)])
    interchange = asyncio.Semaphore(1)

    def require():
        if telemetry is None:
            raise HTTPException(503, failure or "Telemetry disabled by configuration.")
        return telemetry

    @router.get("")
    def overview(session=Depends(authorized)):
        return require().overview()

    @router.get("/live")
    def live(after: int = Query(-1, ge=-1), limit: int = Query(500, ge=1, le=1000),
             stream: str | None = Query(None, max_length=100),
             session=Depends(authorized)):
        return require().live_page(after, limit, stream)

    @router.get("/sessions/{ident}/records")
    def records(ident: str, after: int = Query(-1, ge=-1), limit: int = Query(500, ge=1, le=1000),
                start_ns: int = Query(0, ge=0), end_ns: int = Query(0, ge=0),
                kind: str | None = Query(None, max_length=30), tail: bool = False, session=Depends(authorized)):
        if tail:
            return require().store.tail(ident, after, limit)
        return require().store.page(ident, after, limit, start_ns, end_ns, kind)

    @router.get("/sessions/{ident}")
    def detail(ident: str, session=Depends(authorized)):
        return require().store.detail(ident)

    @router.get("/sessions/{ident}/image")
    def image(ident: str, frame_id: str = Query(max_length=150), session=Depends(authorized)):
        return Response(require().store.image(ident, frame_id), media_type="image/jpeg")

    @router.get("/sessions/{ident}/export")
    async def export(ident: str, after: int = Query(-1, ge=-1), limit: int = Query(1000, ge=1, le=10000),
                     session=Depends(authorized)):
        if interchange.locked():
            raise HTTPException(409, "Another telemetry interchange is active.")
        async with interchange:
            data = await run_in_threadpool(export_mcap, require().store, ident, after, limit)
            return Response(data, media_type="application/octet-stream", headers={
                "Content-Disposition": 'attachment; filename="scout-telemetry.mcap"'})

    @router.post("/import", status_code=201)
    async def import_file(request: Request, session=Depends(authorized)):
        if interchange.locked():
            raise HTTPException(409, "Another telemetry interchange is active.")
        async with interchange:
            service = require()
            body = bytearray()
            try:
                async with asyncio.timeout(5):
                    async for chunk in request.stream():
                        if len(body) + len(chunk) > service.cfg.max_export_bytes:
                            raise HTTPException(413, "Telemetry import exceeds 16 MiB.")
                        body.extend(chunk)
            except TimeoutError:
                raise HTTPException(408, "Telemetry upload deadline exceeded.") from None
            return await run_in_threadpool(import_mcap, service.store, bytes(body))

    @router.delete("/sessions/{ident}")
    def delete(ident: str, session=Depends(authorized)):
        require().store.delete(ident)
        return {"deleted": True}

    return router
