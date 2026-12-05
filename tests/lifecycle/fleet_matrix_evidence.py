"""Exercise misplaced evidence and failed teardown after a hosted Fleet journey."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from fleet_interrupt import ADMIN_PORT, OPERATOR_PORT, remaining, rescue, reserve_fleet_ports
from launcher_observation import ROOT, artifacts, matrix_directory, wait_until


FIRST = "sign-out"
NEXT = "checklists"
FINGERPRINT = "deployment-fingerprints.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    fault = parser.add_mutually_exclusive_group()
    fault.add_argument("--hold-network", action="store_true", help="Hold the run's private network open during cleanup.")
    fault.add_argument("--fingerprint-from", type=Path, help="Publish the genuine fingerprint from another Fleet run.")
    args = parser.parse_args()
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    other_fingerprint = None
    if args.fingerprint_from:
        other = args.fingerprint_from.resolve()
        if other.parent != runs or not other.name.startswith("acceptance-fleet-"):
            parser.error("--fingerprint-from must identify a previous Fleet deployment.")
        other_fingerprint = other / FINGERPRINT
        if not other_fingerprint.is_file() or not json.loads(other_fingerprint.read_bytes()).get("sources"):
            parser.error("The other Fleet deployment must have a genuine fingerprint.")
    evidence = Path(tempfile.mkdtemp(prefix="lifecycle-fleet-evidence-", dir=runs))
    print(f"Run artifacts: {evidence}", flush=True)
    environment = dict(os.environ, SCOUT_OPERATOR_PORT=str(OPERATOR_PORT), SCOUT_ADMIN_PORT=str(ADMIN_PORT),
                       SCOUT_BUILD_GAZEBO_RUNTIME="1", CUDA_VISIBLE_DEVICES="-1")
    log = evidence / "matrix.log"
    report = {}
    directory = None
    with reserve_fleet_ports(), log.open("w") as stream, subprocess.Popen(
        ["python3", "tests/acceptance/fleet/matrix.py", FIRST, NEXT],
        cwd=ROOT, env=environment, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True,
    ) as matrix:
        try:
            directory = wait_until(lambda: matrix_directory(log), matrix, 15)
            report["matrix"] = str(directory)
            first_log = directory / (FIRST + ".log")
            hosted = wait_until(lambda: artifacts(first_log) if first_log.is_file() else None, matrix, 15)
            browser_report = hosted / "sign-out.json"
            wait_until(lambda: (hosted / "health-before-teardown.log").is_file() and browser_report.is_file(),
                       matrix, 160)
            sign_out = json.loads(browser_report.read_text())
            resumed = sign_out["stages"][-1]
            assert resumed["forward_cm"] > 0 and resumed["finalStop"], resumed
            if args.hold_network:
                project = hosted.name
                report["network_holder"] = project + "-network-holder"
                subprocess.run(
                    ["docker", "run", "--detach", "--rm", "--pull", "never",
                     "--name", report["network_holder"], "--network", project,
                     "--entrypoint", "/bin/sleep", f"scout-console:{project}", "180"],
                    stdout=subprocess.DEVNULL, timeout=20, check=True,
                )
            elif other_fingerprint:
                current = hosted / FINGERPRINT
                retained = evidence / "retained-deployment-fingerprints.json"
                current.rename(retained)
                shutil.copyfile(other_fingerprint, current)
                report["fingerprint_swap"] = {
                    "original_sha256": sha256(retained.read_bytes()).hexdigest(),
                    "substituted_sha256": sha256(current.read_bytes()).hexdigest(),
                    "original_deployment": hosted.name,
                    "substituted_deployment": other_fingerprint.parent.name,
                }
            else:
                retained = evidence / "retained-sign-out.json"
                browser_report.rename(retained)
                report["withheld_report"] = str(retained)
            report["matrix_exit"] = matrix.wait(timeout=180)
            summary = json.loads((directory / "matrix.json").read_text())
            first, next_case = (summary["cases"][name] for name in (FIRST, NEXT))
            report.update(first=first, next_case=next_case)
            report["remaining"] = {
                name: remaining(Path(case["artifacts"]))
                for name, case in ((FIRST, first), (NEXT, next_case))
                if case.get("artifacts")
            }
            assert first["status"] == "FAIL" and report["matrix_exit"] == 1, summary
            if args.hold_network:
                assert first["teardown"] == {"run_exit_code": 0, "teardown_exit_code": 1}, first
                assert hosted.name in report["remaining"][FIRST]["networks"], report
                assert report["network_holder"] in report["remaining"][FIRST]["containers"], report
                assert next_case["status"] == "UNRUN" and not next_case.get("launcher_pid"), summary
            else:
                assert not any(any(left.values()) for left in report["remaining"].values()), report
                assert first["exit_code"] == 0, first
                issue = {"file": FINGERPRINT, "error": "deployment_mismatch"} if other_fingerprint else {
                    "file": "sign-out.json", "error": "missing",
                }
                assert issue in first["evidence_errors"], first
                assert next_case["started_at"] >= first["finished_at"], summary
                assert next_case["status"] == "PASS", summary
        finally:
            if matrix.poll() is None:
                matrix.terminate()
                matrix.wait(timeout=65)
            if directory:
                for name in (FIRST, NEXT):
                    case_log = directory / (name + ".log")
                    artifact = artifacts(case_log) if case_log.is_file() else None
                    if artifact:
                        left = remaining(artifact)
                        if any(left.values()):
                            report.setdefault("after_harness_rescue", {})[name] = rescue(
                                artifact, matrix, left, evidence / f"{name}-rescue.log")
            (evidence / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    if args.hold_network:
        assert not any(any(left.values()) for left in report.get("after_harness_rescue", {}).values()), report
        print("Matrix stopped after incomplete teardown. The held test network was released.")
    elif other_fingerprint:
        print("Matrix rejected the other deployment's fingerprint and ran the next hosted case.")
    else:
        print("Matrix rejected lost browser evidence and ran the next hosted case.")


if __name__ == "__main__":
    main()
