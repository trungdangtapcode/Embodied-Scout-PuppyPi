"""Compare rollback and WAL on a real Docker bind mount and the host worker runtime."""

import argparse
from contextlib import closing, contextmanager
import json
from pathlib import Path
import select
import signal
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

from teach_and_find.storage import EvidenceStore


CONTAINER_READER = """
import json
import sqlite3
import sys

db = sqlite3.connect("/evidence/assistant.sqlite3")
try:
    db.execute("BEGIN")
    print(json.dumps({
        "sqlite": sqlite3.sqlite_version,
        "mode": db.execute("PRAGMA journal_mode").fetchone()[0],
        "value_before": db.execute("SELECT value FROM probe").fetchone()[0],
    }), flush=True)
    sys.stdin.readline()
    print(json.dumps({"value_after": db.execute("SELECT value FROM probe").fetchone()[0]}), flush=True)
finally:
    db.close()
"""

HOST_CRASH_WRITER = """
import sqlite3
import sys

db = sqlite3.connect(sys.argv[1])
db.execute("INSERT INTO probe VALUES ('committed')")
db.commit()
db.execute("INSERT INTO probe VALUES ('uncommitted')")
print("write-pending", flush=True)
sys.stdin.readline()
"""


@contextmanager
def snapshot_in_container(image, directory):
    name = f"scout-evidence-probe-{uuid4().hex[:12]}"
    command = [
        "docker", "run", "--rm", "-i", "--network", "none", "--name", name,
        "--mount", f"type=bind,source={directory},target=/evidence",
        "--entrypoint", "python", image, "-u", "-c", CONTAINER_READER,
    ]
    with subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            if not select.select([process.stdout], [], [], 20)[0]:
                raise RuntimeError("Container reader did not acquire its snapshot.")
            line = process.stdout.readline()
            if not line:
                _, error = process.communicate(timeout=10)
                raise RuntimeError(f"Container reader exited before the snapshot. {error}")
            snapshot = json.loads(line)
            yield snapshot
            output, error = process.communicate(input="\n", timeout=15)
            if process.returncode:
                raise RuntimeError(f"Container reader failed: {error}")
            snapshot.update(json.loads(output))
        finally:
            if process.poll() is None:
                subprocess.run(
                    ["docker", "rm", "-f", name], stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, check=False, timeout=15,
                )
                process.communicate(timeout=15)


def write_while_snapshot_open(store):
    store.db.execute("PRAGMA busy_timeout=100")
    start = time.monotonic()
    try:
        with store.db:
            store.db.execute("UPDATE probe SET value='published'")
        error = None
    except sqlite3.OperationalError as fault:
        error = fault.sqlite_errorname
    return {"error": error, "elapsed_ms": (time.monotonic() - start) * 1000}


def experiment(image, directory, mode):
    with EvidenceStore(directory) as owner:
        if mode == "wal":
            owner.enable_wal_for_local_store()
        with owner.db:
            owner.db.execute("CREATE TABLE probe (value TEXT NOT NULL)")
            owner.db.execute("INSERT INTO probe VALUES ('initial')")
        with snapshot_in_container(image, directory) as snapshot:
            with EvidenceStore(directory) as writer:
                write = write_while_snapshot_open(writer)
                durability = writer.db.execute("PRAGMA synchronous").fetchone()[0]

            # A different connection must observe the committed state while the
            # container still holds its original transaction.
            with EvidenceStore(directory) as reader:
                seen = reader.db.execute("SELECT value FROM probe").fetchone()[0]
                with closing(sqlite3.connect(":memory:")) as backup:
                    reader.db.backup(backup)
                    backed_up = backup.execute("SELECT value FROM probe").fetchone()[0]
                    integrity = backup.execute("PRAGMA integrity_check").fetchone()[0]

        owner.db.execute("BEGIN IMMEDIATE")
        try:
            with EvidenceStore(directory) as other_writer:
                other_writer.db.execute("PRAGMA busy_timeout=100")
                try:
                    other_writer.db.execute("BEGIN IMMEDIATE")
                except sqlite3.OperationalError as error:
                    second_writer = error.sqlite_errorname
                else:
                    second_writer = None
        finally:
            owner.db.rollback()
        return {
            "journal_mode": mode,
            "worker_sqlite": sqlite3.sqlite_version,
            "container_snapshot": snapshot,
            "write": write,
            "live_readback": seen,
            "online_backup_value": backed_up,
            "online_backup_integrity": integrity,
            "synchronous": durability,
            "second_writer": second_writer,
        }


def recover_after_writer_exit(directory):
    with EvidenceStore(directory) as store:
        store.enable_wal_for_local_store()
        with store.db:
            store.db.execute("CREATE TABLE probe (value TEXT NOT NULL)")
    db_path = directory / "assistant.sqlite3"
    with subprocess.Popen(
        [sys.executable, "-u", "-c", HOST_CRASH_WRITER, str(db_path)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
    ) as writer:
        try:
            if not select.select([writer.stdout], [], [], 10)[0]:
                raise RuntimeError("The host writer did not reach the open transaction.")
            assert writer.stdout.readline().strip() == "write-pending"
            assert writer.poll() is None
        finally:
            if writer.poll() is None:
                writer.kill()
            exit_code = writer.wait(timeout=10)
    wal_bytes = db_path.with_suffix(".sqlite3-wal").stat().st_size
    with EvidenceStore(directory) as recovered:
        values = [row[0] for row in recovered.db.execute("SELECT value FROM probe")]
        integrity = recovered.db.execute("PRAGMA integrity_check").fetchone()[0]
    assert wal_bytes > 0 and exit_code == -signal.SIGKILL
    assert values == ["committed"] and integrity == "ok"
    return {"writer_exit": exit_code, "wal_bytes": wal_bytes, "recovered_values": values,
            "integrity": integrity}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="scout-sqlite-probe-") as scratch:
        root = Path(scratch)
        cases = [experiment(args.image, root / mode, mode) for mode in ("delete", "wal")]
        cases[1]["recovery"] = recover_after_writer_exit(root / "crash")
    print(json.dumps(cases, indent=2))
    for case in cases:
        normal = case["journal_mode"] == "wal"
        snapshot = case["container_snapshot"]
        assert snapshot["mode"] == case["journal_mode"]
        assert snapshot["value_before"] == snapshot["value_after"] == "initial"
        assert case["write"]["error"] == (None if normal else "SQLITE_BUSY")
        assert case["live_readback"] == case["online_backup_value"] == ("published" if normal else "initial")
        assert case["online_backup_integrity"] == "ok"
        assert case["second_writer"] == "SQLITE_BUSY"
        assert case["synchronous"] == 2


if __name__ == "__main__":
    main()
