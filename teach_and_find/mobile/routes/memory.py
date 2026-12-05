"""Recorded-memory operator routes and durable job dispatch."""

import sqlite3
import time

import cv2
import numpy as np
from fastapi import APIRouter, Depends

from teach_and_find.inference.lifetime import owned_heartbeat
from teach_and_find.inference.recorded_memory.service import MemoryService
from teach_and_find.mobile.requests import (
    MemoryCaptureRequest,
    MemoryEpisodeRequest,
    MemoryQuestionRequest,
    MemoryViewRequest,
)
from teach_and_find.storage import AssistantError, EvidenceStore


def memory_router(cfg, robot, recordings, authorized, managed_memory, *, prefix):
    routes = APIRouter(prefix=prefix)

    def memory_dispatch(job):
        from teach_and_find.inference.queue import dispatch

        # The durable row is an outbox. If dispatch fails the worker heartbeat
        # will republish it; do not replace it with a synchronous/fake result.
        try:
            dispatch(cfg, job["id"])
        except (ImportError, OSError, sqlite3.Error):
            pass
        return job

    @routes.get("/memory")
    def memory_overview(session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            overview = MemoryService(store, cfg).overview(robot.device.mode)
        if managed_memory:
            overview["worker"] = owned_heartbeat(overview["worker"], managed_memory.info()) or None
        return overview

    @routes.post("/memory/views")
    def memory_view(body: MemoryViewRequest, session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return MemoryService(store, cfg).register_view(**body.model_dump())

    @routes.post("/memory/episodes")
    def memory_episode(body: MemoryEpisodeRequest, session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return MemoryService(store, cfg).episode(body.name, robot.device.mode)

    @routes.post("/memory/captures", status_code=202)
    def memory_capture(body: MemoryCaptureRequest, session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            service = MemoryService(store, cfg)
            service.require_enabled()
            request = {
                "frame_id": body.frame_id,
                "episode_id": body.episode_id,
                "view_id": body.view_id,
            }
            job = service.existing(
                robot.device.mode, body.request_key, "capture", request
            )
            if job is None:
                if body.snapshot_id:
                    from teach_and_find.camera import CameraFrame
                    saved = recordings.detail(body.snapshot_id)
                    if saved["kind"] != "capture" or not saved["samples"]:
                        raise AssistantError("CAPTURE_SOURCE", "Choose an immutable operator capture.")
                    source = saved["samples"][0]
                    if source["frame_id"] != body.frame_id or source["mode"] != robot.device.mode:
                        raise AssistantError("CAPTURE_SOURCE", "Capture frame and evidence mode must match.")
                    pixels = cv2.imdecode(np.frombuffer(recordings.image(body.snapshot_id, 0), dtype=np.uint8), cv2.IMREAD_COLOR)
                    if pixels is None:
                        raise AssistantError("CAPTURE_SOURCE", "Saved capture cannot be decoded.")
                    sample = CameraFrame(pixels, source["frame_id"], source["captured_at"],
                                         time.monotonic(), source["source_age_at_sample_s"],
                                         source["freshness_verified"],
                                         {**source["provenance"], "snapshot_id": body.snapshot_id,
                                          "input_codec": "displayed_jpeg", "memory_source": "recorded_operator_capture"})
                else:
                    sample, _ = robot.frame(body.frame_id, require_fresh=True)
                job = service.capture(
                    sample,
                    body.episode_id,
                    body.view_id,
                    body.request_key,
                    robot.device.mode,
                )
        return memory_dispatch(job)

    @routes.post("/memory/questions", status_code=202)
    def memory_question(body: MemoryQuestionRequest, session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            job = MemoryService(store, cfg).question(
                body.question, body.episode_ids, body.request_key, robot.device.mode
            )
        return memory_dispatch(job)

    @routes.get("/memory/jobs/{job_id}")
    def memory_job(job_id: str, session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return MemoryService(store, cfg).job(job_id, robot.device.mode)

    @routes.post("/memory/jobs/{job_id}/cancel")
    def memory_cancel(job_id: str, session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return MemoryService(store, cfg).cancel(job_id, robot.device.mode)

    return routes
