"""Run the Scout restart charter against an independently owned rootless daemon."""

import argparse
from contextlib import suppress
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback

from lifecycle.private_engine import PrivateEngine, identity, load_images


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.launch_receipts import launcher_artifacts, read_receipt


def report(path, value):
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(value, indent=2) + "\n")
    pending.replace(path)


def collect_compose_evidence(artifacts, log):
    nested = launcher_artifacts(log)
    if (nested is None or nested.parent != artifacts.parent or nested.is_symlink()
            or not nested.name.startswith("acceptance-compose-")):
        raise RuntimeError("The nested Compose launcher did not report its own deployment directory.")
    owner = read_receipt(nested / "owner-exit.json", {"worker_exit_code": int, "interrupted": bool})
    teardown = read_receipt(nested / "teardown-status.json", {"run_exit_code": int, "teardown_exit_code": int})
    report(artifacts / "compose-exit.json", {"artifacts": str(nested), "owner": owner, "teardown": teardown})
    for name in ("engine-restart-results.json", "deployment-fingerprints.json"):
        if (nested / name).is_file():
            shutil.copyfile(nested / name, artifacts / name)
    return teardown


def run_charter(engine, artifacts, host_identity, private_identity, env, interruption, launcher):
    log = artifacts / "compose.log"
    with log.open("wb") as output:
        run = subprocess.Popen(["bash", launcher, "engine-restart"], env=env, stdout=output,
                               stderr=subprocess.STDOUT, start_new_session=True)
    deadline = time.monotonic() + 360
    outage_done = False
    restart_done = False
    try:
        while run.poll() is None and time.monotonic() < deadline:
            if not outage_done and (artifacts / "engine-stop.request").is_file():
                if interruption == "kill":
                    outcome = engine.crash()
                else:
                    engine.stop()
                    outcome = {"signal": "SIGTERM"}
                during = identity(["docker"])
                if during != host_identity:
                    raise RuntimeError("The original Docker Engine identity changed during the test outage.")
                report(artifacts / "engine-stop.json", {"private_api_exit": engine.confirm_down(),
                                                        "original_daemon": during, **outcome})
                outage_done = True
            if outage_done and not restart_done and (artifacts / "engine-start.request").is_file():
                current = engine.start("restart")
                if current != private_identity:
                    raise RuntimeError("The restarted daemon did not reopen the original private data root.")
                report(artifacts / "engine-start.json", current)
                restart_done = True
            time.sleep(0.2)
        if run.poll() is None:
            raise TimeoutError("The private Docker Engine charter did not finish within six minutes.")
    finally:
        if run.poll() is None:
            try:
                if engine.process is None:
                    engine.start("teardown")
            finally:
                with suppress(ProcessLookupError):
                    os.killpg(run.pid, signal.SIGTERM)
                run.wait(timeout=120)
        teardown = collect_compose_evidence(artifacts, log)
    if run.returncode:
        raise subprocess.CalledProcessError(run.returncode, run.args)
    if teardown["run_exit_code"] or teardown["teardown_exit_code"]:
        raise RuntimeError("The nested Compose teardown was not successful.")
    if not restart_done:
        raise RuntimeError("The hosted browser did not exercise the daemon restart.")


