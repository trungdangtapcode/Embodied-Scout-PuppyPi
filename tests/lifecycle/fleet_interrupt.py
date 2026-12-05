"""Interrupt the owned Fleet launcher and inspect live Docker cleanup."""

import argparse
from contextlib import ExitStack, closing, contextmanager, suppress
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import select
import signal
import sqlite3
import subprocess
import tempfile
import time

from launcher_observation import ROOT, artifacts, docker_list, wait_until

OPERATOR_PORT = 18661
ADMIN_PORT = 18662


def listeners():
    expression = f"( sport = :{OPERATOR_PORT} or sport = :{ADMIN_PORT} )"
    return subprocess.check_output(["ss", "-ltnH", expression], text=True).splitlines()


@contextmanager
def reserve_fleet_ports():
    with (ROOT / "runs" / "lifecycle-fleet-ports.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Another Fleet lifecycle test owns ports 18661 and 18662.") from None
        if listeners():
            raise SystemExit("Fleet lifecycle test ports must be free.")
        yield


def owns_process(artifact, pid):
    with suppress(FileNotFoundError, ProcessLookupError):
        marker = os.fsencode(f"SCOUT_FLEET_ARTIFACTS={artifact}")
        return marker in Path(f"/proc/{pid}/environ").read_bytes().split(b"\0")
    return False


def live_model_processes(handles):
    poller = select.poll()
    for descriptor in handles.values():
        poller.register(descriptor, select.POLLIN)
    exited = {descriptor for descriptor, events in poller.poll(0) if events & (select.POLLIN | select.POLLHUP)}
    return [pid for pid, descriptor in handles.items() if descriptor not in exited]


def remaining(artifact, model_handles=None):
    project = artifact.name.lower()
    return {
        "containers": [name for name in docker_list("ps", "-a", "--format", "{{.Names}}")
                       if name.startswith(project + "-")],
        "networks": [name for name in docker_list("network", "ls", "--format", "{{.Name}}")
                     if name in (project, project + "_default")],
        "images": [name for name in docker_list("image", "ls", "--format", "{{.Repository}}:{{.Tag}}")
                   if name in ("scout-console:" + project, "puppypi-gazebo-runtime:" + project)],
        "listeners": listeners(),
        "management_sockets": [str(path.relative_to(artifact)) for path in
                               sorted((artifact / "management").glob("*.sock")) if path.is_socket()],
        "model_processes": live_model_processes(model_handles or {}),
    }


def ready(artifact):
    fingerprint = artifact / "deployment-fingerprints.json"
    return fingerprint.is_file() and fingerprint.stat().st_size > 0 and len(listeners()) == 2


def sdk_started(artifact):
    return artifact.name.lower() + "-sim-sdk-1" in docker_list(
        "ps", "--format", "{{.Names}}", "--filter", f"name={artifact.name.lower()}-sim-sdk-1")


def wait_for_cleanup(artifact, deadline, model_handles):
    while True:
        result = remaining(artifact, model_handles)
        if not any(result.values()) and (artifact / "owner-exit.json").is_file():
            return result
        if time.monotonic() >= deadline:
            return result
        time.sleep(.15)


def rescue(artifact, process, current, log, model_handles=None):
    project = artifact.name.lower()
    if not project.startswith("acceptance-fleet-") or artifact.parent != ROOT / "runs":
        raise RuntimeError("Unexpected Fleet test ownership")
    # Stop any foreground test work before removing the exact captured names.
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGTERM)
    for pid in current["model_processes"]:
        with suppress(ProcessLookupError):
            signal.pidfd_send_signal(model_handles[pid], signal.SIGTERM)
    commands = (
        (("container", "rm", "-f"), current["containers"]),
        (("network", "rm"), current["networks"]),
        (("image", "rm"), current["images"]),
    )
    with log.open("w") as output:
        for command, names in commands:
            if names:
                subprocess.run(["docker", *command, *names], stdout=output,
                               stderr=subprocess.STDOUT, timeout=15, check=False)
    for socket in current["management_sockets"]:
        path = artifact / socket
        if path.is_socket():
            path.unlink()
    return remaining(artifact, model_handles)


