"""Compose the calibrated Search operator and the loopback Admin."""

from contextlib import contextmanager
from dataclasses import replace
import os
from pathlib import Path
import secrets

from teach_and_find.mobile.admin.api import DEFAULT_STATIC, host_admin
from teach_and_find.mobile.admin.search import ManagedSearch
from teach_and_find.mobile.admin.vision import ManagedVision
from teach_and_find.mobile.api import create_app


def configured_search(settings, operator_port):
    if settings.mobile.robot_mode != "search-sim" or not 1 <= operator_port <= 65535:
        raise ValueError("Managed Station Search requires search-sim and a fixed loopback operator port.")
    return replace(
        settings,
        mobile=replace(settings.mobile, pairing_token=settings.mobile.pairing_token or secrets.token_urlsafe(24)),
        search=replace(settings.search, host_url=f"http://127.0.0.1:{operator_port}"),
    )


@contextmanager
def search_console(settings, admin_port, *, static_dir=DEFAULT_STATIC, credentials_dir=None, runtime=None):
    root = Path(__file__).resolve().parents[2]
    run = Path(settings.assistant.data_dir) / "host-admin"
    run.mkdir(parents=True, exist_ok=True, mode=0o700)
    managed = ManagedSearch(settings, root, run)
    vision = ManagedVision(settings, root, run)
    app = create_app(settings, runtime=runtime, managed_search=managed, managed_vision=vision)
    credentials = Path(credentials_dir) if credentials_dir else None
    if credentials:
        credentials.mkdir(parents=True, exist_ok=True, mode=0o700)
        with open(
            credentials / "pairing-code.txt", "x",
            opener=lambda name, flags: os.open(name, flags, 0o600),
        ) as stream:
            stream.write(app.state.sessions.token + "\n")
    else:
        print(f"Pairing code (enter on your device): {app.state.sessions.token}", flush=True)
    try:
        with host_admin(
            settings,
            app.state.module_snapshot,
            admin_port,
            static_dir,
            credentials / "admin-access-code.txt" if credentials else None,
            manage_telemetry=app.state.telemetry.manage_archive if app.state.telemetry else None,
            manage_search=app.state.manage_search,
            manage_vision=vision.manage,
        ):
            yield app
    finally:
        vision.stop()
