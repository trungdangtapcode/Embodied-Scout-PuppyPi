"""Own the processes and cleanup of one native Gazebo session."""

from contextlib import ExitStack
from dataclasses import asdict, replace
import hashlib
import json
import os
from pathlib import Path
import re
import select
import shutil
import signal
import subprocess
import sys
import time
from uuid import uuid4

from .operator_host import lock_session_store, session_data_dir
from .runtime_container import container_run_command, require_built_image, stop_gazebo


ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = ROOT / "scripts/gazebo_session.py"


def launch_supervisor():
    """The launcher exclusively holds the write end of the supervisor's lifetime pipe."""
    read_fd, write_fd = os.pipe()
    try:
        try:
            supervisor = subprocess.Popen(
                [sys.executable, str(LAUNCHER), *sys.argv[1:], "--launcher-read-fd", str(read_fd)],
                pass_fds=(read_fd,), start_new_session=True, stdin=subprocess.DEVNULL,
            )
        finally:
            os.close(read_fd)
        try:
            result = supervisor.wait()
        except KeyboardInterrupt:
            # Close the link on Ctrl-C/TERM too, then let the owner finish cleanup.
            for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                signal.signal(signum, signal.SIG_IGN)
            os.close(write_fd)
            write_fd = None
            result = supervisor.wait()
    finally:
        if write_fd is not None:
            os.close(write_fd)
    return result if result >= 0 else 128 - result


def supervise_session(cfg, args):
    link = args.launcher_read_fd
    with os.fdopen(link, "rb") as lifetime:
        os.set_inheritable(lifetime.fileno(), False)
        poller = select.poll()
        poller.register(lifetime, select.POLLIN)
        interrupted = False

        def request_stop(signum, frame):
            nonlocal interrupted
            interrupted = True

        for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(signum, request_stop)

        def stopping(timeout=0):
            return interrupted or bool(poller.poll(round(timeout * 1000)))

        run_session(cfg, args, stopping)


def stop_host_process(process, signum, grace):
    if process.poll() is not None:
        return
    if signum is not None:
        process.send_signal(signum)
    try:
        process.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=3)


def run_session(cfg, args, stopping):
    if stopping():
        return
    # Deliberately no implicit setup/build or alternate simulator on failure.
    built = require_built_image(cfg)
    run = ROOT / cfg.run_dir / (time.strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8])
    run.mkdir(parents=True)
    profile = asdict(replace(cfg, relay_port=args.relay_port, app_port=args.app_port))
    data_dir = session_data_dir(profile, run, args.data_dir)
    (run / "profile.json").write_text(json.dumps(profile, indent=2))
    name = "puppypi-gazebo-" + run.name
    host_files = (LAUNCHER, Path(__file__), Path(__file__).with_name("operator_host.py"),
                  Path(__file__).with_name("runtime_container.py"))
    sources = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
               for path in host_files}
    sources.update({str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                    for folder in (ROOT / "robot_runtime", ROOT / "teach_and_find/sim")
                    for path in folder.rglob("*") if path.is_file() and "__pycache__" not in path.parts})
    manifest = {
        "container_name": name,
        "image_id": built["image_id"],
        "profile": profile,
        "data_dir": str(data_dir),
        "schema_version": 1,
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "built_image": built,
        "sources": sources,
    }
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
    gazebo_attempted = False
    try:
        if stopping():
            return
        store_lock = lock_session_store(data_dir)
        print("Session artifacts: " + str(run), flush=True)
        if cfg.backend == "hiwonder_sdk_qemu_v1":
            from scripts.vendor_sdk_runtime import start_guest
            sdk_guest = start_guest(run, cfg.vendor_sdk_profile, stopping=stopping)
        if stopping():
            return
        gazebo_attempted = True
        subprocess.run(container_run_command(profile, name, run, built["image_id"]),
                       check=True, stdout=subprocess.DEVNULL)
        if stopping():
            return
        # Keep the container until cleanup and stream logs, including startup
        # crashes. Auto-removal can erase the failure before the manager sees it.
        container_log = (run / "container.log").open("wb")
        container_logger = subprocess.Popen(["docker", "logs", "--follow", name],
                                             stdout=container_log, stderr=subprocess.STDOUT)
        run_app = [sys.executable, str(LAUNCHER), "run", "--serve", str(run),
                                "--relay-port", str(args.relay_port), "--app-port", str(args.app_port),
                                "--data-dir", str(data_dir),
                                "--control-window-s", str(args.control_window_s),
                                "--command-lease-s", str(args.command_lease_s),
                                "--frame-max-age-s", str(args.frame_max_age_s)]
        if args.admin_port is not None:
            run_app.extend(["--admin-port", str(args.admin_port)])
        if args.admin_static_dir is not None:
            run_app.extend(["--admin-static-dir", str(args.admin_static_dir.resolve())])
        app = subprocess.Popen(run_app, cwd=ROOT)
        if cfg.registration_enabled:
            worker_python = ROOT / ".venv-tracking/bin/python"
            if not worker_python.is_file():
                raise RuntimeError("Run make enrollment-setup before registration")
            registration_worker = subprocess.Popen([str(worker_python), "-m", "teach_and_find.registration.worker"],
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
        while not stopping() and app.poll() is None:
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
            stopping(1)
        if app.returncode:
            raise RuntimeError("Console exited with status {}".format(app.returncode))
    finally:
        with ExitStack() as cleanup:
            if store_lock:
                cleanup.callback(store_lock.close)
            if sdk_guest:
                from scripts.vendor_sdk_runtime import stop_guest
                cleanup.callback(stop_guest, sdk_guest, run)
            if container_log:
                cleanup.callback(container_log.close)
            if container_logger:
                cleanup.callback(stop_host_process, container_logger, None, 3)
            if gazebo_attempted:
                cleanup.callback(stop_gazebo, name, run)
            if tunnel_log:
                cleanup.callback(tunnel_log.close)
            if tunnel:
                cleanup.callback(stop_host_process, tunnel, signal.SIGTERM, 5)
            if registration_worker:
                cleanup.callback(stop_host_process, registration_worker, signal.SIGTERM, 8)
            if app:
                cleanup.callback(stop_host_process, app, signal.SIGINT, 8)