def cleanup(engine, directory, tags, artifacts, host_identity):
    if engine:
        engine.stop()
    # Rootless image layers may belong to subordinate IDs.
    if directory:
        if any(str(directory) in line for line in Path("/proc/self/mountinfo").read_text().splitlines()):
            raise RuntimeError("The private daemon still has a visible mount.")
        if directory.parent != Path("/tmp") or not directory.name.startswith("scout-engine-") or directory.is_symlink():
            raise RuntimeError("Refusing to remove anything except the private daemon tree.")
        try:
            shutil.rmtree(directory)
        except PermissionError:
            subprocess.run(["rootlesskit", sys.executable, "-c",
                            "import shutil,sys; shutil.rmtree(sys.argv[1])", str(directory)], check=True)
    if host_identity is None:
        return
    with (artifacts / "host-image-cleanup.log").open("wb") as log:
        subprocess.run(["docker", "image", "rm", *tags], stdout=log, stderr=log, check=False)
    host_tags = subprocess.check_output(
        ["docker", "image", "ls", "--format", "{{.Repository}}:{{.Tag}}"], text=True, timeout=10,
    ).splitlines()
    remaining = sorted(set(tags).intersection(host_tags))
    current = identity(["docker"])
    report(artifacts / "cleanup.json", {"private_directory_removed": directory is None or not directory.exists(),
                                        "remaining_test_image_tags": remaining,
                                        "original_daemon_after": current})
    if remaining or current != host_identity or (directory and directory.exists()):
        raise RuntimeError("Private Engine teardown does not match the expected host state.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--operator-port", required=True, type=int)
    parser.add_argument("--admin-port", required=True, type=int)
    parser.add_argument("--interruption", choices=("term", "kill"), default="term")
    parser.add_argument("--compose-launcher", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[3]
    os.chdir(project)
    if args.compose_launcher is None:
        env = {**os.environ, "SCOUT_OPERATOR_PORT": str(args.operator_port),
               "SCOUT_ADMIN_PORT": str(args.admin_port)}
        mode = "engine-crash-restart" if args.interruption == "kill" else "engine-restart"
        os.execvpe("bash", ["bash", "tests/acceptance/compose/run.sh", mode], env)
    artifacts = Path(os.environ["SCOUT_ACCEPTANCE_ARTIFACTS"])
    if artifacts.parent != project / "runs" or not artifacts.name.startswith("acceptance-compose-") or artifacts.is_symlink():
        raise RuntimeError("The engine charter requires an owned Compose artifacts directory.")
    app = f"scout-console:{artifacts.name.lower()}"
    guest = f"scout-sdk:{artifacts.name.lower()}"
    simulator = os.environ.get("SCOUT_GAZEBO_RUNTIME_IMAGE")
    owned_runtime = not simulator
    runtime_env = os.environ.copy()
    if owned_runtime:
        simulator = f"puppypi-gazebo-runtime:{artifacts.name.lower()}"
        runtime_env.update(SCOUT_GAZEBO_RUNTIME_IMAGE=simulator,
                           SCOUT_GAZEBO_RUN_DIR=str(artifacts / "runtime"))
    tags = [app, guest, simulator] if owned_runtime else [app, guest]
    run_status, teardown_status = 1, 0
    directory = engine = host_identity = None
    try:
        host_identity = identity(["docker"])
        directory = Path(tempfile.mkdtemp(dir="/tmp", prefix="scout-engine-"))
        engine = PrivateEngine(directory, artifacts)
        guest_pin = json.loads((project / "configs/vendor-sdk-runtime.lock.json").read_text())["python"]
        if owned_runtime:
            with (artifacts / "runtime-build.log").open("wb") as log:
                subprocess.run(
                    [sys.executable, "scripts/gazebo_session.py", "setup"],
                    env=runtime_env, stdout=log, stderr=log, check=True, timeout=240,
                )
        private_identity = engine.start("initial")
        if host_identity["id"] == private_identity["id"] or private_identity["live_restore"]:
            raise RuntimeError("The outage requires a separate Docker Engine with live restore disabled.")
        report(artifacts / "daemon-identities.json", {"original": host_identity, "private": private_identity})
        with (artifacts / "build.log").open("wb") as log:
            subprocess.run(["bash", "deployment/scout/build.sh", app], stdout=log, stderr=log, check=True, timeout=240)
        subprocess.run(["docker", "image", "tag", guest_pin["image"], guest], check=True)
        load_images(engine, app, simulator, guest)
        installed = subprocess.check_output([*engine.cli, "image", "inspect", guest, "--format", "{{.Id}}"],
                                            text=True, timeout=10).strip()
        if installed != guest_pin["image_id"]:
            raise RuntimeError("The imported vendor guest image ID differs from the pinned source.")
        env = {**engine.env, "SCOUT_ACCEPTANCE_ENGINE_DIR": str(artifacts),
               "SCOUT_ACCEPTANCE_PREBUILT_IMAGE": app, "SCOUT_GAZEBO_RUNTIME_IMAGE": simulator,
               "SCOUT_ACCEPTANCE_SOURCE_HOST": os.environ.get("DOCKER_HOST", ""),
               "SCOUT_ACCEPTANCE_SOURCE_CONTEXT": os.environ.get("DOCKER_CONTEXT", ""),
               "SCOUT_ACCEPTANCE_SDK_DIGEST": guest_pin["image"],
               "SCOUT_ACCEPTANCE_SDK_IMAGE_ID": installed,
               "SCOUT_OPERATOR_PORT": str(args.operator_port), "SCOUT_ADMIN_PORT": str(args.admin_port)}
        if owned_runtime:
            env["SCOUT_GAZEBO_RUN_DIR"] = runtime_env["SCOUT_GAZEBO_RUN_DIR"]
        run_charter(engine, artifacts, host_identity, private_identity, env, args.interruption, args.compose_launcher)
        run_status = 0
    except KeyboardInterrupt:
        run_status = 130
    except Exception:
        traceback.print_exc()
    finally:
        try:
            cleanup(engine, directory, tags, artifacts, host_identity)
        except Exception:
            traceback.print_exc()
            teardown_status = 1
        report(artifacts / "teardown-status.json", {"run_exit_code": run_status, "teardown_exit_code": teardown_status})
    return teardown_status or run_status


if __name__ == "__main__":
    raise SystemExit(main())
