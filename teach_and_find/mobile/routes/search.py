"""Operator HTTP boundary for calibrated station search."""

from contextlib import contextmanager
import sqlite3
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException

from teach_and_find.errors import AssistantError
from teach_and_find.mobile.requests import SearchRequest
from teach_and_find.search.service import SearchService
from teach_and_find.storage import EvidenceStore


def search_router(cfg, robot, sessions, authorized, managed_search=None, *, prefix="/api"):
    routes = APIRouter(prefix=prefix)
    admission = Lock()

    @contextmanager
    def search_operation():
        if managed_search is None:
            yield
            return
        if not admission.acquire(blocking=False):
            raise AssistantError("SEARCH_WORKER_BUSY", "A Station Search operation is in progress.")
        try:
            yield
        finally:
            admission.release()

    def manage_search(action):
        with search_operation():
            if action == "start":
                managed_search.start()
                return
            receipt = None
            try:
                if managed_search.info()["pid"] is not None:
                    with EvidenceStore(cfg.assistant.data_dir) as store:
                        service = SearchService(store, cfg)
                        if service.active():
                            receipt = robot.stop("admin_search_worker_stop")
                            service.interrupt()
            except (OSError, sqlite3.Error):
                robot.stop("admin_search_store_unavailable")
                raise
            finally:
                managed_search.stop()
            if receipt is not None and not (
                receipt.completed.wait(cfg.mobile.control_challenge_s) and receipt.acknowledged_at
            ):
                raise AssistantError("SEARCH_STOP_UNACKNOWLEDGED", "The worker stopped, but zero motion was not acknowledged.")

    routes.manage_search = manage_search if managed_search is not None else None

    @routes.get("/search")
    def search_overview(session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            ownership = managed_search.info() if managed_search else None
            return SearchService(store, cfg).overview(ownership)

    @routes.post("/search", status_code=202)
    def search_start(body: SearchRequest, session=Depends(authorized)):
        from teach_and_find.sim.search_device import fixture_calibration

        if cfg.mobile.robot_mode != "search-sim":
            raise AssistantError(
                "SEARCH_CALIBRATION_UNSUPPORTED",
                "Launch the explicitly calibrated search-sim backend.",
            )
        with search_operation(), robot.lock:
            if not sessions.valid(session):
                raise HTTPException(401, "Pair this device with the operator host.")
            if robot.gate.owner is not None:
                raise AssistantError(
                    "CONTROL_BUSY",
                    "Disarm manual control before starting a station search.",
                )
            if robot.tracking_feed:
                from teach_and_find.tracking.service import ACTIVE

                with EvidenceStore(cfg.assistant.data_dir) as tracking_store:
                    if tracking_store.db.execute(
                        "SELECT 1 FROM tracking_sessions WHERE status IN (?,?,?,?,?)",
                        ACTIVE,
                    ).fetchone():
                        raise AssistantError(
                            "TRACKING_STATIONARY_ONLY",
                            "End stationary interactive tracking before search.",
                        )
            robot.frame(require_fresh=True)
            with EvidenceStore(cfg.assistant.data_dir) as store:
                return SearchService(store, cfg).create(
                    body.object_id,
                    session,
                    body.request_key,
                    fixture_calibration(),
                    robot.device.mode,
                    motion_generation=robot.motion_generation,
                    worker_ownership=managed_search.info() if managed_search else None,
                )

    @routes.get("/search/{identifier}")
    def search_detail(
        identifier: str, export: bool = False, session=Depends(authorized)
    ):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return SearchService(store, cfg).detail(identifier, export=export)

    @routes.post("/search/{identifier}/cancel")
    def search_cancel(identifier: str, session=Depends(authorized)):
        # Stop/wake control before any potentially blocking database operation.
        robot.stop("operator_cancelled_search")
        with EvidenceStore(cfg.assistant.data_dir) as store:
            service = SearchService(store, cfg)
            result = service.cancel_one(identifier)
        return {"id": identifier, "status": result["status"]}

    return routes
