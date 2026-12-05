"""Fingerprint the actual Scout runtime, source and built browser bundles."""

import argparse
from contextlib import closing
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import re
import sqlite3
import sys


FINGERPRINT_FILENAME = "deployment-fingerprints.json"
FINGERPRINT_SCHEMA_VERSION = 1
SHA256 = re.compile(r"[0-9a-f]{64}")


def is_digest(value):
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def is_digest_map(value):
    return isinstance(value, dict) and bool(value) and all(map(is_digest, value.values()))


def is_bundle_map(bundles):
    if is_digest_map(bundles):
        return any(Path(path).name == "index.html" for path in bundles)
    return isinstance(bundles, dict) and bool(bundles) and all(
        is_digest_map(files) and "index.html" in files for files in bundles.values()
    )


def fingerprint_error(report, deployment_id):
    if deployment_id is None or report.get("deployment_id") != deployment_id:
        return "deployment_mismatch"
    if (type(report.get("schema_version")) is not int
            or report["schema_version"] != FINGERPRINT_SCHEMA_VERSION
            or not is_digest(report.get("launcher"))
            or not is_digest_map(report.get("sources"))
            or not is_bundle_map(report.get("bundles"))):
        return "invalid_deployment_fingerprint"
    return None


def fingerprints(root):
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


def evidence_databases(root):
    databases = {}
    for path in sorted(root.rglob("assistant.sqlite3")):
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            databases[str(path.relative_to(root))] = {
                "journal_mode": db.execute("PRAGMA journal_mode").fetchone()[0],
                "synchronous": db.execute("PRAGMA synchronous").fetchone()[0],
            }
    return databases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-root", type=Path, default=Path("/app"))
    parser.add_argument("--data-dir", type=Path, default=Path("/data"))
    parser.add_argument("--bundle-dir", type=Path, action="append")
    parser.add_argument("--entrypoint", type=Path)
    parser.add_argument("--deployment-id", required=True)
    args = parser.parse_args()
    bundle_dirs = args.bundle_dir or [Path("/opt/scout/ui")]
    bundles = (fingerprints(bundle_dirs[0]) if len(bundle_dirs) == 1 else
               {path.name: fingerprints(path) for path in bundle_dirs})
    entrypoint = args.entrypoint or args.app_root / "scripts/gazebo_session.py"
    sources = fingerprints(args.app_root / "teach_and_find")
    sources.update({f"deployment/simulation/{name}": digest for name, digest in
                    fingerprints(args.app_root / "deployment/simulation").items()})
    print(json.dumps({
        "schema_version": FINGERPRINT_SCHEMA_VERSION,
        "deployment_id": args.deployment_id,
        "python": list(sys.version_info[:3]),
        "sqlite": sqlite3.sqlite_version,
        "evidence_databases": evidence_databases(args.data_dir),
        "packages": {name: version(name) for name in ("fastapi", "uvicorn", "mcap", "psutil")},
        "sources": sources,
        "bundles": bundles,
        "launcher": hashlib.sha256(entrypoint.read_bytes()).hexdigest(),
    }, indent=2))
