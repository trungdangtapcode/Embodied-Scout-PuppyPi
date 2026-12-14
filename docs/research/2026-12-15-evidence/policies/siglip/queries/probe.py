"""Compare operator queries with the pinned CPU model on one retained app JPEG."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

OUTPUT = Path(__file__).resolve().parent
ROOT = OUTPUT.parents[1]
sys.path.insert(0, str(ROOT))
from teach_and_find.waypoints import SOURCE_REVISION, validate_prediction

checkout = ROOT / ".upstream/follow-minicpm-robot"
source = checkout / "MiniCPM-RobotTrack"
assert subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip() == SOURCE_REVISION
assert not subprocess.check_output(["git", "-C", str(checkout), "status", "--porcelain"], text=True).strip()
assets = ROOT / "data/models/manual-waypoints"
os.environ.pop("MINICPM_ROBOT_TRACK_ROOT", None)
os.environ.update(
    CUDA_VISIBLE_DEVICES="",
    HF_HUB_OFFLINE="1",
    TRANSFORMERS_OFFLINE="1",
    DINOV3_MODEL_PATH=str(assets / "dino"),
    SIGLIP_MODEL_PATH=str(assets / "siglip"),
)

import numpy as np
from PIL import Image
import torch

assert not torch.cuda.is_available()
torch.set_num_threads(4)
torch.set_num_interop_threads(2)
entry = source / "realworld/sample/http_minicpm_robot_track_server.py"
sys.path.insert(0, str(entry.parent))
spec = importlib.util.spec_from_file_location("pinned_waypoint_query_probe", entry)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
from minicpm_robot_track import vision_cache

assert Path(vision_cache.__file__).is_relative_to(source)
args = module.build_parser().parse_args(
    ["--device", "cpu", "--model_dir", str(assets / "task"), "--overlay-mode", "off"]
)
agent = module.MiniCPMRobotTrackRealworldAgent(args)
vision = agent._ensure_vision_cache()
assert all(
    parameter.device.type == "cpu"
    for model in (agent.model, vision.dino, vision.siglip)
    for parameter in model.parameters()
)
previous = ROOT / "runs/2026-11-11-siglip-int8-app"
image = previous / "probe-6.jpg"
prior = json.loads((previous / "browser-rows.json").read_text())[-1]
digest = hashlib.sha256(image.read_bytes()).hexdigest()
assert digest == prior["source_jpeg_sha256"]
rgb = np.asarray(Image.open(image).convert("RGB"))
queries = [
    ("person", prior["job"]["instruction"]),
    ("cube", "Follow the cube"),
    ("blue", "Follow the blue cube"),
    ("orange", "Follow the orange cube"),
    ("person_repeat", prior["job"]["instruction"]),
]
outputs = []
record = {
    "source_revision": SOURCE_REVISION,
    "vision_source_sha256": hashlib.sha256(Path(vision_cache.__file__).read_bytes()).hexdigest(),
    "manifest_sha256": hashlib.sha256((assets / "manifest.json").read_bytes()).hexdigest(),
    "device": str(agent.device),
    "siglip_dtype": str(next(vision.siglip.parameters()).dtype),
    "input_path": str(image.relative_to(ROOT)),
    "input_sha256": digest,
    "frame_id": prior["job"]["frame_id"],
    "outputs": outputs,
}
for label, instruction in queries:
    agent.reset()
    agent._prompt_token_cache.clear()
    prediction = validate_prediction(agent.step(rgb, instruction), instruction)
    outputs.append({"label": label, **prediction})
    (OUTPUT / "result.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps({"label": label, "v": prediction["base_velocity"], "last": prediction["waypoints"][-1], "ms": prediction["e2e_ms"]}), flush=True)
assert not torch.cuda.is_initialized()
