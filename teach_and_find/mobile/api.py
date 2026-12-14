"""Authenticated local HTTP/WebSocket adapter over shared operator services."""

from __future__ import annotations

from contextlib import asynccontextmanager, contextmanager, nullcontext
import logging
from pathlib import Path
import sqlite3
import time

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    HTTPException,
    Request,
)
from fastapi.responses import JSONResponse
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from teach_and_find.config import Settings
from teach_and_find.library import build_library
from teach_and_find.mobile.exploration_settings import ProfileStore
from teach_and_find.mobile.routes.control import control_router
from teach_and_find.mobile.routes.exploration import exploration_router
from teach_and_find.mobile.routes.inspection import inspection_router
from teach_and_find.mobile.routes.library import library_router
from teach_and_find.mobile.routes.room import room_router
from teach_and_find.mobile.routes.search import search_router
from teach_and_find.mobile.routes.tracking import tracking_router
from teach_and_find.mobile.routes.vision import vision_router
from teach_and_find.mobile.runtime import OperatorRuntime
from teach_and_find.mobile.sessions import Sessions, same_origin, session_router
from teach_and_find.storage import AssistantError, EvidenceStore
from teach_and_find.search.service import SearchService


def create_app(
    settings: Settings | None = None, *, runtime: OperatorRuntime | None = None,
    managed_enrollment=None, managed_tracking=None, managed_memory=None, managed_search=None,
    managed_vision=None, sessions: Sessions | None = None, control_scope=None, owns_enrollment=True,
) -> FastAPI:
    cfg = settings or Settings()
    robot = runtime or OperatorRuntime(cfg)
    if managed_tracking and robot.tracking_feed:
        robot.tracking_feed.worker_ownership = managed_tracking.info
    sessions = sessions or Sessions(cfg)
    prefix = "" if control_scope else "/api"
    routes = APIRouter(prefix=prefix)
    from teach_and_find.mobile.media.recordings import Recordings
    from teach_and_find.mobile.media.observer import PhoneObserver
    from teach_and_find.mobile.routes.evidence import console_router

    recordings = Recordings(cfg, robot)
    from teach_and_find.waypoints import WaypointProbes
    from teach_and_find.mobile.routes.waypoints import waypoint_router
    from teach_and_find.world_model.service import WorldModelService
    from teach_and_find.mobile.routes.world_model import world_model_router
    profiles = ProfileStore(cfg.assistant.data_dir, cfg.world_model.stream_hz)
    waypoint_probes = WaypointProbes(cfg.waypoints, robot, profiles=profiles)
    world_model = WorldModelService(cfg.world_model, robot, profiles=profiles)
    observer = PhoneObserver(cfg, sessions.valid)
    robot.audit_sink = recordings.offer
    from teach_and_find.telemetry.service import Telemetry
    from teach_and_find.mobile.routes.telemetry import telemetry_router
    telemetry_error = None
    try:
        telemetry = Telemetry(cfg, robot) if cfg.telemetry.enabled else None
    except (ImportError, OSError, sqlite3.Error, AssistantError) as error:
        telemetry, telemetry_error = None, f"Telemetry unavailable: {type(error).__name__}: {error}"

    @asynccontextmanager
    async def lifespan(app):
        evidence = EvidenceStore(cfg.assistant.data_dir) if cfg.assistant.evidence_wal else nullcontext()
        # An idle connection keeps SQLite from checkpointing on every last close.
        with evidence as store:
            if store is not None:
                store.enable_wal_for_local_store()
            robot.start()
            recordings.start_worker()
            if telemetry:
                telemetry.start()
                robot.telemetry_sink = telemetry.offer
            try:
                yield
            finally:
                try:
                    if managed_search:
                        await run_in_threadpool(app.state.manage_search, "stop")
                finally:
                    try:
                        waypoint_probes.close()
                        try:
                            await run_in_threadpool(robot.close)
                        finally:
                            await run_in_threadpool(world_model.close)
                        robot.telemetry_sink = None
                        if telemetry:
                            await run_in_threadpool(telemetry.close)
                        await run_in_threadpool(recordings.close)
                    finally:
                        if managed_enrollment and owns_enrollment:
                            await run_in_threadpool(managed_enrollment.stop)

    app = FastAPI(
        title="PuppyPi Operator",
        version="1.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
    )
    app.state.runtime = robot
    app.state.waypoints = waypoint_probes
    app.state.world_model = world_model
    app.state.sessions = sessions
    app.state.recordings = recordings
    app.state.observer = observer
    app.state.telemetry = telemetry

    def module_snapshot():
        from teach_and_find.mobile.admin.inventory import snapshot

        return snapshot(cfg, robot, recordings, observer, telemetry, telemetry_error, waypoint_probes,
                        managed_enrollment.info() if managed_enrollment else None,
                        managed_tracking.info() if managed_tracking else None,
                        managed_memory.info() if managed_memory else None,
                        managed_search.info() if managed_search else None,
                        managed_vision.info() if managed_vision else None)

    app.state.module_snapshot = module_snapshot

    @contextmanager
    def open_library():
        # Each request owns its connection in the thread where it is used.
        with EvidenceStore(cfg.assistant.data_dir) as store:
            yield build_library(store, cfg)

    authorized = sessions.authorized

    app.include_router(console_router(recordings, observer, authorized, prefix=prefix))
    app.include_router(exploration_router(profiles, authorized, cfg, prefix=prefix))
    app.include_router(inspection_router(robot, open_library, authorized, prefix=prefix))
    app.include_router(library_router(cfg, robot, open_library, authorized, prefix=prefix))
    app.include_router(room_router(robot, open_library, authorized, prefix=prefix))
    app.include_router(vision_router(cfg, robot, authorized, managed_vision, prefix=prefix))
    app.include_router(waypoint_router(waypoint_probes, authorized, prefix=prefix))
    app.include_router(world_model_router(world_model, authorized, prefix=prefix))
    app.include_router(telemetry_router(telemetry, authorized, telemetry_error, prefix=prefix))
    from teach_and_find.mobile.routes.memory import memory_router
    app.include_router(memory_router(cfg, robot, recordings, authorized, managed_memory, prefix=prefix))
    from teach_and_find.mobile.routes.registration import enrollment_router
    registration_router = enrollment_router(cfg, robot, recordings, authorized, managed_enrollment, prefix=prefix)
    app.include_router(registration_router)
    app.state.manage_enrollment = getattr(registration_router, "manage_enrollment", None)
    app.state.managed_tracking = managed_tracking
    app.state.managed_memory = managed_memory

    @app.middleware("http")
    async def boundary(request: Request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"} and not same_origin(
            request.headers
        ):
            return JSONResponse(
                {"detail": "Cross-origin requests are not allowed."}, status_code=403
            )
        try:
            length = int(request.headers.get("content-length", "0"))
        except ValueError:
            return JSONResponse({"detail": "Invalid content length."}, status_code=400)
        path = request.url.path.removeprefix(request.scope.get("root_path", ""))
        maximum = (cfg.telemetry.max_export_bytes if path == prefix + "/telemetry/import"
                   else cfg.mobile.max_request_bytes)
        if length > maximum:
            return JSONResponse({"detail": "Upload is too large."}, status_code=413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(AssistantError)
    async def assistant_error(request, error):
        status = (
            507
            if error.code == "RECORDING_FILESYSTEM_FULL"
            else 503
            if error.code in {
                "EXPLORATION_DEFAULTS",
                "EXPLORATION_STORAGE",
                "EXPLORATION_VERSION",
                "TRACKING_CAMERA_UNAVAILABLE",
                "TRACKING_WORKER_UNAVAILABLE",
                "ENROLLMENT_WORKER_UNAVAILABLE",
                "WAYPOINT_DISABLED",
                "WORLD_MODEL_DISABLED",
                "WORLD_MODEL_UNAVAILABLE",
                "CAMERA_UNAVAILABLE",
            }
            else 403
            if error.code in {"TRACKING_OWNERSHIP", "ENROLLMENT_OWNERSHIP"}
            else 409
            if error.code
            in {
                "CONTROL_BUSY",
                "EXPLORATION_CONFLICT",
                "TRACKING_CAPACITY",
                "TRACKING_REVISION_CONFLICT",
                "CAMERA_SESSION_CHANGED",
                "TRACKING_STATIONARY_ONLY",
                "WAYPOINT_BUSY",
                "WAYPOINT_REQUEST_CONFLICT",
                "WAYPOINT_DISARM_REQUIRED",
                "WAYPOINT_RESTART_REQUIRED",
                "WORLD_MODEL_REJECTED",
            }
            else 404
            if error.code.endswith("NOT_FOUND")
            else 409
            if error.code
            in {
                "FRAME_UNAVAILABLE",
                "STALE_FRAME",
                "CONFIRMATION_CONFLICT",
                "IDEMPOTENCY_CONFLICT",
                "CAPTURE_CONFLICT",
            }
            else 422
        )
        return JSONResponse(
            {"error": {"code": error.code, "message": str(error)}}, status_code=status
        )

    @app.exception_handler(sqlite3.Error)
    async def database_error(request, error):
        logging.getLogger(__name__).warning(
            "Evidence storage %s on %s %s: %s",
            getattr(error, "sqlite_errorname", type(error).__name__),
            request.method,
            getattr(request.scope.get("route"), "path", request.url.path),
            error,
        )
        return JSONResponse(
            {
                "error": {
                    "code": "DATABASE_ERROR",
                    "message": "Unable to access evidence storage.",
                }
            },
            status_code=503,
        )

    def cancel_search(reason, *, owner=None):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            SearchService(store, cfg).cancel_all(reason, owner=owner)

    app.include_router(control_router(cfg, robot, sessions, authorized, cancel_search, telemetry,
                                      prefix=prefix, scope=control_scope))

    station_router = search_router(cfg, robot, sessions, authorized, managed_search, prefix=prefix)
    app.include_router(station_router)
    app.state.manage_search = station_router.manage_search
    app.include_router(tracking_router(cfg, robot, authorized, managed_tracking, prefix=prefix))

    @routes.get("/health")
    def health():
        return {"status": "ok"}

    @routes.get("/timing")
    def timing(session=Depends(authorized)):
        return {
            "host_unix_ms": time.time() * 1000,
            "host_monotonic_ns": time.monotonic_ns(),
        }

    if not control_scope:
        def sign_out(session: str):
            robot.stop_session(session)
            cancel_search("operator_signed_out", owner=session)

        app.include_router(session_router(sessions, sign_out))

    @routes.get("/implementation")
    def implementation(session=Depends(authorized)):
        from teach_and_find.implementation import implementation_summary

        return implementation_summary(cfg, robot.device.mode)

    @routes.post("/demo")
    def demo(session=Depends(authorized)):
        if robot.device.mode != "synthetic":
            raise HTTPException(409, "Demo data is only available in synthetic mode.")
        with open_library() as library:
            if library.list(include_archived=True):
                raise HTTPException(409, "Demo data requires an empty library.")
            from teach_and_find.sim.demo_evidence import seed_demo_evidence

            result = seed_demo_evidence(library, cfg.camera)
        robot.event("demo_loaded", "Synthetic library and inspection evidence created.")
        return result

    app.include_router(routes)
    if control_scope:
        return app

    static = Path(cfg.mobile.static_dir).resolve() if cfg.mobile.static_dir else Path(__file__).parent / "static"
    if static.is_dir():
        # Compress the cold-start JS and CSS only on the static mount. Live
        # camera responses, streams and control receipts never go through it.
        assets = StaticFiles(directory=static, html=True)
        app.mount("/", GZipMiddleware(assets, minimum_size=1024, compresslevel=3), name="mobile")
    else:

        @app.get("/")
        def missing_frontend():
            return JSONResponse(
                {"message": "Build the mobile client with make app-build."},
                status_code=503,
            )

    return app
