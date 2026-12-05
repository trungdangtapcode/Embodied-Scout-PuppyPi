"""Run the separately paired Scout Fleet administration service."""

import argparse
from http.client import HTTPException as HTTPTransportError
import os
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
import uvicorn

from teach_and_find.config import Settings
from teach_and_find.mobile.admin.api import create_admin_app
from teach_and_find.mobile.fleet.private import local_request


def fleet_admin_router(directory: Path, require_session):
    router = APIRouter(prefix="/api/fleet")

    def request(service, method, endpoint, *, timeout=3.0):
        try:
            status, data = local_request(directory / service, method, endpoint, timeout=timeout)
        except (OSError, ValueError, HTTPTransportError) as error:
            label = "Scout live service" if service == "scout.sock" else "Simulator deployment service"
            raise HTTPException(503, f"{label} unavailable ({type(error).__name__}).") from error
        if not 200 <= status < 300:
            message = data.get("detail") if isinstance(data, dict) else None
            raise HTTPException(status, message or "Fleet deployment service rejected the action.")
        return data

    @router.get("/robots")
    def robots(browser: Request):
        require_session(browser)
        observations = request("scout.sock", "GET", "/robots")
        lifecycle_error = None
        try:
            lifecycle = request("supervisor.sock", "GET", "/operations", timeout=0.75)
        except HTTPException as error:
            if error.status_code not in {404, 503}:
                raise
            lifecycle = None
            lifecycle_error = error.detail
        operations = lifecycle["operations"] if lifecycle else {}
        return {
            "robots": [{**row, "operation": operations.get(row["id"])} for row in observations],
            "lifecycle_available": lifecycle is not None,
            "lifecycle_error": lifecycle_error,
            "busy": lifecycle["busy"] if lifecycle else None,
        }

    @router.post("/robots/{robot_id}/{action}", status_code=202)
    def lifecycle(robot_id: str, action: Literal["start", "stop"], browser: Request):
        require_session(browser)
        return request("supervisor.sock", "POST", f"/robots/{robot_id}/{action}")

    @router.get("/robots/{robot_id}/modules")
    def modules(robot_id: str, browser: Request):
        require_session(browser)
        return request("scout.sock", "GET", f"/robots/{robot_id}/modules")

    @router.post("/robots/{robot_id}/modules/telemetry/{action}")
    def telemetry(robot_id: str, action: Literal["start", "stop", "retain"], browser: Request):
        require_session(browser)
        return request("scout.sock", "POST", f"/robots/{robot_id}/telemetry/{action}")

    @router.post("/robots/{robot_id}/modules/{kind}/{action}")
    def model_worker(robot_id: str, kind: Literal["enrollment", "tracking", "memory"], action: Literal["start", "stop"], browser: Request):
        require_session(browser)
        return request("scout.sock", "POST", f"/robots/{robot_id}/{kind}/{action}", timeout=16.0)

    return router


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--management-dir", type=Path, required=True)
    parser.add_argument("--static-dir", type=Path, required=True)
    parser.add_argument("--credentials-dir", type=Path, required=True)
    args = parser.parse_args()

    def not_single_robot():
        raise HTTPException(404, "Select a robot to inspect its modules.")

    app = create_admin_app(Settings(), not_single_robot, args.static_dir,
                           fleet_router=lambda auth: fleet_admin_router(args.management_dir, auth))
    with open(args.credentials_dir / "admin-access-code.txt", "w",
              opener=lambda name, flags: os.open(name, flags, 0o600)) as code:
        code.write(app.state.access_code)
    uvicorn.run(app, host="0.0.0.0", port=8080, access_log=False)


if __name__ == "__main__":
    main()
