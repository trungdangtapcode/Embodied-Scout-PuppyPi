"""Exercise the offline checks with real Git rules and frozen experiment inputs."""

import gzip
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from scripts.check_docs import ignored_targets
from scripts.experiments.evidence.room import check_jobs, check_pairs
from scripts.experiments.evidence.verify import ARCHIVE, check_archive, check_index


def test_docs_distinguish_ignored_data_from_tracked_results(tmp_path):
    # A real index is necessary. Ignore patterns alone cannot make the distinction.
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init", "--quiet")
    assert Path(git("rev-parse", "--show-toplevel")) == tmp_path.resolve()
    (tmp_path / "runs").mkdir()
    saved, private = "runs/result.json", "runs/transient log.txt"
    for name in [saved, private]:
        (tmp_path / name).write_text("original\n")
    git("add", "--", saved)
    (tmp_path / ".gitignore").write_text("runs/\n")
    assert ignored_targets(tmp_path, {saved, private}) == {private}
    check_index(tmp_path, {saved})
    with pytest.raises(ValueError, match="transient log.txt"):
        check_index(tmp_path, {saved, private})
    pending = tmp_path / "probe.json"
    pending.write_text("{}\n")
    with pytest.raises(ValueError, match="probe.json"):
        check_index(tmp_path, {saved, pending.name})
    git("add", "--", pending.name)
    check_index(tmp_path, {saved, pending.name})


def test_reject_corrupted_compressed_report(tmp_path):
    original = ARCHIVE / "acceptance"
    manifest = json.loads((original / "manifest.json").read_bytes())
    key = next(k for k in manifest["files"] if k.endswith("result.json.gz"))
    manifest["files"] = {key: manifest["files"][key]}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    archive = tmp_path / key
    archive.parent.mkdir(parents=True)
    shutil.copyfile(original / key, archive)
    check_archive(tmp_path)
    # A well-formed gzip containing a different measurement must also fail.
    with gzip.open(archive, "wb") as stream:
        stream.write(b'{"status": "replaced"}')
    with pytest.raises(ValueError, match="Content mismatch"):
        check_archive(tmp_path)


def test_room_rejects_another_real_jobs_image(tmp_path):
    mission = ARCHIVE / "room/mission"
    shutil.copytree(mission / "forward", tmp_path / "mission/forward")
    (tmp_path / "comparison").mkdir()
    shutil.copyfile(
        ARCHIVE / "room/comparison/replay-original.json",
        tmp_path / "comparison/replay-original.json",
    )
    check_jobs(tmp_path)
    shutil.copyfile(
        mission / "trial1/inputs/02.jpg", tmp_path / "mission/forward/inputs/01.jpg"
    )
    with pytest.raises(ValueError, match="input digest"):
        check_jobs(tmp_path)


def test_history_requires_query_pixels_and_ordered_replies(tmp_path):
    root = tmp_path / "paired"
    shutil.copytree(ARCHIVE / "room/paired", root)
    study = ARCHIVE.parent / "2026-12-15-room-navigation-study/evidence.json"
    model = json.loads(study.read_bytes())["model"]
    check_pairs(root, model)
    frame = next(root.glob("*.jpg"))
    saved = frame.rename(tmp_path / frame.name)
    with pytest.raises(ValueError, match="query image set"):
        check_pairs(root, model)
    saved.rename(frame)

    wire = root / "paired-results.jsonl"
    lines = wire.read_bytes().splitlines(keepends=True)
    lines[0], lines[1] = lines[1], lines[0]
    wire.write_bytes(b"".join(lines))
    with pytest.raises(ValueError, match="order or status"):
        check_pairs(root, model)
