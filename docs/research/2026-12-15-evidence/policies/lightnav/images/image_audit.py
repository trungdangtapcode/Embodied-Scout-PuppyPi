"""Run the pinned LightNav navigation agent on new RGB snapshots."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import torch
import transformers

from context_audit import track_generation
from lightnav.agent import build_agent
from lightnav.serving.protocol import prediction_payload
from lightnav.traj_vocab import diff_from_abs

ROOT = Path("runs/lightnav05-image-generalization")
FRAMES = {
    "anchor": "anchor.png",
    "gazebo-boxes": "gazebo-boxes.jpg",
    "gazebo-offset": "gazebo-offset.jpg",
    "nyu": "nyu.png",
    "sun": "sun.jpg",
}
QUERIES = {
    "reverse": "Move straight backward. Do not turn.",
    "forward": "Move straight forward. Do not turn.",
}


def emit(name, data):
    print(name, json.dumps(data), flush=True)


def main():
    torch.set_num_threads(8)
    torch.set_num_interop_threads(1)
    agent = build_agent(sys.argv[1], task="vlnce", backend="hf", device="cpu",
                        attn_implementation="sdpa")
    bundle = agent.engine.bundle
    parameter = next(bundle.model.parameters())
    assert parameter.device.type == "cpu" and parameter.dtype == torch.bfloat16
    emit("RUNTIME", {
        "torch": torch.__version__, "transformers": transformers.__version__,
        "device": str(parameter.device), "dtype": str(parameter.dtype),
        "threads": torch.get_num_threads(), "task": "vlnce", "embodiment": agent.embodiment,
    })
    trace = {}
    original = track_generation(bundle, trace)
    try:
        for source, filename in FRAMES.items():
            frame = ROOT / "frames" / filename
            with Image.open(frame) as image:
                rgb = np.asarray(image.convert("RGB")).copy()
            for case, query in QUERIES.items():
                trace.clear()
                agent.reset(query, camera="pinhole")
                agent.observe(rgb)
                prediction = agent.predict()
                output = prediction_payload(
                    prediction, seq=1, step=1, frame_size=(rgb.shape[1], rgb.shape[0]),
                    waypoint_dt_s=agent.rvq.prior["dt_s"], axis_bins=bundle.posxy_axis_bins,
                )
                assert query in trace["prompt_text"]
                emit("IMAGE_CASE", {
                    "source": source, "filename": filename,
                    "wire_input_sha256": hashlib.sha256(frame.read_bytes()).hexdigest(),
                    "rgb_sha256": hashlib.sha256(rgb.tobytes()).hexdigest(),
                    "shape": list(rgb.shape), "case": case, "query": query,
                    "trace": trace.copy(), "output": output,
                    "local_step_deltas": diff_from_abs(output["actions"]["actions"]).tolist(),
                })
    finally:
        bundle.model.generate = original
    emit("DONE", {"inference_calls": len(FRAMES)*len(QUERIES)})


if __name__ == "__main__":
    main()
