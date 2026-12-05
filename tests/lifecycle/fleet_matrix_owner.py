"""Kill one live Fleet case and verify the following browser case can start."""

from contextlib import suppress
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile

from fleet_interrupt import (
    ADMIN_PORT,
    OPERATOR_PORT,
    ready,
    remaining,
    reserve_fleet_ports,
    rescue,
)
from launcher_observation import ROOT, artifacts, matrix_directory, wait_until


FIRST = "mixed-offline"
NEXT = "checklists"


def case_launcher(matrix, directory):
    children = Path(f"/proc/{matrix.pid}/task/{matrix.pid}/children").read_text()
    expected = os.fsencode(directory / "launcher" / "common" / "launcher_owner.py")
    for child in map(int, children.split()):
        with suppress(FileNotFoundError):
            args = Path(f"/proc/{child}/cmdline").read_bytes().rstrip(b"\0").split(b"\0")
            if expected in args and args[-1:] == [FIRST.encode()]:
                return child
    return None


def main():
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    evidence = Path(tempfile.mkdtemp(prefix="lifecycle-fleet-owner-", dir=runs))
    print(f"Run artifacts: {evidence}", flush=True)
    environment = dict(os.environ, SCOUT_OPERATOR_PORT=str(OPERATOR_PORT), SCOUT_ADMIN_PORT=str(ADMIN_PORT),
                       SCOUT_BUILD_GAZEBO_RUNTIME="1", CUDA_VISIBLE_DEVICES="-1")
    report = {}
    directory = None
    log = evidence / "matrix.log"
    with reserve_fleet_ports(), log.open("w") as output, subprocess.Popen(
        ["python3", "tests/acceptance/fleet/matrix.py", FIRST, NEXT],
        cwd=ROOT, env=environment, stdout=output, stderr=subprocess.STDOUT, start_new_session=True,
    ) as matrix:
        try:
            directory = wait_until(lambda: matrix_directory(log), matrix, 15)
            first_log = directory / (FIRST + ".log")
            hosted = wait_until(lambda: artifacts(first_log) if first_log.is_file() else None,
                                matrix, 15)
            wait_until(lambda: ready(hosted), matrix, 160)
            launcher = wait_until(lambda: case_launcher(matrix, directory), matrix, 5)
            report["before_signal"] = remaining(hosted)
            report["launcher_pid"] = launcher
            os.kill(launcher, signal.SIGKILL)
            report["matrix_exit"] = matrix.wait(timeout=180)
            result = json.loads((directory / "matrix.json").read_text())
            first, next_case = (result["cases"][name] for name in (FIRST, NEXT))
            report.update(first=first, next_case=next_case)
            assert first["status"] == "FAIL" and first["exit_code"] == -signal.SIGKILL, first
            assert first["owner"] == {"worker_exit_code": 130, "interrupted": True}, first
            assert next_case["started_at"] >= first["finished_at"], result
            assert next_case["status"] == "PASS" and report["matrix_exit"] == 1, result
            assert next_case["artifacts"] != str(hosted), result
            report["remaining"] = {name: remaining(Path(case["artifacts"]))
                                   for name, case in ((FIRST, first), (NEXT, next_case))}
            assert not any(any(left.values()) for left in report["remaining"].values()), report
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
    print("Next Fleet browser case passed after the killed launcher's teardown")


if __name__ == "__main__":
    main()
