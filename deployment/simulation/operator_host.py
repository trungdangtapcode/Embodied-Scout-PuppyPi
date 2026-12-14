"""Compose the operator app, Admin and store for a selected Gazebo relay."""

from contextlib import nullcontext
import fcntl
import os
from pathlib import Path

from teach_and_find.config import Settings


ROOT = Path(__file__).resolve().parents[2]


def session_data_dir(profile, run, explicit=None):
    selected = explicit or os.getenv("TEACH_FIND_DATA_DIR")
    if selected is None:
        selected = profile.get("registration_data_dir", Settings().gazebo.registration_data_dir) if profile.get("registration_enabled") else run / "store"
    return Path(selected).expanduser().resolve()


def lock_session_store(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    handle = (data_dir / "gazebo-session.lock").open("a")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        raise RuntimeError("Another managed Gazebo app owns this evidence store; stop it or select a different --data-dir") from None
    return handle


def serve(profile, run, relay_port, app_port, data_dir=None, control_window_s=None, frame_max_age_s=None,
          *, admin_port=None, admin_static_dir=None, relay_host="127.0.0.1", credentials_dir=None,
          bind_host="127.0.0.1", embedded_worker_management=True, command_lease_s=None):
    import uvicorn
    from teach_and_find.mobile.api import create_app
    from teach_and_find.sim.gazebo_device import GazeboRuntime, gazebo_console_settings

    cfg = gazebo_console_settings(profile, session_data_dir(profile, run, data_dir), relay_host, relay_port, app_port,
                                  control_window_s, frame_max_age_s, command_lease_s=command_lease_s)
    managed_enrollment = None
    if admin_port is not None and not cfg.enrollment.enabled and embedded_worker_management:
        from teach_and_find.mobile.admin.enrollment import ManagedEnrollment

        managed_enrollment = ManagedEnrollment(cfg, ROOT, run)
    if managed_enrollment:
        app = create_app(cfg, runtime=GazeboRuntime(cfg), managed_enrollment=managed_enrollment)
    else:
        app = create_app(cfg, runtime=GazeboRuntime(cfg))
    credentials = credentials_dir or run
    with open(credentials / "pairing-code.txt", "w", opener=lambda name, flags: os.open(name, flags, 0o600)) as code:
        code.write(app.state.sessions.token)
    print("Gazebo console: http://127.0.0.1:{}".format(app_port), flush=True)
    if credentials_dir is None:
        print("Pairing code: " + app.state.sessions.token, flush=True)
    admin = nullcontext()
    if admin_port is not None:
        from teach_and_find.mobile.admin.api import DEFAULT_STATIC, host_admin

        admin = host_admin(cfg, app.state.module_snapshot, admin_port, admin_static_dir or DEFAULT_STATIC,
                           credentials / "admin-access-code.txt", app.state.manage_enrollment,
                           app.state.telemetry.manage_archive if app.state.telemetry else None,
                           bind_host=bind_host)
    with admin:
        uvicorn.run(app, host=bind_host, port=app_port, access_log=False)
