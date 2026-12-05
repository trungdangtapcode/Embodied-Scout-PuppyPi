"""Private actions on the running Scout operators before and after deployment changes."""

from pathlib import Path
import time
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from teach_and_find.errors import AssistantError
from teach_and_find.library import utc_now


def maintenance_app(robots, children, directory: Path, stop_deadline_s: float):
    registry = {robot.id: robot for robot in robots}
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/robots")
    def inventory():
        entries = []
        for robot in robots:
            status = robot.runtime.status(issue_challenge=False)
            simulation = status.get("simulation") or {}
            bridge_fault = simulation.get("fault")
            entries.append({
                "id": robot.id, "name": robot.name, "connected": status["connected"],
                "mode": status["mode"], "drive_enabled": status["control"]["enabled"],
                "drive_ready": status["control"]["ready"],
                "frame_id": status["camera"]["frame_id"], "fresh": status["camera"]["fresh"],
                "bridge_ready": simulation.get("ready", False),
                "bridge_fault": bridge_fault,
                "bridge_disarmed": "authority_epoch" in simulation and simulation["authority_epoch"] is None,
                "fault": bridge_fault or (status["control"]["fault"] or {}).get("message"),
                "maintenance": status["control"]["maintenance"],
                "armed": status["control"]["armed"],
            })
        return entries

    def target(robot_id):
        robot = registry.get(robot_id)
        if robot is None:
            raise HTTPException(404, "Unknown robot.")
        return robot

    @app.post("/robots/{robot_id}/quiesce")
    def quiesce(robot_id: str):
        runtime = target(robot_id).runtime
        if runtime.device.mode != "simulation":
            raise HTTPException(404, "The simulator lifecycle does not own this target.")
        if not (directory / f"{robot_id}.hold").is_file():
            raise HTTPException(409, "Maintenance hold must be acquired before requesting zero.")
        receipt = runtime.stop("fleet_admin_quiesce")
        deadline = time.monotonic() + stop_deadline_s
        bridge_ack = receipt.acknowledged_at if receipt.completed.wait(stop_deadline_s) else None
        sdk = runtime.confirm_maintenance_halt(receipt.request_id, deadline) if bridge_ack else None
        return JSONResponse({
            "request_id": receipt.request_id, "bridge_acknowledged_at": bridge_ack,
            "acknowledged_at": utc_now() if sdk else None, "sdk": sdk,
        }, status_code=200 if sdk else 503)

    @app.get("/robots/{robot_id}/modules")
    def modules(robot_id: str):
        target(robot_id)
        return children[robot_id].state.module_snapshot()

    @app.post("/robots/{robot_id}/telemetry/{action}")
    def telemetry(robot_id: str, action: Literal["start", "stop", "retain"]):
        target(robot_id)
        child = children[robot_id]
        service = child.state.telemetry
        if service is None:
            raise HTTPException(404, "Telemetry is unavailable for this robot.")
        try:
            service.manage_archive(action)
        except AssistantError as error:
            raise HTTPException(409, str(error)) from error
        return child.state.module_snapshot()

    @app.post("/robots/{robot_id}/{kind}/{action}")
    def model_worker(robot_id: str, kind: Literal["enrollment", "tracking", "memory"], action: Literal["start", "stop"]):
        target(robot_id)
        child = children[robot_id]
        manage = child.state.manage_enrollment
        if kind != "enrollment":
            worker = getattr(child.state, f"managed_{kind}")
            manage = None if worker is None else lambda method: getattr(worker, method)()
        if manage is None:
            raise HTTPException(404, "This managed worker is unavailable for the selected robot.")
        try:
            manage(action)
        except AssistantError as error:
            raise HTTPException(409, str(error)) from error
        return child.state.module_snapshot()

    return app
