"""Compare temporal packing with and without changes in RGB pixels."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
import torch
import transformers

from context_audit import track_generation
from lightnav.agent import build_agent
from lightnav.serving.protocol import prediction_payload
from lightnav.slowfast import slowfast_segments
from lightnav.traj_vocab import diff_from_abs

ROOT = Path("/input")
QUERIES = {
    "reverse": "Move straight backward. Do not turn.",
    "forward": "Move straight forward. Do not turn.",
    "right": "Turn right in place without moving forward or backward.",
}


def emit(prefix, value):
    print(prefix, json.dumps(value), flush=True)


def image_hash(rgb):
    return hashlib.sha256(rgb.tobytes()).hexdigest()


def read_native():
    receipt = json.loads((ROOT / "context-inputs.json").read_text())["gazebo"]
    frames = []
    for row in receipt["frames"]:
        path = ROOT / "gazebo-frames" / row["file"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]
        with Image.open(path) as image:
            frames.append(np.asarray(image.convert("RGB")).copy())
    assert len(frames) == 64
    stamps = [row["stamp_ns"] for row in receipt["frames"]]
    assert all(99_000_000 <= b-a <= 101_000_000 for a, b in zip(stamps, stamps[1:]))
    return frames


def main():
    torch.set_grad_enabled(False)
    frames = read_native()
    final_frame = frames[-1]
    conditions = {
        "single": [final_frame],
        "repeat_2": [final_frame] * 2,
        "repeat_64": [final_frame] * 64,
        "native_64": frames,
    }
    agent = build_agent("/model", task="vlnce", backend="hf", attn_implementation="sdpa")
    bundle = agent.engine.bundle
    parameter = next(bundle.model.parameters())
    assert parameter.is_cuda and parameter.dtype == torch.bfloat16
    emit("RUNTIME", {"device": str(parameter.device), "gpu": torch.cuda.get_device_name(0),
                     "torch": torch.__version__, "transformers": transformers.__version__,
                     "dtype": str(parameter.dtype), "embodiment": agent.embodiment,
                     "task": "vlnce", "camera": "pinhole", "video_fps": bundle.video_fps})
    for condition, series in conditions.items():
        count = len(series)
        fingerprints = [image_hash(image) for image in series]
        emit("INPUT", {"condition": condition, "frames": count, "rgb_fingerprints": fingerprints,
                       "distinct_rgb_frames": len(set(fingerprints)),
                       "slowfast_segments": slowfast_segments(count-1, count, bundle.slowfast_tiers)})
    trace = {}
    generate = track_generation(bundle, trace)
    try:
        for round_index in (1, 2):
            ordered = list(conditions.items())
            if round_index == 2:
                ordered.reverse()
            for case, query in QUERIES.items():
                for condition, series in ordered:
                    trace.clear()
                    agent.reset(query, camera="pinhole")
                    for frame in series:
                        agent.observe(frame)
                    result = agent.predict()
                    assert query in trace["prompt_text"]
                    output = prediction_payload(
                        result, seq=1, step=len(series),
                        frame_size=(final_frame.shape[1], final_frame.shape[0]),
                        waypoint_dt_s=agent.rvq.prior["dt_s"], axis_bins=bundle.posxy_axis_bins,
                    )
                    emit("CASE", {"round": round_index, "query": query, "case": case,
                                  "condition": condition, "frame_count": len(series),
                                  "trace": trace.copy(), "codes": result.codes, "output": output,
                                  "local_step_deltas": diff_from_abs(output["actions"]["actions"]).tolist()})
    finally:
        bundle.model.generate = generate
    emit("DONE", {"inference_calls": 24})


if __name__ == "__main__":
    main()
