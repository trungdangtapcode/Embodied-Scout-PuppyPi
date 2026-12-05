"""Fill only the disposable Scout tmpfs and preserve its recording database."""

import errno
import json
import os
from pathlib import Path
import sqlite3
import sys


DATA = Path("/data")
FILLER = DATA / ".acceptance-storage-filler"
LIMIT = 32 * 1024 * 1024


def space():
    stat = os.statvfs(DATA)
    return stat.f_blocks * stat.f_frsize, stat.f_bavail * stat.f_frsize


def verify_mount():
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        left, right = line.split(" - ", 1)
        if left.split()[4] == str(DATA) and right.split()[0] == "tmpfs":
            if space()[0] == LIMIT:
                return
    raise RuntimeError("The private 32 MiB Scout tmpfs was not mounted.")


def fill():
    capacity, available = space()
    with FILLER.open("xb", buffering=0) as target:
        chunk = bytes(65536)
        try:
            while target.tell() < capacity:
                if not target.write(chunk):
                    raise RuntimeError("The filler write made no progress.")
        except OSError as error:
            if error.errno != errno.ENOSPC or space()[1]:
                raise
            return {"capacity": capacity, "before": available, "after": space()[1],
                    "filler_bytes": target.tell(), "error": errno.errorcode[error.errno]}
    raise RuntimeError("The private mount did not report ENOSPC.")


def snapshot():
    path = DATA / "console-recordings.sqlite3"
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as source:
        with sqlite3.connect("/tmp/recording-storage-after.sqlite3") as saved:
            source.backup(saved)
            return {"integrity": saved.execute("PRAGMA quick_check").fetchone()[0],
                    "sessions": saved.execute("SELECT id, status FROM sessions ORDER BY started_at").fetchall()}


def main():
    verify_mount()
    action = sys.argv[1]
    if action == "fill":
        result = fill()
    elif action == "release":
        FILLER.unlink(missing_ok=True)
        result = {"available": space()[1]}
    elif action == "snapshot":
        result = snapshot()
    else:
        raise ValueError(f"Unknown recording storage probe action: {action}")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
