"""Exercise report loss or failed teardown after real single-robot browser work."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from compose_launcher_loss import PORTS, listeners, rescue, resources
from launcher_observation import ROOT, artifacts, matrix_directory, wait_until


FIRST = "replay-deletion"
NEXT = "workspace-tools"
BROWSER_REPORT = "replay-deletion.json"


def validate_deployment(directory):
    if directory.parent != ROOT / "runs" or not directory.name.startswith("acceptance-compose-"):
        raise RuntimeError("Unexpected ownership of the Compose test deployment.")
    return directory


def browser_result(path):
    try:
        return json.loads(path.read_bytes())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def audit_copy(matrix_path):
    """Recheck a real run, then alter only a private copy of its receipts."""
    sys.path.insert(0, str(ROOT / "tests/acceptance"))
    from common.matrix_evidence import audit_history
    from common.matrix_runner import ACCEPTANCE, catalog

    matrix = json.loads(matrix_path.read_bytes())
    scope = "Single-robot browser Compose"
    if matrix.get("scope") != scope:
        raise ValueError("Use a single-robot Compose matrix for this readback.")
    current = catalog(ACCEPTANCE / "compose/run.sh")
    name = next((name for name in matrix["selected"] if name in current and
                 matrix["cases"][name]["status"] == "PASS" and current[name]["profile"] == "gazebo"), None)
    if name is None:
        raise ValueError("The matrix must contain a recorded PASS from a hosted Gazebo case.")
    case = matrix["cases"][name]
    hosted = validate_deployment(Path(case["artifacts"]))
    output = Path(tempfile.mkdtemp(prefix="lifecycle-catalog-audit-", dir=ROOT / "runs"))
    scratch = output / "runs"
    directory = scratch / hosted.name
    directory.mkdir(parents=True)
    reports = current[name]["browser_reports"]
    files = ["deployment-fingerprints.json", "owner-exit.json", "teardown-status.json", *reports]
    originals = {filename: sha256((hosted / filename).read_bytes()).hexdigest() for filename in files}
    for filename in files:
        target = directory / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(hosted / filename, target)
    case["artifacts"] = str(directory)
    copied_receipt = scratch / matrix_path.parent.name / "matrix.json"
    copied_receipt.parent.mkdir()
    copied_receipt.write_text(json.dumps(matrix, indent=2) + "\n")

    checks = {"case": name, "original_matrix": str(matrix_path), "original_deployment": str(hosted)}
    available = {name: current[name]}
    checks["intact"] = audit_history(scratch, scope, available)["cases"][name]
    assert checks["intact"]["evidence_verified"], checks["intact"]
    browser = directory / reports[0]
    before = browser.read_bytes()
    changed = before.replace(b"\n", b" ", 1)
    assert changed != before and len(changed) == len(before) and json.loads(changed) == json.loads(before)
    browser.write_bytes(changed)
    checks["changed"] = audit_history(scratch, scope, available)["cases"][name]
    assert {"file": reports[0], "error": "digest_or_size_changed"} in checks["changed"]["evidence_errors"]
    browser.rename(browser.with_suffix(".withheld"))
    checks["missing"] = audit_history(scratch, scope, available)["cases"][name]
    assert {"file": reports[0], "error": "missing"} in checks["missing"]["evidence_errors"]
    assert all(sha256((hosted / filename).read_bytes()).hexdigest() == digest
               for filename, digest in originals.items())
    (output / "result.json").write_text(json.dumps(checks, indent=2) + "\n")
    print(f"Verified the audit against the original and two perturbed copies in {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--hold-network", action="store_true")
    mode.add_argument("--audit-copy", type=Path, help="recheck a copied hosted result and perturb its evidence")
    args = parser.parse_args()
    if args.audit_copy:
        return audit_copy(args.audit_copy.resolve())
    if listeners():
        raise SystemExit("Both single-robot lifecycle test ports must be free.")
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="lifecycle-compose-evidence-", dir=runs))
    print(f"Run artifacts: {directory}", flush=True)
    env = {**os.environ, "SCOUT_OPERATOR_PORT": str(PORTS[0]), "SCOUT_ADMIN_PORT": str(PORTS[1])}
    log = directory / "matrix.log"
    summary_dir = None
    holder = None
    report = {}
    with log.open("w") as output, subprocess.Popen(
        ["python3", "tests/acceptance/matrix.py", "--suite", "compose", FIRST, NEXT],
        cwd=ROOT, env=env, stdout=output, stderr=subprocess.STDOUT, start_new_session=True,
    ) as matrix:
        try:
            summary_dir = wait_until(lambda: matrix_directory(log), matrix, 15)
            first_log = summary_dir / f"{FIRST}.log"
            hosted = validate_deployment(wait_until(
                lambda: artifacts(first_log) if first_log.is_file() else None, matrix, 15,
            ))
            report["matrix"] = str(summary_dir)
            browser_report = hosted / BROWSER_REPORT
            if args.hold_network:
                wait_until(lambda: (hosted / "deployment-fingerprints.json").is_file(), matrix, 120)
                # The idle holder attaches only to this deployment's network.
                # The browser still has to complete its own genuine journey.
                holder = subprocess.check_output(
                    ["docker", "run", "--detach", "--rm", "--pull", "never",
                     "--name", hosted.name + "-network-holder", "--network", hosted.name,
                     "--entrypoint", "/bin/sleep", f"scout-console:{hosted.name}", "180"],
                    text=True, timeout=15,
                ).strip()
                report["holder"] = holder
            browser = wait_until(lambda: browser_result(browser_report), matrix, 120)
            assert not browser.get("failure") and browser["drive"]["armed"] is False, browser
            assert browser["removedImage"] == 404 and browser["afterAcknowledgement"], browser
            if not args.hold_network:
                retained = directory / "retained-replay-deletion.json"
                browser_report.rename(retained)
                report["withheld_report"] = str(retained)

            report["exit_code"] = matrix.wait(timeout=180)
            results = json.loads((summary_dir / "matrix.json").read_bytes())
            first, following = (results["cases"][name] for name in (FIRST, NEXT))
            report.update(first=first, following=following)
            assert first["status"] == "FAIL" and report["exit_code"] == 1, results
            if args.hold_network:
                assert first["teardown"] == {"run_exit_code": 0, "teardown_exit_code": 1}, first
                assert hosted.name in resources(hosted.name)["networks"], first
                assert following["status"] == "UNRUN" and not following.get("launcher_pid"), results
            else:
                assert first["exit_code"] == 0, first
                assert {"file": BROWSER_REPORT, "error": "missing"} in first["evidence_errors"], first
                assert following["status"] == "PASS" and following["started_at"] >= first["finished_at"], results
        finally:
            if matrix.poll() is None:
                matrix.terminate()
                matrix.wait(timeout=65)
            if holder:
                subprocess.run(["docker", "container", "rm", "-f", holder], check=True, timeout=15)
            report["remaining"] = {}
            if summary_dir:
                for case in (FIRST, NEXT):
                    case_log = summary_dir / f"{case}.log"
                    if case_log.is_file() and (owned := artifacts(case_log)):
                        project = validate_deployment(owned).name
                        remaining = resources(project)
                        if any(remaining.values()):
                            rescue(matrix, remaining, directory / f"{case}-cleanup.log")
                        report["remaining"][case] = resources(project)
            (directory / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    assert not any(any(scope.values()) for scope in report["remaining"].values()), report
    print("Verified the matrix evidence and teardown decisions on hosted Scout.")


if __name__ == "__main__":
    main()
