"""Kill the public single-robot launcher during actual Compose operation."""

import argparse
from contextlib import closing, suppress
import hashlib
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import tempfile
import time

from launcher_observation import ROOT, artifacts, docker_list, wait_until

PORTS = (18671, 18672)
CLEANUP_TIMEOUT_S = 15


def listeners():
    ports = f"( sport = :{PORTS[0]} or sport = :{PORTS[1]} )"
    return subprocess.check_output(["ss", "-ltnH", ports], text=True).splitlines()


def resources(project):
    return {
        "containers": [
            name for compose_project in (f"{project}-console", f"{project}-sim")
            for name in docker_list(
                "ps", "-a", "--filter", f"label=com.docker.compose.project={compose_project}",
                "--format", "{{.Names}}",
            )
        ],
        "networks": [
            name for name in docker_list("network", "ls", "--format", "{{.Name}}")
            if name == project
        ],
        "images": [
            name for name in docker_list("image", "ls", "--format", "{{.Repository}}:{{.Tag}}")
            if name in (f"scout-console:{project}", f"puppypi-gazebo-runtime:{project}")
        ],
        "listeners": listeners(),
    }


def startup(project):
    running = docker_list("ps", "--format", "{{.Names}}")
    return f"{project}-sim-sdk-1" in running and f"{project}-console-scout-1" not in running


def ready(directory):
    path = directory / "archive-duration-results.json"
    try:
        initial = json.loads(path.read_text())["initial"]
    except (FileNotFoundError, KeyError, json.JSONDecodeError):
        return None
    return initial if initial["retainedFrame"] and initial["sha256"] and len(listeners()) == 2 else None


def wait_for_cleanup(project, receipt):
    deadline = time.monotonic() + CLEANUP_TIMEOUT_S
    while True:
        current = resources(project)
        if (not any(current.values()) and receipt.exists()) or time.monotonic() >= deadline:
            return current
        time.sleep(0.15)


def archived_jpeg(directory, observation):
    uri = (directory / "evidence/telemetry.sqlite3").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        row = db.execute(
            "SELECT jpeg FROM frames WHERE session_id = ? AND frame_id = ?",
            (observation["session"], observation["retainedFrame"]),
        ).fetchone()
    return hashlib.sha256(row[0]).hexdigest() if row is not None else None


def rescue(launcher, current, log):
    # The pre-fix shell's browser remains in the session started by this harness.
    with suppress(ProcessLookupError):
        os.killpg(launcher.pid, signal.SIGTERM)
    commands = (
        (("container", "rm", "-f"), current["containers"]),
        (("network", "rm"), current["networks"]),
        (("image", "rm"), current["images"]),
    )
    with log.open("w") as output:
        for command, names in commands:
            if names:
                subprocess.run(
                    ["docker", *command, *names], stdout=output, stderr=subprocess.STDOUT,
                    timeout=15, check=False,
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("startup", "ready"))
    args = parser.parse_args()
    if listeners():
        raise SystemExit("Both single-robot interruption test ports must be free.")
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="lifecycle-compose-launcher-", dir=runs))
    print(f"Run artifacts: {directory}", flush=True)
    log = directory / "launcher.log"
    env = {
        **os.environ, "SCOUT_OPERATOR_PORT": str(PORTS[0]), "SCOUT_ADMIN_PORT": str(PORTS[1]),
        "SCOUT_BUILD_GAZEBO_RUNTIME": "1", "CUDA_VISIBLE_DEVICES": "-1",
    }
    report = {"phase": args.phase}
    with log.open("w") as stream:
        launcher = subprocess.Popen(
            ["bash", "tests/acceptance/compose/run.sh", "archive-duration"],
            cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True,
        )
        try:
            deployment = wait_until(lambda: artifacts(log), launcher, 20)
            if deployment.parent != runs or not deployment.name.startswith("acceptance-compose-"):
                raise RuntimeError("Unexpected single-robot test ownership.")
            project = deployment.name.lower()
            report["deployment"] = str(deployment)
            report["phase_observation"] = wait_until(
                lambda: startup(project) if args.phase == "startup" else ready(deployment), launcher, 120,
            )
            report["before_signal"] = resources(project)
            began = time.monotonic()
            launcher.kill()
            report["exit_code"] = launcher.wait(timeout=5)
            receipt = deployment / "owner-exit.json"
            report["remaining"] = wait_for_cleanup(project, receipt)
            report["cleanup_wait_s"] = time.monotonic() - began
            report["owner"] = json.loads(receipt.read_text()) if receipt.exists() else None
            if any(report["remaining"].values()):
                rescue(launcher, report["remaining"], directory / "rescue.log")
                report["after_rescue"] = resources(project)
            if args.phase == "ready":
                report["archive_after_cleanup_sha256"] = archived_jpeg(deployment, report["phase_observation"])
        finally:
            if launcher.poll() is None:
                launcher.terminate()
                launcher.wait(timeout=65)
            (directory / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    evidence_preserved = args.phase == "startup" or (
        report["archive_after_cleanup_sha256"] == report["phase_observation"]["sha256"]
    )
    if (
        report["exit_code"] != -signal.SIGKILL or any(report["remaining"].values())
        or report["owner"] != {"worker_exit_code": 130, "interrupted": True}
        or report["cleanup_wait_s"] > CLEANUP_TIMEOUT_S
        or not evidence_preserved
    ):
        raise SystemExit("Single-robot Compose did not prove automatic cleanup after launcher loss.")
    print("Single-robot Compose launcher loss cleanup passed.")


if __name__ == "__main__":
    main()
