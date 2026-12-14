"""Verify portable experiment archives with just the Python standard library."""

from __future__ import annotations

import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from scripts.experiments.evidence.room import check_room


PROJECT = Path(__file__).resolve().parents[3]
ARCHIVE = PROJECT / "docs/research/2026-12-15-evidence"


def file_in(directory: Path, relative: str) -> Path:
    path = directory / relative
    if (
        Path(relative).is_absolute()
        or ".." in Path(relative).parts
        or path.is_symlink()
    ):
        raise ValueError(f"Unsafe evidence path {relative}")
    if not path.resolve().is_relative_to(directory.resolve()) or not path.is_file():
        raise ValueError(f"Missing or external file {path}")
    return path


def check_bytes(
    path: Path, expected: str, size: int, *, compressed: bool = False
) -> None:
    digest = sha256()
    length = 0
    stream = gzip.open(path, "rb") if compressed else path.open("rb")
    with stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
            length += len(block)
            if length > size:
                raise ValueError(f"Size exceeds declared length for {path}")
    if digest.hexdigest() != expected or length != size:
        raise ValueError(f"Content mismatch for {path}")


def check_archive(directory: Path, sources: Path | None = None) -> dict:
    manifest = file_in(directory, "manifest.json")
    doc = json.loads(manifest.read_bytes())
    if doc["schema"] != "puppypi.research.archive.v1" or not doc["files"]:
        raise ValueError(f"Unknown or empty archive {directory}")
    files = doc["files"]
    actual = {
        p.relative_to(directory).as_posix()
        for p in directory.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    extra = actual - set(files) - {"manifest.json", "README.md"}
    if extra:
        raise ValueError(f"Unlisted archive file {directory / min(extra)}")
    for name, item in files.items():
        path = file_in(directory, name)
        check_bytes(path, item["sha256"], item["bytes"])
        if item.get("encoding") not in {None, "gzip"}:
            raise ValueError(f"Unsupported encoding for {path}")
        packed = item.get("encoding") == "gzip"
        decoded = item["decoded_sha256"] if packed else item["sha256"]
        size = item["decoded_bytes"] if packed else item["bytes"]
        if not item.get("changes") and (
            decoded != item["source_sha256"] or size != item["source_bytes"]
        ):
            raise ValueError(f"Unexplained source change for {path}")
        if packed:
            check_bytes(path, decoded, item["decoded_bytes"], compressed=True)
        if sources is not None:
            for raw in [item["source"], *item.get("identical_sources", [])]:
                if not raw.startswith("runs/"):
                    raise ValueError(f"Unexpected source path for {path}")
                check_bytes(
                    file_in(sources, raw), item["source_sha256"], item["source_bytes"]
                )
    return {
        "files": len(files),
        "bytes": sum(item["bytes"] for item in files.values()),
        "documented_changes": sum(bool(item.get("changes")) for item in files.values()),
    }


def check_index(project: Path, expected: set[str]) -> None:
    """An ignored or untracked input can pass local digest checks but vanish in Git."""
    top = subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], cwd=project, text=True
    ).strip()
    if Path(top).resolve() != project.resolve():
        raise ValueError(f"Unexpected repository root for {project}")
    tracked = subprocess.check_output(
        ["git", "ls-files", "--cached", "-z"], cwd=project
    ).decode("utf-8", "surrogateescape")
    missing = expected.difference(tracked.split("\0"))
    if missing:
        raise ValueError(
            f"{len(missing)} files absent from the Git index, including {min(missing)}"
        )


def verify(
    index_root: Path, project: Path, *, sources: bool, tracked: bool = False
) -> dict:
    index = json.loads(file_in(index_root, "index.json").read_bytes())
    if index["schema"] != "puppypi.research.index.v1":
        raise ValueError("Unknown index schema")
    found = {p.parent.name for p in index_root.glob("*/manifest.json")}
    if set(index["groups"]) != found:
        raise ValueError("Archive groups and index differ")
    for name, item in index["references"].items():
        check_bytes(file_in(project, name), item["sha256"], item["bytes"])
    if tracked:
        expected = {
            f.relative_to(project).as_posix()
            for f in index_root.rglob("*")
            if f.is_file() and "__pycache__" not in f.parts
        }
        check_index(project, expected.union(index["references"]))
    if sources:
        for item in json.loads(
            file_in(index_root, "sources/documents.json").read_bytes()
        ):
            check_bytes(
                file_in(project, item["original"]), item["sha256"], item["bytes"]
            )
    result = {}
    for name in index["groups"]:
        root = file_in(index_root, f"{name}/manifest.json").parent
        result[name] = check_archive(root, project if sources else None)
    room = index_root / "room"
    originals = None
    if sources:
        files = json.loads((room / "manifest.json").read_bytes())["files"]
        originals = file_in(project, files["paired/frames.jsonl"]["source"]).parent
    result["room_checks"] = check_room(room, originals)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sources", action="store_true", help="Also compare private local run files"
    )
    parser.add_argument(
        "--check-index",
        action="store_true",
        help="Require Git to track every exported file",
    )
    args = parser.parse_args()
    try:
        result = verify(
            ARCHIVE, PROJECT, sources=args.sources, tracked=args.check_index
        )
        print(json.dumps(result, indent=2))
    except (
        OSError,
        EOFError,
        KeyError,
        TypeError,
        ValueError,
        IndexError,
        subprocess.CalledProcessError,
    ) as exc:
        print(f"Evidence check failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
