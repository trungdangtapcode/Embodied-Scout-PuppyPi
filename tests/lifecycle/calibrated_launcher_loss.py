"""Interrupt the actual native Search or Vision launcher during CPU inference."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import tempfile
import time

from launcher_observation import ROOT, artifacts, listeners, owned_processes, stop_owned_processes, wait_until


CLEANUP_SECONDS = 15
PROFILES = {
    "search": ((19076, 19077), "teach_and_find.search.worker"),
    "vision": ((19078, 19079), "teach_and_find.inference.vision.worker"),
}
INFERENCE_SQL = {
    "search": """
        SELECT s.id, e.record_json FROM searches AS s JOIN search_events AS e ON e.search_id=s.id
        WHERE s.status='running' AND e.kind='frame_inferred' ORDER BY e.id LIMIT 1
    """,
    "vision": """
        SELECT j.id, s.record_json FROM memory_jobs AS j JOIN memory_steps AS s ON s.job_id=j.id
        WHERE j.status='running' AND j.kind='vision' AND s.stage='frame_inferred' ORDER BY s.ordinal LIMIT 1
    """,
}
RESULT_SQL = {
    "search": "SELECT status, result_json FROM searches WHERE id=?",
    "vision": "SELECT status, result_json FROM memory_jobs WHERE id=?",
}
RECORD_SQL = {
    "search": "SELECT record_json FROM search_events WHERE search_id=? AND kind='frame_inferred' ORDER BY id LIMIT 1",
    "vision": "SELECT record_json FROM memory_steps WHERE job_id=? AND stage='frame_inferred' ORDER BY ordinal LIMIT 1",
}


def database(deployment):
    return closing(sqlite3.connect((deployment / "store/assistant.sqlite3").as_uri() + "?mode=ro", uri=True, timeout=0.15))


def digest(record):
    return hashlib.sha256(record.encode()).hexdigest()


def active_inference(deployment, profile, module):
    if not (deployment / "credentials/pairing-code.txt").is_file():
        return None
    with database(deployment) as db:
        try:
            row = db.execute(INFERENCE_SQL[profile]).fetchone()
        except sqlite3.OperationalError as error:
            if error.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            return None
    if row and (worker := next((process for process in owned_processes(deployment, module) if process["worker"]), None)):
        return {"id": row[0], "frame_inference_sha256": digest(row[1]), "worker": worker}
    return None


def retained_inference(deployment, profile, job):
    with database(deployment) as db:
        status, result = db.execute(RESULT_SQL[profile], (job,)).fetchone()
        (step,) = db.execute(RECORD_SQL[profile], (job,)).fetchone()
        (sightings,) = db.execute("SELECT COUNT(*) FROM model_sightings").fetchone()
    return {"status": status, "has_result": result is not None, "frame_inference_sha256": digest(step), "sightings": sightings}


def snapshot(deployment, module, ports):
    return {"processes": owned_processes(deployment, module), "listeners": listeners(ports)}


def observe_cleanup(deployment, module, ports, deadline, receipt=None):
    while True:
        left = snapshot(deployment, module, ports)
        terminal = (receipt is None or receipt.is_file()) and not any(left.values())
        if terminal or time.monotonic() >= deadline:
            return left
        time.sleep(0.15)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    profile = args.profile
    ports, module = PROFILES[profile]
    if listeners(ports):
        raise SystemExit("Both calibrated interruption test ports must be free.")
    fixture = args.fixture.resolve(strict=True)
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix=f"lifecycle-{profile}-launcher-", dir=runs))
    print(f"Run artifacts: {directory}", flush=True)
    prefix = f"SCOUT_{profile.upper()}_TEST_"
    env = {**os.environ, prefix + "OPERATOR_PORT": str(ports[0]), prefix + "ADMIN_PORT": str(ports[1]),
           "CUDA_VISIBLE_DEVICES": "-1"}
    log = directory / "launcher.log"
    report = {"profile": profile}
    deployment = None
    with log.open("w") as output, subprocess.Popen(
        ["bash", f"tests/acceptance/{profile}/admin-worker.sh", str(fixture)], cwd=ROOT, env=env,
        stdout=output, stderr=subprocess.STDOUT, start_new_session=True,
    ) as launcher:
        try:
            candidate = wait_until(lambda: artifacts(log), launcher, 20)
            if candidate.parent != runs or not candidate.name.startswith(f"acceptance-{profile}-admin-"):
                raise RuntimeError("Unexpected calibrated test deployment ownership.")
            deployment = candidate
            report["deployment"] = str(deployment)
            active = wait_until(lambda: active_inference(deployment, profile, module), launcher, 180)
            report["active_inference"] = active
            report["before_signal"] = snapshot(deployment, module, ports)
            assert len(report["before_signal"]["listeners"]) == 2
            before = time.monotonic()
            launcher.kill()
            report["exit_code"] = launcher.wait(timeout=5)
            owner = deployment / "owner-exit.json"
            report["remaining"] = observe_cleanup(deployment, module, ports, before + CLEANUP_SECONDS, owner)
            report["elapsed_s"] = time.monotonic() - before
            report["owner"] = json.loads(owner.read_bytes()) if owner.is_file() else None
            teardown = deployment / "teardown-status.json"
            report["teardown"] = json.loads(teardown.read_bytes()) if teardown.is_file() else None
            report["stored_job"] = retained_inference(deployment, profile, active["id"])
        finally:
            if launcher.poll() is None:
                launcher.terminate()
                launcher.wait(timeout=45)
            if deployment:
                left = snapshot(deployment, module, ports)
                if any(left.values()):
                    stop_owned_processes(deployment, left["processes"])
                    report["after_rescue"] = observe_cleanup(deployment, module, ports, time.monotonic() + CLEANUP_SECONDS)
            (directory / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    stored = report["stored_job"]
    if (report["exit_code"] != -signal.SIGKILL or any(report["remaining"].values()) or
            report["elapsed_s"] > CLEANUP_SECONDS or
            report["owner"] != {"worker_exit_code": 130, "interrupted": True} or
            report["teardown"] != {"run_exit_code": 130, "teardown_exit_code": 0} or
            stored != {"status": "interrupted", "has_result": False, "sightings": 0,
                       "frame_inference_sha256": report["active_inference"]["frame_inference_sha256"]}):
        raise SystemExit(f"Calibrated {profile} launcher did not prove interruption and automatic cleanup.")
    print(f"Calibrated {profile} launcher loss cleanup passed.")


if __name__ == "__main__":
    main()
