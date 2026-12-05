"""Run the catalogued browser journeys in independent hosted sessions."""

import argparse
from contextlib import ExitStack, suppress
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time

from android.device import device_blocker

from .deployment_fingerprints import FINGERPRINT_FILENAME
from .launch_receipts import launcher_artifacts, read_receipt
from .matrix_evidence import audit_history, collect_evidence, evidence_deployment_id


ROOT = Path(__file__).resolve().parents[3]
ACCEPTANCE = Path(__file__).resolve().parents[1]
SUITE_NAMES = {"compose": "Single-robot", "fleet": "Fleet", "native": "Native"}
NATIVE_DEPLOYMENTS = {
    "native-tracking": "acceptance-tracking-",
    "native-tracking-source": "acceptance-tracking-",
    "native-search": "acceptance-search-admin-",
    "native-vision": "acceptance-vision-admin-",
}
MODEL_CASE_LOCK = ROOT / "runs/scout-admin/fleet-acceptance-cpu.lock"


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def catalog(launcher):
    listing = subprocess.check_output(["bash", launcher, "--list-with-evidence"], cwd=ROOT, text=True)
    scenarios = {}
    for line in listing.splitlines():
        name, profile, reports = line.split("\t")
        browser_reports = reports.split()
        if not browser_reports or any(
            path.is_absolute() or ".." in path.parts or path.suffix != ".json"
            for path in map(Path, browser_reports)
        ):
            raise ValueError(f"Invalid browser evidence catalog for {name}.")
        scenarios[name] = {"profile": profile, "browser_reports": browser_reports, "status": "UNRUN"}
    return scenarios


def write_report(directory, report):
    pending = directory / "matrix.json.tmp"
    pending.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    pending.replace(directory / "matrix.json")


def wait_for_owner(artifacts, timeout):
    receipt = artifacts / "owner-exit.json"
    deadline = time.monotonic() + timeout
    while True:
        if receipt.is_file():
            return receipt
        if time.monotonic() >= deadline:
            return None
        time.sleep(0.1)


def acquire_model_case_slot(lock, stop_requested):
    while not stop_requested():
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            time.sleep(0.25)
    return False


def wait_for_launcher(launcher, stop_requested):
    while not stop_requested():
        try:
            return launcher.wait(timeout=0.5), False
        except subprocess.TimeoutExpired:
            continue
    code = launcher.poll()
    if code is not None:
        return code, False

    # Send one interruption. A later stop signal must not break the wait for
    # the launcher's EXIT trap and leave its deployment running.
    with suppress(ProcessLookupError):
        os.killpg(launcher.pid, signal.SIGINT)
    return launcher.wait(), True


