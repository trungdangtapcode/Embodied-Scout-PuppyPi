"""Run the stock Edge example, then capture original predictions on paired inputs."""
import functools
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import sys
import time

import clip
import torch


root = Path(__file__).resolve().parent
work = root / "work"
stock = work / "inference/run_omnivla_edge.py"
source = work / "inference/current_img.jpg"
assert not torch.cuda.is_available()
torch.set_num_threads(4)
clip.load = functools.partial(clip.load, download_root=str(root / "cache"))
sys.path.insert(0, str(stock.parent))
os.chdir(work)
example_pixels = source.read_bytes()
namespace = runpy.run_path(str(stock), run_name="__main__")
shutil.copyfile(work / "inference/1_ex_omnivla_edge.jpg", root / "stock-example.jpg")
agent_type = namespace["Inference"]


class RecordingInference(agent_type):
    def run_forward_pass(self, *args, **kwargs):
        before = time.perf_counter()
        actions, modality = super().run_forward_pass(*args, **kwargs)
        self.model_ms = (time.perf_counter() - before) * 1000
        self.waypoints = actions.detach().cpu().float().tolist()[0]
        self.modality = modality.detach().cpu().tolist()
        return actions, modality


plan = json.loads((root.parent / "plan.json").read_text())
queries = {c["case"]: c["query"] for c in plan["cases"]}
inputs = {
    "official": example_pixels,
    "gazebo": (root.parent / "gazebo.jpg").read_bytes(),
    "person": (root.parent / "person.jpg").read_bytes(),
}
cases = [
    ("official-blue-trash-bin", "official", "blue trash bin"),
    ("official-blue-trash-bin-repeat", "official", "blue trash bin"),
    ("official-absent-apple", "official", "apple"),
    ("gazebo-blue-box", "gazebo", queries["gazebo-blue-box"]),
    ("gazebo-orange-box", "gazebo", queries["gazebo-orange-box"]),
    ("gazebo-apple", "gazebo", "apple"),
    ("gazebo-stop", "gazebo", queries["gazebo-stop"]),
    ("gazebo-no-person-stop", "gazebo", queries["gazebo-no-person-stop"]),
    ("gazebo-backward", "gazebo", queries["gazebo-backward"]),
    ("person-follow", "person", queries["person-follow"]),
]
results = []
try:
    for case, key, query in cases:
        source.write_bytes(inputs[key])
        observer = RecordingInference(
            str(root), query, namespace["goal_utm"], namespace["goal_compass"],
            namespace["goal_image_PIL"],
        )
        speed, turn = observer.run_omnivla()
        rendered = root / "1_ex_omnivla_edge.jpg"
        rendered.replace(root / f"{case}.jpg")
        results.append({
            "case": case, "input": key, "query": query,
            "input_sha256": hashlib.sha256(inputs[key]).hexdigest(),
            "modality": observer.modality,
            "waypoints": observer.waypoints,
            "controller_linear_m_s": float(speed),
            "controller_angular_rad_s": float(turn),
            "forward_pass_ms": observer.model_ms,
        })
finally:
    source.write_bytes(example_pixels)
output = {"device": str(namespace["device"]), "torch": torch.__version__, "cases": results}
(root / "result.json").write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
