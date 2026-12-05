"""Kill the public native tracking launcher and inspect its owned resources."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import sqlite3
import subprocess
import tempfile
import time

from launcher_observation import ROOT, artifacts, docker_list, listeners, owned_processes, stop_owned_processes, wait_until


CLEANUP_SECONDS = 15
PORTS = (18769, 18770)
WORKER = "teach_and_find.tracking.worker"


def resources(deployment):
    prefixes = ("puppypi-gazebo-", "puppypi-vendor-sdk-")
    session_ids = [manifest.parent.name for manifest in (deployment / "runtime").glob("*/manifest.json")
                   if re.fullmatch(r"\d{8}-\d{6}-[a-f0-9]{8}", manifest.parent.name)]
    names = {prefix + session for prefix in prefixes for session in session_ids}
    image = f"puppypi-gazebo-runtime:{deployment.name.lower()}"
    return {
        "processes": owned_processes(deployment, WORKER),
        "containers": [name for name in docker_list("ps", "-a", "--format", "{{.Names}}") if name in names],
        "image_tags": docker_list("image", "ls", image, "--format", "{{.Repository}}:{{.Tag}}"),
        "listeners": listeners(PORTS),
    }


def live_pair(deployment):
    path = deployment / "store" / "assistant.sqlite3"
    if not path.is_file():
        return None
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0.15)) as db:
        try:
            observations = db.execute("""
                SELECT o.session_id, o.sequence, o.record_json
                FROM tracking_observations AS o JOIN tracking_sessions AS s ON o.session_id = s.id
                WHERE s.status = 'running' AND o.sequence > 0 ORDER BY o.sequence DESC LIMIT 1
            """).fetchall()
        except sqlite3.OperationalError:
            return None
    for sid, sequence, raw in observations:
        info = json.loads(raw)
        if (info["source"] == "actual_original_cutie_inference" and info["stream_phase_after"] == "live"):
            return {"session": sid, "sequence": sequence, "frame_id": info["frame_id"],
                    "image_sha": info["image_sha"], "mask_sha": info["mask_sha"]}
    return None


def retained_digests(deployment, evidence):
    return {
        kind: hashlib.sha256((deployment / "store" / folder / f"{evidence[kind]}.png").read_bytes()).hexdigest()
        for kind, folder in (("image_sha", "images"), ("mask_sha", "tracking-masks"))
    }


def settled_resources(deployment, deadline, receipt=None):
    while True:
        left = resources(deployment)
        receipt_ready = receipt is None or receipt.is_file()
        if (not any(left.values()) and receipt_ready) or time.monotonic() >= deadline:
            return left
        time.sleep(0.15)


def rescue(deployment, left, log):
    stop_owned_processes(deployment, left["processes"])
    with log.open("w") as stream:
        for command, names in ((["container", "rm", "-f"], left["containers"]),
                               (["image", "rm"], left["image_tags"])):
            if names:
                subprocess.run(["docker", *command, *names], stdout=stream, stderr=subprocess.STDOUT,
                               timeout=15, check=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("startup", "live"))
    args = parser.parse_args()
    if listeners(PORTS):
        raise SystemExit("Both native tracking test ports must be free.")
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="lifecycle-tracking-launcher-", dir=runs))
    print(f"Run artifacts: {directory}", flush=True)
    log = directory / "launcher.log"
    environment = {**os.environ, "PUPPYPI_HANDOFF_BOX": "[0.42,0.34,0.56,0.55]",
                   "PUPPYPI_HANDOFF_BOX_NORMALIZED": "1", "CUDA_VISIBLE_DEVICES": "-1"}
    report = {"phase": args.phase}
    with log.open("w") as stream, subprocess.Popen(
        ["bash", "tests/acceptance/tracking/run.sh", "duration"], cwd=ROOT, env=environment,
        stdout=stream, stderr=subprocess.STDOUT, start_new_session=True,
    ) as launcher:
        deployment = None
        try:
            deployment = wait_until(lambda: artifacts(log), launcher, 20)
            if deployment.parent != runs or not deployment.name.startswith("acceptance-tracking-"):
                raise RuntimeError("Unexpected native tracking test ownership.")
            report["deployment"] = str(deployment)
            def worker():
                return next((row for row in owned_processes(deployment, WORKER) if row["worker"]), None)

            report["worker"] = wait_until(worker, launcher, 120)
            if args.phase == "live":
                report["live_pair"] = wait_until(lambda: live_pair(deployment), launcher, 35)
            else:
                assert live_pair(deployment) is None, "The launcher reached a live result before the startup interruption."
            report["before_signal"] = resources(deployment)
            assert len(report["before_signal"]["containers"]) == 2 and len(report["before_signal"]["listeners"]) == 2
            start = time.monotonic()
            launcher.kill()
            report["exit_code"] = launcher.wait(timeout=5)
            receipt = deployment / "owner-exit.json"
            report["remaining"] = settled_resources(deployment, start + CLEANUP_SECONDS, receipt)
            report["cleanup_seconds"] = time.monotonic() - start
            report["owner"] = json.loads(receipt.read_bytes()) if receipt.is_file() else None
            teardown = deployment / "teardown-status.json"
            report["teardown"] = json.loads(teardown.read_bytes()) if teardown.is_file() else None
            if args.phase == "live":
                report["retained"] = retained_digests(deployment, report["live_pair"])
        finally:
            if launcher.poll() is None:
                launcher.terminate()
                launcher.wait(timeout=45)
            if deployment and deployment.parent == runs and deployment.name.startswith("acceptance-tracking-"):
                left = resources(deployment)
                if any(left.values()):
                    rescue(deployment, left, directory / "rescue.log")
                    report["after_rescue"] = settled_resources(deployment, time.monotonic() + 15)
            (directory / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    evidence_matches = args.phase != "live" or all(
        digest == report["live_pair"][kind] for kind, digest in report["retained"].items()
    )
    if (report["exit_code"] != -signal.SIGKILL or any(report["remaining"].values()) or not evidence_matches or
            report["cleanup_seconds"] > CLEANUP_SECONDS or
            report["teardown"] != {"run_exit_code": 130, "teardown_exit_code": 0} or
            report["owner"] != {"worker_exit_code": 130, "interrupted": True}):
        raise SystemExit("Native tracking did not prove automatic cleanup after launcher loss.")
    print("Native tracking launcher loss cleanup passed.")


if __name__ == "__main__":
    main()