def run_case(name, suite, directory, launcher_path, environment, case, stop_requested):
    log = directory / case["log"]
    with log.open("w", encoding="utf-8") as output:
        with subprocess.Popen(
            ["bash", launcher_path, name],
            cwd=ROOT,
            env=environment,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        ) as launcher:
            case["launcher_pid"] = launcher.pid
            code, interrupted = wait_for_launcher(launcher, stop_requested)
    artifacts = launcher_artifacts(log)
    case.update(
        exit_code=code,
        artifacts=str(artifacts) if artifacts else None,
        status="FAIL",
    )
    prefix = NATIVE_DEPLOYMENTS[case["profile"]] if suite == "native" else f"acceptance-{suite}-"
    if (artifacts is None or artifacts.parent != ROOT / "runs" or artifacts.is_symlink()
            or not artifacts.is_dir() or not artifacts.name.startswith(prefix)):
        case["reason"] = "Launcher did not identify its private deployment directory."
        return False
    try:
        cleanup_timeout = 150 if case["profile"] == "private-engine" else 30
        owner_path = wait_for_owner(artifacts, cleanup_timeout) if code < 0 else artifacts / "owner-exit.json"
        if owner_path is None:
            raise ValueError("Missing owner-exit.json.")
        owner = read_receipt(owner_path, {"worker_exit_code": int, "interrupted": bool})
        case["owner"] = owner
        teardown = read_receipt(
            artifacts / "teardown-status.json", {"run_exit_code": int, "teardown_exit_code": int}
        )
        case["teardown"] = teardown
    except (OSError, ValueError) as error:
        case["reason"] = f"{SUITE_NAMES[suite]} teardown could not be confirmed. {error}"
        return False
    if teardown["teardown_exit_code"] or teardown["run_exit_code"] != owner["worker_exit_code"]:
        case["reason"] = f"{SUITE_NAMES[suite]} teardown did not complete successfully."
        return False
    if code >= 0 and not interrupted and code != owner["worker_exit_code"]:
        case["reason"] = "Launcher and owner disagree about the case exit."
        return False
    deployment_id = evidence_deployment_id(artifacts, case["profile"])
    case["evidence_deployment_id"] = deployment_id
    filenames = [FINGERPRINT_FILENAME, *case["browser_reports"]]
    case["evidence"], case["evidence_errors"] = collect_evidence(artifacts, filenames, deployment_id)
    if interrupted:
        case["status"] = "INTERRUPTED"
    elif code:
        case["reason"] = "Hosted launcher returned a nonzero exit status."
    elif owner["interrupted"]:
        case["reason"] = "The launcher owner interrupted the case."
    elif case["evidence_errors"]:
        case["reason"] = "Required deployment or browser evidence is missing or invalid."
    else:
        case["status"] = "PASS"
    return True


def stage_launcher(directory, suite):
    launcher_dir = directory / "launcher" / suite
    launcher_dir.mkdir(parents=True)
    common = launcher_dir.with_name("common")
    common.mkdir()
    shutil.copyfile(ACCEPTANCE / "common/launcher_owner.py", common / "launcher_owner.py")
    files = ("run.sh", "scenarios.sh")
    if suite == "fleet":
        files += ("simulators.sh",)
    for filename in files:
        shutil.copyfile(ACCEPTANCE / suite / filename, launcher_dir / filename)
    if suite == "native":
        shutil.copyfile(ACCEPTANCE / "common/calibrated-host.sh", common / "calibrated-host.sh")
        for workflow, filename in (("tracking", "run.sh"), ("search", "admin-worker.sh"), ("vision", "admin-worker.sh")):
            destination = launcher_dir.with_name(workflow)
            destination.mkdir()
            shutil.copyfile(ACCEPTANCE / workflow / filename, destination / filename)
    return launcher_dir / "run.sh"


