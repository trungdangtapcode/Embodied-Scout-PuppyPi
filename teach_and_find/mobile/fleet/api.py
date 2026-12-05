"""One origin, one pairing session and separate API/store boundaries per robot."""

from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
import logging
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from teach_and_find.config import Settings
from teach_and_find.mobile.api import create_app
from teach_and_find.mobile.fleet.control import FleetControl, RobotScope
from teach_and_find.mobile.fleet.workers import FleetRegistration, FleetWorker
from teach_and_find.mobile.runtime import OperatorRuntime
from teach_and_find.mobile.sessions import Sessions, same_origin, session_router
from teach_and_find.storage import AssistantError


@dataclass(frozen=True)
class FleetRobot:
    id: str
    name: str
    runtime: OperatorRuntime


class SelectRobot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    robot_id: str = Field(min_length=1, max_length=63)
    generation: int = Field(ge=0, strict=True)


def create_fleet_app(settings: Settings, robots: list[FleetRobot], *, stop_deadline_s: float,
                     management_dir: Path | None = None) -> FastAPI:
    registry = {robot.id: robot for robot in robots}
    if not registry or len(registry) != len(robots):
        raise ValueError("Fleet requires distinct robot identities.")
    sessions = Sessions(settings)
    control = FleetControl(sessions, {robot.id: robot.runtime for robot in robots}, stop_deadline_s)
    children = {
        robot.id: create_app(
            robot.runtime.settings, runtime=robot.runtime, sessions=sessions,
            control_scope=RobotScope(control, robot.id),
            managed_enrollment=FleetRegistration(robot.runtime.settings, management_dir, robot.id)
            if management_dir and robot.runtime.device.mode == "simulation" else None,
            managed_tracking=FleetWorker(management_dir, f"/robots/{robot.id}/tracking", "tracking", "TRACKING")
            if management_dir and robot.runtime.settings.tracking.enabled else None,
            managed_memory=FleetWorker(management_dir, f"/robots/{robot.id}/memory", "Mind Palace", "MEMORY")
            if management_dir and robot.runtime.settings.memory.enabled
            and robot.runtime.settings.gazebo.observation_experiments else None,
            owns_enrollment=False,
        )
        for robot in robots
    }

    @asynccontextmanager
    async def lifespan(app):
        async with AsyncExitStack() as stack:
            for child in children.values():
                await stack.enter_async_context(child.router.lifespan_context(child))
            yield

    app = FastAPI(title="Scout Fleet", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.sessions = sessions
    app.state.robot_apps = children

    def prune_expired_selections():
        removed = control.prune_inactive_selections()
        if removed:
            logging.getLogger("uvicorn.error").info("Fleet selection expiry removed %d inactive records", removed)

    app.include_router(session_router(sessions, control.sign_out, after_pair=prune_expired_selections))

    @app.middleware("http")
    async def boundary(request: Request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"} and not same_origin(request.headers):
            return JSONResponse({"detail": "Cross-origin requests are not allowed."}, status_code=403)
        result = await call_next(request)
        if request.url.path.startswith("/api/"):
            result.headers["Cache-Control"] = "no-store"
        return result

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/robots")
    def inventory(session=Depends(sessions.authorized)):
        entries = []
        for robot in robots:
            status = robot.runtime.status(issue_challenge=False)
            entries.append({"id": robot.id, "name": robot.name, "mode": status["mode"],
                            "connected": status["connected"], "fresh": status["camera"]["fresh"]})
        try:
            selection = control.view(session)
        except AssistantError as error:
            raise HTTPException(401, str(error)) from error
        return {"robots": entries, **selection}

    @app.post("/api/selection")
    def select(body: SelectRobot, session=Depends(sessions.authorized)):
        if body.robot_id not in registry:
            raise HTTPException(404, "Unknown robot.")
        try:
            return control.select(session, body.robot_id, body.generation)
        except AssistantError as error:
            return JSONResponse({"error": {"code": error.code, "message": str(error)}}, status_code=409)

    for robot_id, child in children.items():
        app.mount(f"/api/robots/{robot_id}", child)

    static = Path(settings.mobile.static_dir)
    index = static / "index.html"
    if not index.is_file():
        raise ValueError("The Scout operator build is required for fleet mode.")

    @app.get("/")
    def landing():
        return RedirectResponse("/robots")

    @app.get("/robots")
    @app.get("/robots/{robot_id}")
    def console(robot_id: str | None = None):
        if robot_id is not None and robot_id not in registry:
            raise HTTPException(404, "Unknown robot.")
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    app.mount("/", StaticFiles(directory=static), name="fleet-ui")
    return app
