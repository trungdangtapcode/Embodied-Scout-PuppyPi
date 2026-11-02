"""Resolve authored worlds and require the actual pinned third-party assets."""

import hashlib
import json
from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parents[1]
SCENES = {"diagnostic_room_v1", "furnished_room_v1"}


def verify_assets(root):
    """Fail before Gazebo can silently omit an unavailable visual resource."""
    manifest = json.loads((root / "provenance.json").read_text())
    for item in manifest["files"]:
        path = root / item["path"]
        if not path.is_file():
            raise RuntimeError("Required room asset is missing: " + item["path"])
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise RuntimeError("Required room asset hash mismatch: " + item["path"])


def copy_world(name, destination, root=ROOT):
    if name not in SCENES:
        raise ValueError("Unknown Gazebo scene: " + str(name))
    if name == "furnished_room_v1":
        verify_assets(root / "vendor/room_assets")
        if not (root / "scenes/materials/scripts/floor.material").is_file():
            raise RuntimeError("Required room floor material is missing")
    shutil.copyfile(root / "scenes" / (name + ".world"), destination)
