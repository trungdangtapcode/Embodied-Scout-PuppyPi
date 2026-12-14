"""Prepare pinned original ReferTrack paths; no algorithm or upstream edits."""
import hashlib
import json
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "refertrack"
OUT.mkdir(exist_ok=True)
checkpoint = ROOT / "data/models/refertrack-qwen3-4b"
base = ROOT / "data/models/refertrack-qwen3-base"
assert (checkpoint / "refertrack_qwen3_4b.pt").is_file()
assert (base / "model.safetensors.index.json").is_file()
config = json.loads((checkpoint / "model_config.json").read_text())
original_config = dict(config)
config["llm_name"] = str(base)
(OUT / "model_config.json").write_text(json.dumps(config, indent=2) + "\n")
for name, target in [("refertrack_qwen3_4b.pt", checkpoint / "refertrack_qwen3_4b.pt"),
                     ("yolo11x.pt", ROOT / "data/models/refertrack-yolo11x.pt")]:
    link = OUT / name
    assert target.is_file()
    if not link.exists():link.symlink_to(target)
vision = ROOT / "data/models/manual-waypoints"
manifest = json.loads((vision / "manifest.json").read_text())
revision = manifest["assets"]["siglip"]["revision"]
cache = OUT / "hf-hub/models--google--siglip-so400m-patch14-384"
snapshot = cache / "snapshots" / revision
snapshot.mkdir(parents=True, exist_ok=True)
(cache / "refs").mkdir(exist_ok=True)
(cache / "refs/main").write_text(revision)
for relative in manifest["assets"]["siglip"]["files"]:
    link = snapshot / relative
    link.parent.mkdir(parents=True, exist_ok=True)
    if not link.exists():link.symlink_to(vision / "siglip" / relative)
source_paths = {
    "person": ROOT / "runs/2026-11-11-query-dashboard/upstream-sample.jpg",
    "room": ROOT / "runs/2026-11-11-siglip-int8-app/probe-6.jpg",
    "gray": ROOT / "runs/2026-11-12-absent-object-probe/gray-fixture.png",
    "apple": ROOT / "runs/2026-11-12-absent-object-probe/references/apple.jpg",
    "dog": ROOT / "runs/2026-11-12-absent-object-probe/references/dog.jpg",
}
for label, source in source_paths.items():
    folder = OUT / "inputs" / label
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / ("frame" + source.suffix)
    if not target.exists():target.symlink_to(source)
receipt = {"configuration_change": {"key": "llm_name", "original": original_config["llm_name"], "runtime": config["llm_name"],
                                    "reason": "Original supported filesystem model path; no model, inference, scale, or decision change."},
           "siglip_cache_revision": revision,
           "input_hashes": {label: hashlib.sha256(path.read_bytes()).hexdigest() for label,path in source_paths.items()}}
(OUT / "preparation-receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(OUT)
