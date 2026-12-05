"""Camera window analysis routes and managed worker admission."""

from contextlib import nullcontext
import sqlite3

from fastapi import APIRouter, Depends

from teach_and_find.inference.queue import dispatch
from teach_and_find.inference.vision.service import VisionService
from teach_and_find.mobile.requests import VisionRequest
from teach_and_find.storage import EvidenceStore


def vision_router(cfg, robot, authorized, managed_vision=None, *, prefix="/api"):
    routes = APIRouter(prefix=f"{prefix}/vision")

    def ownership():
        return managed_vision.info() if managed_vision is not None else None

    @routes.get("")
    def vision_overview(session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return VisionService(store, cfg).overview(robot.device.mode, worker_ownership=ownership())

    @routes.post("/jobs", status_code=202)
    def vision_create(body: VisionRequest, session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            service = VisionService(store, cfg)
            request = {"frame_id": body.frame_id, "object_ids": body.object_ids}
            job = service.jobs.existing(
                robot.device.mode, body.request_key, "vision", request
            )
            if job is None:
                admission = managed_vision.admit(service) if managed_vision else nullcontext()
                with admission:
                    frames = robot.frame_window(body.frame_id)
                    job = service.enqueue(
                        frames, body.object_ids, body.request_key, robot.device.mode
                    )
        try:
            dispatch(cfg, job["id"], "vision")
        except (ImportError, OSError, sqlite3.Error):
            # Durable outbox remains queued; the vision heartbeat retries delivery.
            pass
        return job

    @routes.get("/jobs/{job_id}")
    def vision_job(job_id: str, session=Depends(authorized)):
        ownership()  # Reconcile an abandoned job even when this is the only endpoint polled.
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return VisionService(store, cfg).job(job_id, robot.device.mode)

    @routes.post("/jobs/{job_id}/cancel")
    def vision_cancel(job_id: str, session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return VisionService(store, cfg).cancel(job_id, robot.device.mode)

    return routes
