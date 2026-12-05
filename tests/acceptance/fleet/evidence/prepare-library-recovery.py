"""Copy a stopped Fleet registration store into a disposable Library journey."""

from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
import sys


def prepare(report_path: Path, deployment: Path) -> None:
    report = json.loads(report_path.read_bytes())
    source = Path(report["fleet_artifacts"]).resolve(strict=True)
    runs = deployment.parent
    if (source.parent != runs or not source.name.startswith("acceptance-fleet-") or source == deployment
            or report["sigkill_phase"] != "registration" or report["exit_code"] != -9
            or report["teardown"]["teardown_exit_code"] != 0 or any(report["remaining"].values())
            or report.get("after_harness_rescue")):
        raise ValueError("Recovery requires a qualified, automatically stopped test Fleet.")

    checkpoint = report["registration"]
    hashes = checkpoint["hashes"]
    if len(hashes) != 3 or report["saved_bravo"]["digests"] != {digest: digest for digest in hashes}:
        raise ValueError("Source run did not verify all preserved registration assets.")

    evidence = source / "evidence"
    if evidence.is_symlink() or any(path.is_symlink() for path in evidence.rglob("*")):
        raise ValueError("Recovery evidence must stay inside the stopped test store.")
    copy = deployment / "evidence"
    shutil.copytree(evidence, copy, dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.lock", "*.sock"))
    database = copy / "bravo" / "assistant.sqlite3"
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        reference = checkpoint["reference"]
        name, = db.execute("SELECT name FROM objects WHERE id = ? AND archived_at IS NULL", (reference,)).fetchone()
        for digest in hashes:
            payload, = db.execute("SELECT payload FROM enrollment_blobs WHERE sha = ?", (digest,)).fetchone()
            if sha256(payload).hexdigest() != digest:
                raise ValueError("Recovered registration asset did not match its source digest.")

    receipt = {"source_report": str(report_path), "source_deployment": str(source), "reference": reference,
               "name": name, "frame": checkpoint["frame"], "hashes": hashes}
    (deployment / "library-recovery-input.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve(strict=True))