def blocked_reason(profile, environment):
    if profile == "native-tracking" and not environment.get("PUPPYPI_HANDOFF_BOX"):
        return "An inspected Gazebo target box is required. Set PUPPYPI_HANDOFF_BOX."
    if profile in {"native-search", "native-vision"}:
        if not (fixture_dir := environment.get("SCOUT_NATIVE_SEARCH_CASE")):
            return "The completed frozen Search case is required. Set SCOUT_NATIVE_SEARCH_CASE."
        fixture = ROOT / fixture_dir
        required_files = (fixture / "manifest.json", fixture / "references/enrollment.json")
        if any(not path.is_file() or not path.stat().st_size for path in required_files):
            return "SCOUT_NATIVE_SEARCH_CASE must contain a nonempty case manifest and reference enrollment."
    if profile == "memory-key" and not environment.get("OPENAI_API_KEY"):
        return "Worker readiness requires OPENAI_API_KEY."
    if profile == "private-engine":
        tools = ("dockerd-rootless.sh", "rootlesskit")
        missing = [tool for tool in tools if not shutil.which(tool)]
        if missing:
            return "The private Docker Engine needs " + ", ".join(missing) + "."
    if profile == "android":
        return device_blocker(environment)
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=tuple(SUITE_NAMES), default="compose")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help="show the catalog without launching a deployment")
    mode.add_argument("--audit", action="store_true", help="require a verified latest PASS for every selected case")
    parser.add_argument(
        "scenarios",
        metavar="CASE",
        nargs="*",
        help="ordered subset of run.sh --list; default is every catalogued case",
    )
    args = parser.parse_args()
    suite = args.suite
    scope = "Native hosted browser" if suite == "native" else f"{SUITE_NAMES[suite]} browser Compose"
    launcher = ACCEPTANCE / suite / "run.sh"
    if args.list:
        return subprocess.call(["bash", launcher, "--list-with-evidence"], cwd=ROOT)
    if args.audit:
        scenarios = catalog(launcher)
    else:
        (ROOT / "runs").mkdir(exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix="acceptance-matrix-", dir=ROOT / "runs"))
        launcher_path = stage_launcher(directory, suite)
        scenarios = catalog(launcher_path)
    selection = args.scenarios or list(scenarios)
    unknown = set(selection) - scenarios.keys()
    if unknown:
        parser.error("unknown cases: " + ", ".join(sorted(unknown)))
    if len(set(selection)) != len(selection):
        parser.error("select each case at most once")
    if args.audit:
        report = audit_history(ROOT / "runs", scope, {name: scenarios[name] for name in selection})
        print(json.dumps(report, indent=2))
        return int(bool(report["unreadable_matrix_reports"])
                   or report["recorded_passes_verified"] != report["catalog_cases"])

    environment = os.environ.copy()
    environment.setdefault("SCOUT_BUILD_GAZEBO_RUNTIME", "1")
    environment["CUDA_VISIBLE_DEVICES"] = "-1"
    environment["PUPPYPI_ENROLLMENT_DEVICE"] = "cpu"
    cases = scenarios
    report = {
        "scope": scope,
        "source_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "started_at": timestamp(),
        "status": "RUNNING",
        "launcher": str(launcher_path.relative_to(directory)),
        "selected": selection,
        "cases": cases,
    }
    write_report(directory, report)
    print(f"Matrix artifacts: {directory}", flush=True)
    interrupted = False

    def request_stop(*_):
        nonlocal interrupted
        interrupted = True

    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, request_stop)
    for name in selection:
        if interrupted:
            break
        case = cases[name]
        owner_released = True
        if reason := blocked_reason(case["profile"], environment):
            case.update(status="BLOCKED", reason=reason)
        else:
            try:
                with ExitStack() as resources:
                    admitted = True
                    model_case = (suite == "fleet" and case["profile"] != "gazebo") or case["profile"] in {
                        "native-search", "native-tracking", "native-vision",
                    }
                    if model_case:
                        MODEL_CASE_LOCK.parent.mkdir(parents=True, exist_ok=True)
                        lock = resources.enter_context(MODEL_CASE_LOCK.open("a"))
                        case["status"] = "WAITING"
                        write_report(directory, report)
                        admitted = acquire_model_case_slot(lock, lambda: interrupted)
                    if admitted and not interrupted:
                        case.update(status="RUNNING", started_at=timestamp(), log=f"{name}.log")
                        write_report(directory, report)
                        print(f"RUNNING {name}", flush=True)
                        owner_released = run_case(
                            name, suite, directory, launcher_path, environment, case, lambda: interrupted
                        )
                    else:
                        case.update(status="INTERRUPTED", reason="Interrupted before starting the hosted case.")
            except OSError as error:
                case.update(status="FAIL", reason=str(error))
        case["finished_at"] = timestamp()
        write_report(directory, report)
        print(f"{case['status']} {name}", flush=True)
        if not owner_released:
            break

    statuses = {cases[name]["status"] for name in selection}
    if interrupted:
        status, code = "INTERRUPTED", 130
    elif "FAIL" in statuses:
        status, code = "FAIL", 1
    elif "BLOCKED" in statuses:
        status, code = "BLOCKED", 1
    elif statuses == {"PASS"}:
        status, code = "PASS", 0
    else:
        status, code = "FAIL", 1
    report.update(status=status, finished_at=timestamp())
    write_report(directory, report)
    print(f"{status} {directory / 'matrix.json'}", flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
