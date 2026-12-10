"""Read-only operator inventory. Worker readiness never authorizes motion or certifies quality."""

import json
import shlex
import sqlite3

from teach_and_find.inference.lifetime import owned_heartbeat
from teach_and_find.registration.service import profile as enrollment_profile
from teach_and_find.library import utc_now
from teach_and_find.telemetry.collectors import worker_snapshot


def snapshot(settings, robot, recordings, observer, telemetry, telemetry_error, waypoints,
             managed_enrollment=None, managed_tracking=None, managed_memory=None, managed_search=None,
             managed_vision=None):
    mode = robot.device.mode
    state = robot.status(issue_challenge=False)
    control, camera = state["control"], state["camera"]
    simulation = state.get("simulation") or {}
    with observer.lock:
        phone = observer.status()
    rows = []

    def row(key, name, group, location, method, status, enabled=True, **details):
        rows.append({"id": key, "name": name, "group": group, "location": location,
                     "method": method, "status": status, "enabled": enabled, **details})

    row("console", "Scout API", "Robot", "Host process", "Operator console and session API", "ready")
    calibrated_search = settings.mobile.robot_mode == "search-sim"
    camera_location = {"simulation": "Gazebo container → host", "physical": "PuppyPi relay → host"}.get(mode, "Host process")
    camera_method = {"simulation": "Gazebo RGB", "physical": "Robot relay RGB"}.get(mode, "Synthetic RGB preview")
    if calibrated_search:
        camera_method = "Calibrated search-sim RGB"
    row("camera", "Live camera", "Robot", camera_location, camera_method,
        "ready" if camera["fresh"] else "waiting", age_s=camera["age_s"], error=state.get("error"))
    simulation_backend = simulation.get("backend")
    drive_location = {"hiwonder_sdk_qemu_v1": "Gazebo + SDK containers", "custom_kdl_trot_v1": "Gazebo container"}.get(
        simulation_backend, camera_location)
    drive_method = simulation_backend or control.get("profile") or (
        "Synthetic motion" if mode == "synthetic" else "Physical relay")
    if calibrated_search:
        drive_method = "Calibrated kinematic motion"
    control_fault = (control.get("fault") or {}).get("code") or simulation.get("fault")
    row("drive", "Manual Drive", "Robot", drive_location, drive_method,
        "fault" if control_fault else "active" if control["armed"] else "ready" if control["ready"]
        else "waiting" if control["enabled"] else "off",
        enabled=control["enabled"], error=control_fault or control["reason"])
    row("observer", "Phone camera", "Robot", "Phone browser → host", "Unsynchronized external RGB",
        "active" if phone.get("available") else "idle", age_s=phone.get("receipt_age_s"))
    telemetry_health = telemetry.health() if telemetry else None
    telemetry_code = "TELEMETRY_UNAVAILABLE" if telemetry_error else None
    telemetry_fault = telemetry_error
    recording = False
    if telemetry_health:
        archive = telemetry_health["archive"]
        live = telemetry_health["live"]
        recording = archive["status"] == "recording"
        if archive["diagnostic"]:
            telemetry_code = archive["code"] or "TELEMETRY_ARCHIVE_FAILED"
            telemetry_fault = archive["diagnostic"]
        elif live["diagnostic"]:
            telemetry_code = "TELEMETRY_LIVE_FAILED"
            telemetry_fault = live["diagnostic"]
    row("telemetry", "Telemetry", "Evidence", "Host process", "psutil and MCAP",
        "fault" if telemetry_fault else "active" if recording
        else "idle" if telemetry else "waiting" if settings.telemetry.enabled else "off",
        enabled=settings.telemetry.enabled, error=telemetry_code, diagnostic=telemetry_fault,
        telemetry=telemetry_health,
        management=telemetry.management() if telemetry else None,
        flag="PUPPYPI_TELEMETRY_ENABLED")
    row("replay", "Capture and Replay", "Evidence", "Host process", "Timeline of camera frames and accepted commands",
        "fault" if recordings.failure else "active" if recordings.active else "idle",
        error="RECORDING_FAILED" if recordings.failure else None)
    row("library", "Reference library", "Evidence", "Host process", "Operator-labelled references and observation history", "built_in")
    row("room", "Room history", "Evidence", "Host process", "Recorded sighting queries", "built_in")
    row("inspection", "Checklists", "Evidence", "Host process", "Inspection from recorded assertions", "built_in")

    workers = {}
    inventory_ok = True
    try:
        workers = {report["worker"]: report for report in worker_snapshot(settings.assistant.data_dir, include_jobs=False)}
    except (sqlite3.Error, OSError, ValueError):
        inventory_ok = False
    workspace = f"TEACH_FIND_DATA_DIR={shlex.quote(str(settings.assistant.data_dir))}"

    experiments = "Gazebo requires --observation-experiments."
    definitions = (
        ("enrollment", "Camera registration", "SAM 2.1 and operator approval", ".venv-tracking", None),
        ("vision", "Object comparison", "YOLOE + DINOv2 + ByteTrack", ".venv-vision",
         "Object comparison is blocked in the Gazebo profile." if mode == "simulation" else None),
        ("tracking", "Interactive tracking", "SAM 2.1 + Cutie", ".venv-tracking",
         experiments if mode == "simulation" and not settings.tracking.enabled else None),
        ("memory", "Mind Palace", "Recorded-memory worker and configured API", ".venv-memory",
         experiments if mode == "simulation" and not settings.gazebo.observation_experiments else None),
        ("search", "Station search", "Calibrated search fixture and learned verification", ".venv-vision",
         "Requires the calibrated search-sim backend." if settings.mobile.robot_mode != "search-sim" else None),
    )
    for key, name, method, location, requirement in definitions:
        cfg = getattr(settings, key)
        management = {"enrollment": managed_enrollment, "tracking": managed_tracking,
                      "memory": managed_memory, "search": managed_search, "vision": managed_vision}.get(key)
        management_unavailable = management is not None and management.get("available") is False
        report = owned_heartbeat(workers.get(key, {}), management)
        enabled = None if management_unavailable else bool(management["pid"]) if management else cfg.enabled
        age = report.get("heartbeat_age_s")
        fresh = age is not None and 0 <= age <= getattr(cfg, "worker_stale_s", 8)
        error = report.get("error_code")
        if not error and report.get("error_json"):
            try:
                diagnostic = json.loads(report["error_json"])
            except ValueError:
                diagnostic = None
            if isinstance(diagnostic, dict):
                error = diagnostic.get("code")
        if key == "enrollment" and report and (not management or management["pid"]):
            try:
                expected = management["profile"] if management else enrollment_profile(cfg)
                matches_profile = json.loads(report.get("profile_json") or "null") == expected
            except ValueError:
                matches_profile = False
            if fresh and not matches_profile:
                error = "ENROLLMENT_WORKER_PROFILE_MISMATCH"
        blocked = (key == "vision" and mode == "simulation") or (
            key == "tracking" and mode == "simulation" and not cfg.enabled
            and not settings.gazebo.observation_experiments) or (
            key == "search" and settings.mobile.robot_mode != "search-sim")
        launch_failure = management["failure"] if management else None
        if launch_failure and not error:
            error = f"{key.upper()}_WORKER_EXITED"
        loading = management and fresh and report.get("status") == "loading" and not error
        if key == "tracking" and management and management["pid"]:
            from teach_and_find.tracking.profile import profile_record

            if management["profile"] != profile_record(cfg):
                error = "TRACKING_WORKER_PROFILE_MISMATCH"
        status = ("blocked" if blocked else "unknown" if management_unavailable
                  else "waiting" if management and management.get("stopping")
                  else "fault" if launch_failure else "off" if not enabled
                  else "unknown" if not inventory_ok else "waiting" if not fresh or loading
                  else "fault" if error or report["status"] != "ready" else "ready")
        row(key, name, "Workers", location, method, status, enabled, age_s=age,
            worker_status=report.get("status"), error=error, requirement=requirement,
            management=management, diagnostic=launch_failure,
            flag=f"PUPPYPI_{key.upper()}_ENABLED", setup=f"make {key}-setup",
            start=f"{workspace} make {key}-worker")

    waypoint_state = waypoints.backend()
    waypoint_fault = waypoints.fault
    lightnav = settings.waypoints.backend == "lightnav05"
    row("waypoints", "Waypoint preview", "Workers", "Dedicated CUDA worker",
        "LightNav-0.5 manual query · no actuation" if lightnav else "MiniCPM manual query · no actuation",
        "off" if not settings.waypoints.enabled else "fault" if waypoint_fault else
        "active" if waypoints.busy else "ready" if waypoint_state["ready"] else "waiting",
        settings.waypoints.enabled, error=(waypoint_fault or waypoint_state).get("code") if settings.waypoints.enabled else None,
        flag="PUPPYPI_WAYPOINT_ENABLED", setup=None if lightnav else "make waypoint-setup",
        start=None if lightnav else "make waypoint-worker")
    return {"sampled_at": utc_now(), "mode": mode, "worker_inventory_ok": inventory_ok, "modules": rows}
