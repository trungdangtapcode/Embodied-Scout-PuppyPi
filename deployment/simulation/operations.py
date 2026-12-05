"""Persist accepted operations and hold exclusivity through the Compose child."""

import fcntl
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import BinaryIO


class OperationJournalWriteError(RuntimeError):
    """An operation or its outcome could not be persisted."""


class OperationJournal:
    def __init__(self, directory: Path):
        self.directory = directory
        self.path = directory / "simulator-operations.json"

    def acquire(self) -> BinaryIO | None:
        lease = (self.directory / "operation.lock").open("ab")
        try:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            lease.close()
            return None
        except OSError:
            lease.close()
            raise
        return lease

    def load(self) -> dict[str, dict]:
        try:
            records = json.loads(self.path.read_bytes())
        except FileNotFoundError:
            return {}
        if not isinstance(records, dict) or any(
            not isinstance(record, dict)
            or not isinstance(record.get("id"), str)
            or record.get("action") not in ("start", "stop")
            or record.get("state") not in ("running", "succeeded", "failed")
            for record in records.values()
        ):
            raise ValueError("Invalid simulator operation journal.")
        return records

    def save(self, records: dict[str, dict]) -> None:
        try:
            with NamedTemporaryFile(dir=self.directory, prefix=".simulator-operations-", delete=False) as output:
                temporary = Path(output.name)
                try:
                    output.write(json.dumps(records).encode())
                    output.flush()
                    os.fsync(output.fileno())
                    temporary.replace(self.path)
                finally:
                    temporary.unlink(missing_ok=True)
        except OSError as error:
            raise OperationJournalWriteError(
                "Simulator operation journal cannot be written. Restore write access to the Fleet management storage."
            ) from error
