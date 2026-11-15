#!/usr/bin/env python3
"""Build/start/stop an owned Gazebo session; never prune unrelated Docker data."""

import argparse
import fcntl
from dataclasses import asdict, replace
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time
from uuid import uuid4

from teach_and_find.config import VENDOR_SDK_CALLBACKS, Settings, VendorSdkSettings


ROOT = Path(__file__).resolve().parents[1]


def source_hashes():
    paths = [p for p in (ROOT / "robot_runtime").rglob("*")
             if p.is_file() and "__pycache__" not in str(p)]
    paths.append(ROOT / "scripts/puppypi_edge_relay.py")
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def setup(config):
    sources = source_hashes()
    target = ROOT / config.run_dir / "build-context"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(ROOT / "robot_runtime", target, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(ROOT / "scripts/puppypi_edge_relay.py", target / "puppypi_edge_relay.py")
    subprocess.run(["docker", "build", "--label", "io.puppypi.owner=embodied-scout",
                    "-t", config.image, str(target)], check=True)
    if sources != source_hashes():
        raise RuntimeError("Sources changed during build; build again before running")
    image = json.loads(subprocess.check_output(["docker", "image", "inspect", config.image]))[0]
    (ROOT / config.run_dir / "built-image.json").write_text(json.dumps({"image_id": image["Id"], "sources": sources}, indent=2))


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


def container_run_command(profile, name, run, image_id):
    """Bound software rendering inside the selected container CPU budget."""
    threads = profile["software_render_threads"]
    if isinstance(threads, bool) or not isinstance(threads, int) or not 1 <= threads <= 16:
        raise ValueError("Software render threads must be an integer between 1 and 16")
    return ["docker", "run", "--detach", "--name", name,
            "--label", "io.puppypi.owner=embodied-scout",
            "--publish", "127.0.0.1:{0}:{0}".format(profile["relay_port"]),
            "--mount", "type=bind,source={},target=/session,readonly".format(run),
            "--shm-size", "256m", "--cpus", str(profile["cpu_limit"]), "--memory", profile["memory_limit"],
            "--env", "LP_NUM_THREADS={}".format(threads), image_id]


def capture_scene_artifacts(name, run):
    """Retain the actual generated launch/robot without delaying cleanup on failure."""
    outcomes = {}
    for filename in ("vendor-launch.json", "vendor-launch.patch", "simulation.launch", "robot.urdf", "camera-model.json", "physical-model.json"):
        try:
            result = subprocess.run(["docker", "cp", name + ":/tmp/puppypi-scene/" + filename,
                                     str(run / filename)], capture_output=True, timeout=3)
            outcomes[filename] = {"copied": result.returncode == 0,
                                  "error": result.stderr.decode(errors="replace")[:500] if result.returncode else None}
        except subprocess.TimeoutExpired:
            outcomes[filename] = {"copied": False, "error": "artifact copy deadline exceeded"}
    (run / "scene-artifact-capture.json").write_text(json.dumps(outcomes, indent=2))


def serve(profile, run, relay_port, app_port, data_dir=None, control_window_s=None, frame_max_age_s=None):
    import uvicorn
    from teach_and_find.mobile.api import create_app
    from teach_and_find.sim.gazebo_device import GazeboRuntime

    cfg = Settings()
    gazebo_profile = replace(cfg.gazebo, **profile)
    # The callback identity always follows the recorded SDK profile.
    gazebo_profile = replace(gazebo_profile, vendor_sdk_callback=VENDOR_SDK_CALLBACKS[gazebo_profile.vendor_sdk_profile])
    joystick = (gazebo_profile.backend == "hiwonder_sdk_qemu_v1"
                and gazebo_profile.vendor_sdk_profile == "joystick-autogait")
    sdk = VendorSdkSettings()
    if (isinstance(gazebo_profile.stream_jpeg_quality, bool) or
            not isinstance(gazebo_profile.stream_jpeg_quality, int) or
            not 1 <= gazebo_profile.stream_jpeg_quality <= 100):
        raise ValueError("JPEG quality must be an integer between 1 and 100")
    cfg = replace(cfg, gazebo=gazebo_profile,
                  enrollment=replace(cfg.enrollment, enabled=cfg.enrollment.enabled or gazebo_profile.registration_enabled),
                  edge_relay=replace(cfg.edge_relay, host="127.0.0.1", port=relay_port),
                  assistant=replace(cfg.assistant, data_dir=str(session_data_dir(profile, run, data_dir))),
                  mobile=replace(cfg.mobile, port=app_port, jpeg_quality=gazebo_profile.stream_jpeg_quality,
                                 control_challenge_s=control_window_s if control_window_s is not None else cfg.mobile.control_challenge_s,
                                 max_frame_age_s=frame_max_age_s if frame_max_age_s is not None else cfg.mobile.max_frame_age_s,
                                 manual_pitch_rad=gazebo_profile.neutral_pitch_rad,
                                 frame_poll_s=1.0 / gazebo_profile.camera_hz, manual_speed_cm_s=profile["manual_speed_cm_s"],
                                 manual_yaw_rate_rad_s=profile["manual_yaw_rad_s"],
                                 drive_mode="vendor_joystick" if joystick else cfg.mobile.drive_mode,
                                 manual_forward_min_cm_s=sdk.joystick_forward_min_cm_s if joystick else cfg.mobile.manual_forward_min_cm_s,
                                 manual_forward_default_cm_s=sdk.joystick_forward_default_cm_s if joystick else cfg.mobile.manual_forward_default_cm_s))
    if joystick:
        cfg = replace(cfg, motion=replace(cfg.motion, max_vx_cm_s=max(cfg.motion.max_vx_cm_s, sdk.joystick_forward_max_cm_s),
                                          max_yaw_rate_rad_s=max(cfg.motion.max_yaw_rate_rad_s, sdk.joystick_yaw_rad_s)))
    app = create_app(cfg, runtime=GazeboRuntime(cfg))
    (run / "pairing-code.txt").write_text(app.state.sessions.token)
    print("Gazebo console: http://127.0.0.1:{}".format(app_port), flush=True)
    print("Pairing code: " + app.state.sessions.token, flush=True)
    uvicorn.run(app, host="127.0.0.1", port=app_port, access_log=False)


def main():
    def interrupt(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGHUP, interrupt)
    cfg = Settings().gazebo
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["setup", "run"])
    parser.add_argument("--observation-experiments", action="store_true", help="Allow explicitly enabled stationary tracking/recorded memory; quality unqualified")
    parser.add_argument("--registration", action="store_true", help="Start original SAM 2.1 image registration in an isolated worker")
    parser.add_argument("--data-dir", type=Path, help="Explicit persistent evidence store; registration defaults to data/gazebo-registration")
    parser.add_argument("--relay-port", type=int, default=cfg.relay_port)
    parser.add_argument("--app-port", type=int, default=cfg.app_port)
    parser.add_argument("--control-window-s", type=float, default=Settings().mobile.control_challenge_s)
    parser.add_argument("--frame-max-age-s", type=float, default=Settings().mobile.max_frame_age_s)
    parser.add_argument("--backend", choices=["custom_kdl_trot_v1", "hiwonder_sdk_qemu_v1"], default=cfg.backend)
    parser.add_argument("--sdk-profile", choices=sorted(VENDOR_SDK_CALLBACKS), default=cfg.vendor_sdk_profile,
                        help="Explicit original SDK gait profile; no automatic selection on failure")
    parser.add_argument("--physical-model", choices=["puppypi_published_specs_v1", "vendor_cad_v1"],
                        default=cfg.physical_model,
                        help="Explicit robot physical parameters; vendor_cad_v1 keeps vendor CAD-default inertials")
    parser.add_argument("--scene", default=cfg.scene,
                        choices=["furnished_room_v1", "diagnostic_room_v1"],
                        help="Explicit authored Gazebo world; never a fallback")
    parser.add_argument("--serve", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--jpeg-quality", type=int, default=cfg.stream_jpeg_quality,
                        metavar="1..100", help="Explicit JPEG compression profile; source resolution is unchanged")
    parser.add_argument("--render-threads", type=int, default=cfg.software_render_threads,
                        metavar="1..16", help="Explicit Mesa software rendering thread limit")
    parser.add_argument("--tunnel", action="store_true", help="Start an owned temporary Cloudflare HTTPS tunnel")
    args = parser.parse_args()
    if not 1 <= args.jpeg_quality <= 100:
        parser.error("--jpeg-quality must be between 1 and 100")
    if not 1 <= args.render_threads <= 16:
        parser.error("--render-threads must be between 1 and 16")
    if not 0 < args.control_window_s <= 3 or not 0 < args.frame_max_age_s <= 3:
        parser.error("Control and image windows must be within (0, 3] seconds")
    cfg = replace(cfg, backend=args.backend, vendor_sdk_profile=args.sdk_profile,
                  vendor_sdk_callback=VENDOR_SDK_CALLBACKS[args.sdk_profile],
                  physical_model=args.physical_model,
                  scene=args.scene, observation_experiments=args.observation_experiments,
                  registration_enabled=args.registration,
                  software_render_threads=args.render_threads,
                  stream_jpeg_quality=args.jpeg_quality)
    if cfg.backend == "hiwonder_sdk_qemu_v1" and cfg.vendor_sdk_profile == "joystick-autogait":
        sdk = VendorSdkSettings()
        # Original joystick envelope; the bridge and SDK guest enforce the same bound.
        cfg = replace(cfg, manual_speed_cm_s=sdk.joystick_forward_max_cm_s, manual_yaw_rad_s=sdk.joystick_yaw_rad_s,
                      maximum_forward_m_s=sdk.joystick_forward_max_cm_s / 100)
    if args.serve:
        profile = json.loads((args.serve / "profile.json").read_text())
        serve(profile, args.serve, args.relay_port, args.app_port, args.data_dir,
              args.control_window_s, args.frame_max_age_s)
        return
    if args.action == "setup":
        setup(cfg)
        return
    # Deliberately no implicit setup/build or alternate simulator on failure.
    identity = json.loads(subprocess.check_output(["docker", "image", "inspect", cfg.image]))[0]
    built = json.loads((ROOT / cfg.run_dir / "built-image.json").read_text())
    if built["image_id"] != identity["Id"] or built["sources"] != source_hashes():
        raise RuntimeError("Runtime source/image mismatch; run make gazebo-setup explicitly")
    run = ROOT / cfg.run_dir / (time.strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8])
    run.mkdir(parents=True)
    profile = asdict(replace(cfg, relay_port=args.relay_port, app_port=args.app_port))
    data_dir = session_data_dir(profile, run, args.data_dir)
    (run / "profile.json").write_text(json.dumps(profile, indent=2))
    name = "puppypi-gazebo-" + run.name
    manifest = {"container_name": name, "image_id": identity["Id"], "profile": profile, "data_dir":str(data_dir),
                "schema_version": 1, "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                "built_image": built,
                "sources": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                            for folder in [ROOT / "robot_runtime", ROOT / "teach_and_find/sim"]
                            for p in folder.rglob("*") if p.is_file() and "__pycache__" not in str(p)}}
    (run / "manifest.json").write_text(json.dumps(manifest, indent=2))
    app = None
    store_lock = None
    registration_worker = None
    tunnel = None
    tunnel_log = None
    container_log = None
    container_logger = None
    sdk_guest = None
    sdk_exit_recorded = False
    try:
        store_lock = lock_session_store(data_dir)
        if cfg.backend == "hiwonder_sdk_qemu_v1":
            from vendor_sdk_runtime import start_guest
            sdk_guest = start_guest(run, cfg.vendor_sdk_profile)
        subprocess.run(container_run_command(profile, name, run, identity["Id"]),
                       check=True, stdout=subprocess.DEVNULL)
        # Keep the container until cleanup and stream logs, including startup
        # crashes. Auto-removal can erase the failure before the manager sees it.
        container_log = (run / "container.log").open("wb")
        container_logger = subprocess.Popen(["docker", "logs", "--follow", name],
                                             stdout=container_log, stderr=subprocess.STDOUT)
        app = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "run", "--serve", str(run),
                                "--relay-port", str(args.relay_port), "--app-port", str(args.app_port),
                                "--data-dir", str(data_dir),
                                "--control-window-s", str(args.control_window_s),
                                "--frame-max-age-s", str(args.frame_max_age_s)], cwd=ROOT)
        if cfg.registration_enabled:
            worker_python = ROOT / ".venv-tracking/bin/python"
            if not worker_python.is_file():
                raise RuntimeError("Run make enrollment-setup before registration")
            registration_worker = subprocess.Popen([str(worker_python), "-m", "teach_and_find.enrollment_worker"],
                cwd=ROOT, env=dict(os.environ, PUPPYPI_ENROLLMENT_ENABLED="1", TEACH_FIND_DATA_DIR=str(data_dir)))
        if args.tunnel:
            executable = shutil.which("cloudflared")
            if not executable:
                raise RuntimeError("cloudflared is required for the requested tunnel; run make phone-setup")
            tunnel_log = (run / "tunnel.log").open("wb")
            tunnel = subprocess.Popen([executable, "tunnel", "--config", "/dev/null", "--no-autoupdate",
                                       "--protocol", "http2", "--edge-ip-version", "4",
                                       "--url", "http://127.0.0.1:{}".format(args.app_port)],
                                      stdout=tunnel_log, stderr=subprocess.STDOUT)
        print("Session artifacts: " + str(run), flush=True)
        while app.poll() is None:
            if sdk_guest:
                sdk_state = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", sdk_guest],
                                           text=True, capture_output=True)
                if sdk_state.returncode or sdk_state.stdout.strip() != "true":
                    if not sdk_exit_recorded:
                        # The bridge latches SDK disconnection and revokes motion.
                        # Keep real camera/monitoring alive to expose that fault.
                        failure = {"event": "required_sdk_guest_stopped", "container": sdk_guest,
                                   "motion": "unavailable_no_alternative_controller",
                                   "monitoring": "retained_until_operator_stops_session"}
                        (run / "sdk-exit.json").write_text(json.dumps(failure, indent=2) + "\n")
                        print(json.dumps(failure), flush=True)
                        sdk_exit_recorded = True
            if registration_worker and registration_worker.poll() is not None:
                raise RuntimeError("Required SAM registration worker stopped; no fallback")
            if tunnel:
                if tunnel.poll() is not None:
                    raise RuntimeError("Requested tunnel stopped; session is stopping")
                if not (run / "public-url.txt").exists():
                    with (run / "tunnel.log").open("rb") as log:
                        log.seek(0, 2)
                        log.seek(max(0, log.tell() - 65536))
                        match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", log.read().decode(errors="replace"))
                    if match:
                        (run / "public-url.txt").write_text(match[0])
                        print("Phone HTTPS URL: " + match[0], flush=True)
            running = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", name],
                                     text=True, capture_output=True)
            if running.returncode or running.stdout.strip() != "true":
                raise RuntimeError("Gazebo container stopped; no renderer fallback")
            time.sleep(1)
        if app.returncode:
            raise RuntimeError("Console exited with status {}".format(app.returncode))
    finally:
        if registration_worker and registration_worker.poll() is None:
            registration_worker.terminate()
            try:
                registration_worker.wait(timeout=8)
            except subprocess.TimeoutExpired:
                registration_worker.kill()
                registration_worker.wait(timeout=3)
        if tunnel and tunnel.poll() is None:
            tunnel.terminate()
            try:
                tunnel.wait(timeout=5)
            except subprocess.TimeoutExpired:
                tunnel.kill()
                tunnel.wait(timeout=3)
        if tunnel_log:
            tunnel_log.close()
        if app and app.poll() is None:
            app.send_signal(signal.SIGINT)
            try:
                app.wait(timeout=8)
            except subprocess.TimeoutExpired:
                app.terminate()
                app.wait(timeout=5)
        # Exact owned name only; no docker system/image/volume prune.
        capture_scene_artifacts(name, run)
        subprocess.run(["docker", "stop", "--time", "8", name], capture_output=True)
        if container_logger:
            try:
                container_logger.wait(timeout=3)
            except subprocess.TimeoutExpired:
                container_logger.terminate()
                container_logger.wait(timeout=3)
        if container_log:
            container_log.close()
        subprocess.run(["docker", "rm", name], capture_output=True)
        if sdk_guest:
            from vendor_sdk_runtime import stop_guest
            stop_guest(sdk_guest, run)
        if store_lock:
            store_lock.close()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
