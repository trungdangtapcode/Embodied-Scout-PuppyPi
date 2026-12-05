"""Read the receipts written by isolated acceptance launchers."""

import json
from pathlib import Path


def launcher_artifacts(log):
    with log.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if line.startswith("Run artifacts: "):
                return Path(line.removeprefix("Run artifacts: ").strip())
    return None


def read_receipt(path, fields):
    receipt = json.loads(path.read_bytes())
    if not isinstance(receipt, dict) or any(type(receipt.get(key)) is not kind for key, kind in fields.items()):
        raise ValueError(f"Invalid {path.name}.")
    return receipt
