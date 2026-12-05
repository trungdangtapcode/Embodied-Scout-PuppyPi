"""Separately authenticated host inventory attached to the running Scout API."""

from contextlib import contextmanager
from dataclasses import replace
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import threading
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
import uvicorn

from teach_and_find.mobile.sessions import PairRequest, Sessions, same_origin
from teach_and_find.errors import AssistantError


COOKIE = "scout_host_admin"
DEFAULT_STATIC = Path("runs/scout-admin/static")


def create_admin_app(settings, snapshot, static_dir, manage_enrollment=None, manage_telemetry=None,
                     *, fleet_router=None, manage_search=None, manage_vision=None):
    admin_settings = replace(settings, mobile=replace(settings.mobile, pairing_token=secrets.token_urlsafe(24)))
    sessions = Sessions(admin_settings)
    app = FastAPI(title="Scout Host Administration", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.state.access_code = sessions.token

    def require_session(request):
        session = request.cookies.get(COOKIE)
        if not sessions.valid(session):
            raise HTTPException(401, "Enter the host admin access code.")
        return session

    @app.middleware("http")
    async def boundary(request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"} and not same_origin(request.headers):
            return Response(status_code=403)
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/session")
    def session_status(request: Request):
        require_session(request)
        return {"paired": True, "fleet": True} if fleet_router else {"paired": True}

    @app.post("/api/session")
    def login(body: PairRequest, request: Request, response: Response):
        address = request.client.host if request.client else "local"
        session = sessions.pair(body.token, address)
        response.set_cookie(COOKIE, session, httponly=True, samesite="strict", path="/")
        return {"paired": True, "fleet": True} if fleet_router else {"paired": True}

    @app.delete("/api/session")
    def logout(request: Request, response: Response):
        session = require_session(request)
        sessions.revoke(session)
        response.delete_cookie(COOKIE, path="/")
        return {"paired": False}

    @app.get("/api/modules")
    def modules(request: Request):
        require_session(request)
        return snapshot()

    @app.post("/api/modules/enrollment/{action}")
    def enrollment(action: Literal["start", "stop"], request: Request):
        require_session(request)
        if manage_enrollment is None:
            raise HTTPException(404, "Registration is configured outside this dashboard.")
        try:
            manage_enrollment(action)
        except AssistantError as error:
            raise HTTPException(409, str(error)) from error
        except OSError as error:
            raise HTTPException(503, f"Registration process operation failed: {error}") from error
        return snapshot()

    @app.post("/api/modules/telemetry/{action}")
    def telemetry(action: Literal["start", "stop", "retain"], request: Request):
        require_session(request)
        if manage_telemetry is None:
            raise HTTPException(404, "Telemetry is unavailable in this session.")
        try:
            manage_telemetry(action)
        except AssistantError as error:
            raise HTTPException(409, str(error)) from error
        except (OSError, sqlite3.Error) as error:
            raise HTTPException(503, f"Telemetry archive operation failed: {error}") from error
        return snapshot()

    @app.post("/api/modules/{module}/{action}")
    def model_worker(module: Literal["search", "vision"], action: Literal["start", "stop"], request: Request):
        require_session(request)
        manage = {"search": manage_search, "vision": manage_vision}[module]
        if manage is None:
            raise HTTPException(404, "This worker is configured outside this dashboard.")
        try:
            manage(action)
        except AssistantError as error:
            raise HTTPException(409, str(error)) from error
        except (OSError, sqlite3.Error) as error:
            raise HTTPException(503, "Model worker operation failed.") from error
        return snapshot()

    if fleet_router:
        app.include_router(fleet_router(require_session))
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="admin-ui")
    return app


@contextmanager
def host_admin(settings, snapshot, port, static_dir, code_path=None, manage_enrollment=None,
               manage_telemetry=None, *, bind_host="127.0.0.1", manage_search=None, manage_vision=None):
    if port is None:
        yield
        return
    directory = Path(static_dir)
    if not (directory / "index.html").is_file():
        raise RuntimeError("Host administration bundle missing. Run make admin-build.")
    app = create_admin_app(settings, snapshot, directory, manage_enrollment, manage_telemetry,
                           manage_search=manage_search, manage_vision=manage_vision)
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((bind_host, port))
        server = uvicorn.Server(uvicorn.Config(app, log_config=None, access_log=False, timeout_graceful_shutdown=2))
        if code_path is None:
            print(f"Host administration access code: {app.state.access_code}", flush=True)
        else:
            with open(code_path, "x", opener=lambda name, flags: os.open(name, flags, 0o600)) as file:
                file.write(app.state.access_code + "\n")
            print(f"Host administration access code file: {code_path}", flush=True)
        print(f"Host administration: http://127.0.0.1:{port}", flush=True)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, name="scout-host-admin")
        thread.start()
        try:
            yield
        finally:
            server.should_exit = True
            thread.join()