def saved_reference(artifact, robot, checkpoint):
    path = artifact / "evidence" / robot / "assistant.sqlite3"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute(
            "SELECT record_json FROM reference_lineage WHERE object_id = ?", (checkpoint["reference"],),
        ).fetchall()
        hashes = {}
        for expected in checkpoint["hashes"]:
            blob = db.execute("SELECT payload FROM enrollment_blobs WHERE sha = ?", (expected,)).fetchone()
            if blob is not None:
                hashes[expected] = sha256(blob[0]).hexdigest()
    return {"lineage": [json.loads(row[0]) for row in rows], "digests": hashes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sigkill", choices=("startup", "ready", "registration"), help="Kill only the public launcher.")
    args = parser.parse_args()
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="lifecycle-fleet-interrupt-", dir=runs))
    print(f"Run artifacts: {output}", flush=True)
    log = output / "launcher.log"
    environment = dict(os.environ, SCOUT_OPERATOR_PORT=str(OPERATOR_PORT), SCOUT_ADMIN_PORT=str(ADMIN_PORT),
                       SCOUT_BUILD_GAZEBO_RUNTIME="1", CUDA_VISIBLE_DEVICES="-1")
    registration = args.sigkill == "registration"
    mode = "registration" if registration else "mixed-offline"
    environment["SCOUT_INTERRUPT_AFTER_REGISTRATION_SAVE"] = "1" if registration else "0"
    environment["PUPPYPI_ENROLLMENT_DEVICE"] = "cpu"
    report = {"sigkill_phase": args.sigkill}
    with reserve_fleet_ports(), log.open("w") as stream, ExitStack() as ownership:
        launcher = subprocess.Popen(["bash", "tests/acceptance/fleet/run.sh", mode], cwd=ROOT,
                                    stdout=stream, stderr=subprocess.STDOUT, env=environment, start_new_session=True)
        try:
            artifact = wait_until(lambda: artifacts(log), launcher, 60)
            report["fleet_artifacts"] = str(artifact)
            check = sdk_started if args.sigkill == "startup" else ready
            wait_until(lambda: check(artifact), launcher, 160)
            model_handles = {}
            if registration:
                saved = artifact / "registration-interrupt-checkpoint.json"
                wait_until(saved.is_file, launcher, 180)
                checkpoint = report["registration"] = json.loads(saved.read_bytes())
                model_pids = (checkpoint["supervisor"], checkpoint["worker"], *checkpoint["children"])
                assert len(set(model_pids)) == len(model_pids) and len(model_pids) >= 3
                for pid in model_pids:
                    descriptor = os.pidfd_open(pid)
                    ownership.callback(os.close, descriptor)
                    if not owns_process(artifact, pid):
                        raise RuntimeError(f"Model process {pid} does not belong to this Fleet session.")
                    model_handles[pid] = descriptor
            if args.sigkill:
                report["before_signal"] = remaining(artifact, model_handles)
                assert len(report["before_signal"]["model_processes"]) == len(model_handles)
                began = time.monotonic()
                launcher.kill()
                report["exit_code"] = launcher.wait(timeout=10)
                report["remaining"] = wait_for_cleanup(artifact, began + 15, model_handles)
                report["cleanup_wait_s"] = round(time.monotonic() - began, 3)
            else:
                os.killpg(launcher.pid, signal.SIGINT)
                wait_until(lambda: (artifact / "health-before-teardown.log").exists(), launcher, 12)
                os.killpg(launcher.pid, signal.SIGTERM)
                report["exit_code"] = launcher.wait(timeout=65)
                report["remaining"] = remaining(artifact)
            report["cleanup_log_exists"] = (artifact / "cleanup.log").is_file()
            receipt = artifact / "owner-exit.json"
            report["owner"] = json.loads(receipt.read_text()) if receipt.is_file() else None
            if any(report["remaining"].values()):
                report["after_harness_rescue"] = rescue(
                    artifact, launcher, report["remaining"], output / "rescue.log", model_handles)
            if registration:
                worker_teardown = artifact / "teardown-status.json"
                report["teardown"] = json.loads(worker_teardown.read_bytes()) if worker_teardown.is_file() else None
                report["saved_bravo"] = saved_reference(artifact, "bravo", checkpoint)
                report["saved_alpha"] = saved_reference(artifact, "alpha", checkpoint)
        finally:
            if launcher.poll() is None:
                os.killpg(launcher.pid, signal.SIGINT)
                launcher.wait(timeout=65)
            (output / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    expected = -signal.SIGKILL if args.sigkill else 130
    if (report["exit_code"] != expected or any(report["remaining"].values()) or not report["cleanup_log_exists"]
            or report["owner"] != {"worker_exit_code": 130, "interrupted": True}):
        raise SystemExit("Fleet interruption left resources or lost the first signal's exit status")
    if registration:
        assert len(report["before_signal"]["containers"]) == 8
        assert report["cleanup_wait_s"] <= 15
        assert report["teardown"] == {"run_exit_code": 130, "teardown_exit_code": 0}
        bravo, alpha = report["saved_bravo"], report["saved_alpha"]
        assert bravo["digests"] == {digest: digest for digest in checkpoint["hashes"]}
        assert len(bravo["lineage"]) == 1 and bravo["lineage"][0]["source"]["frame_id"] == checkpoint["frame"]
        assert not alpha["lineage"]
    print("Fleet interruption cleanup passed")


if __name__ == "__main__":
    main()
