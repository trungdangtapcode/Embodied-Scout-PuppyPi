"""Collect deployment evidence and recheck recorded acceptance results."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from android.evidence import installed_walk_error

from .deployment_fingerprints import FINGERPRINT_FILENAME, fingerprint_error
from .launch_receipts import launcher_artifacts, read_receipt


TERMINAL_STATES = {"PASS", "FAIL", "BLOCKED", "INTERRUPTED"}


def evidence_deployment_id(directory, profile):
    if profile != "private-engine":
        return directory.name
    # The daemon wrapper preserves the fingerprint from its inner Scout host.
    try:
        nested = launcher_artifacts(directory / "compose.log")
    except OSError:
        return None
    if (nested is not None and nested.parent == directory.parent
            and nested.name.startswith("acceptance-compose-") and nested != directory):
        return nested.name
    return None


def collect_evidence(directory, filenames, deployment_id):
    evidence, errors = {}, []
    for filename in filenames:
        try:
            data = (directory / filename).read_bytes()
            report = json.loads(data)
        except FileNotFoundError:
            errors.append({"file": filename, "error": "missing"})
        except OSError:
            errors.append({"file": filename, "error": "unreadable"})
        except ValueError:
            errors.append({"file": filename, "error": "invalid_json"})
        else:
            if not isinstance(report, dict) or not report:
                errors.append({"file": filename, "error": "empty_or_nonobject"})
            else:
                evidence[filename] = {"sha256": sha256(data).hexdigest(), "bytes": len(data)}
                if filename == FINGERPRINT_FILENAME:
                    if error := fingerprint_error(report, deployment_id):
                        errors.append({"file": filename, "error": error})
                elif any(report.get(field) for field in ("failure", "firstDivergence", "findings")):
                    errors.append({"file": filename, "error": "reported_failure"})
                elif report.get("diagnostic_only") is True:
                    errors.append({"file": filename, "error": "diagnostic_only"})
                elif filename == "android/result.json":
                    if error := installed_walk_error((directory / filename).parent, report):
                        errors.append({"file": filename, "error": error})
    return evidence, errors


def verify_recorded_pass(runs, case, expected):
    errors = []
    if (case.get("profile") != expected["profile"]
            or case.get("browser_reports") != expected["browser_reports"]):
        errors.append({"error": "catalog_requirements_changed"})
    directory = Path(case.get("artifacts") or "")
    if directory.parent != runs or directory.is_symlink() or not directory.is_dir():
        return [*errors, {"error": "deployment_directory_unavailable"}]

    files = [FINGERPRINT_FILENAME, *expected["browser_reports"]]
    recorded_id = case.get("evidence_deployment_id")
    actual_id = evidence_deployment_id(directory, expected["profile"])
    if recorded_id is None:
        errors.append({"error": "deployment_identity_not_recorded"})
    elif recorded_id != actual_id:
        errors.append({"error": "deployment_identity_mismatch"})
    evidence, collection_errors = collect_evidence(directory, files, actual_id)
    recorded_evidence = case.get("evidence") or {}
    errors.extend(collection_errors)
    for filename, observed in evidence.items():
        if observed != recorded_evidence.get(filename):
            errors.append({"file": filename, "error": "digest_or_size_changed"})

    receipts = {
        "owner": ("owner-exit.json", {"worker_exit_code": 0, "interrupted": False}),
        "teardown": ("teardown-status.json", {"run_exit_code": 0, "teardown_exit_code": 0}),
    }
    for key, (filename, success) in receipts.items():
        try:
            observed = read_receipt(directory / filename, {field: type(value) for field, value in success.items()})
        except (OSError, ValueError):
            errors.append({"file": filename, "error": "receipt_unavailable_or_invalid"})
        else:
            if observed != case.get(key) or any(observed[field] != value for field, value in success.items()):
                errors.append({"file": filename, "error": "receipt_disagrees_with_pass"})
    return errors


def audit_history(runs, scope, catalog):
    runs = runs.resolve()
    latest = {}
    unreadable = []
    for receipt in sorted(runs.glob("acceptance-matrix-*/matrix.json")):
        try:
            report = json.loads(receipt.read_text())
            if not isinstance(report, dict) or not isinstance(report.get("cases"), dict):
                raise ValueError("Invalid matrix report")
        except (OSError, ValueError):
            unreadable.append(str(receipt.relative_to(runs)))
            continue
        if report.get("scope") != scope:
            continue
        for name in catalog.keys() & report["cases"].keys():
            case = report["cases"][name]
            if not isinstance(case, dict) or case.get("status") not in TERMINAL_STATES:
                continue
            finished = case.get("finished_at") or report.get("finished_at") or report.get("started_at") or ""
            key = (finished, receipt.parent.name)
            if name not in latest or key > latest[name][0]:
                latest[name] = key, receipt, case, report.get("source_head")

    cases = {}
    for name, expected in catalog.items():
        if name not in latest:
            cases[name] = {"recorded_status": "UNRUN"}
            continue
        (finished, _), receipt, case, source_head = latest[name]
        result = {
            "recorded_status": case["status"],
            "finished_at": finished,
            "matrix": str(receipt.relative_to(runs.parent)),
            "source_head": source_head,
            "artifacts": case.get("artifacts"),
        }
        if case.get("reason"):
            result["reason"] = case["reason"]
        if case["status"] == "PASS":
            errors = verify_recorded_pass(runs, case, expected)
            result.update(evidence_verified=not errors, evidence_errors=errors)
        cases[name] = result
    return {
        "scope": scope,
        "catalog_cases": len(cases),
        "recorded_statuses": dict(Counter(case["recorded_status"] for case in cases.values())),
        "recorded_passes_verified": sum(case.get("evidence_verified") is True for case in cases.values()),
        "unreadable_matrix_reports": unreadable,
        "cases": cases,
    }
