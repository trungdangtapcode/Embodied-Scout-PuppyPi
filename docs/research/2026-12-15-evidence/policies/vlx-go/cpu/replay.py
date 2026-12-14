"""Run exact stored Scout frames through the original VLX-Go CPU runtime."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch
import transformers
from PIL import Image
from torch.nn.attention import SDPBackend, sdpa_kernel

from vlxgo.runtime import EngineRuntime


root = Path(sys.argv[1])
plan = json.loads((root / "plan.json").read_text())
frames = {}
for key, info in plan["inputs"].items():
    path = root / f"{key}.jpg"
    if hashlib.sha256(path.read_bytes()).hexdigest() != info["sha256"]:
        raise ValueError(f"JPEG hash mismatch: {key}")
    with Image.open(path) as image:
        frames[key] = np.asarray(image.convert("RGB"))

runtime = EngineRuntime()
planner = runtime._agent.planner_model
if runtime._agent.planner_device.type != "cpu" or torch.cuda.is_available():
    raise RuntimeError("Expected CPU-only runtime")
trace = {}


def record_model_input(_module, args, kwargs):
    trace["instruction"] = args[4]
    trace["valid_history_slots"] = int(kwargs["history_valid_mask"].sum().item())


def record_text(_module, args):
    trace["token_ids"] = args[0].detach().cpu().tolist()
    trace["decoded_text"] = planner.tokenizer.batch_decode(trace["token_ids"], skip_special_tokens=True)


def record_model_output(_module, _args, output):
    trace["output_waypoints"] = output.detach().float().cpu().tolist()[0]


hooks = [
    planner.register_forward_pre_hook(record_model_input, with_kwargs=True),
    planner.llm.get_input_embeddings().register_forward_pre_hook(record_text),
    planner.register_forward_hook(record_model_output),
]
with sdpa_kernel(SDPBackend.MATH):
    results = []
    for case in plan["cases"]:
        name, query = case["case"], case["query"]
        session = "history" if name.startswith("history-") else name
        rgb = frames[case["input"]]
        trace = {}
        result = runtime.infer(session, rgb, query)
        if trace["instruction"] != [query] or trace["decoded_text"][0].strip() != query:
            raise ValueError(f"Unexpected text at planner for {name}")
        if trace["output_waypoints"] != result["waypoints"]:
            raise ValueError(f"Waypoint output changed in conversion for {name}")
        results.append({
            "case": name, "input": case["input"], "query": query,
            "rgb_sha256": hashlib.sha256(rgb.tobytes()).hexdigest(),
            "trace": trace, "result": result,
        })
        print(name, result["action"], flush=True)
for handle in hooks:
    handle.remove()
(root / "cpu.json").write_text(json.dumps({
    "torch": torch.__version__,
    "transformers": transformers.__version__,
    "device": str(runtime._agent.planner_device),
    "sdpa": "math",
    "llm_parameters_by_dtype": {
        str(dtype): sum(p.numel() for p in planner.llm.parameters() if p.dtype == dtype)
        for dtype in {p.dtype for p in planner.llm.parameters()}
    },
    "inputs": plan["inputs"],
    "cases": results,
}, indent=2, allow_nan=False) + "\n")
