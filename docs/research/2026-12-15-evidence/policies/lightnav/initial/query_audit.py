"""Exercise the original LightNav agents against retained Scout snapshots."""
import argparse
import functools
import gc
import hashlib
import importlib.metadata
import json
from pathlib import Path

import numpy as np
from PIL import Image
import torch
from lightnav.agent import build_agent
from lightnav.serving.protocol import prediction_payload


def write(mark, value):
    print(mark + " " + json.dumps(value, allow_nan=False), flush=True)


def source_frame(folder, name, info):
    path = folder / (name + (".png" if name == "two-people" else ".jpg"))
    if hashlib.sha256(path.read_bytes()).hexdigest() != info["sha256"]:
        raise ValueError(f"Image bytes do not match source receipt: {name}")
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"), dtype=np.uint8).copy()


def record_generation(bundle, trace):
    model = bundle.model
    original = model.generate

    @functools.wraps(original)
    def observed(*args, **kwargs):
        ids = kwargs["input_ids"][0].detach().cpu().tolist()
        trace["tokenized_prompt_length"] = len(ids)
        trace["prompt_text"] = bundle.tokenizer.decode(ids, skip_special_tokens=True)
        result = original(*args, **kwargs)
        trace["generated_token_ids"] = result[0][len(ids):].detach().cpu().tolist()
        trace["generated_text"] = bundle.tokenizer.decode(
            trace["generated_token_ids"], skip_special_tokens=False
        )
        return result

    model.generate = observed
    return original


def run_task(model_path, task, cases, frames):
    agent = build_agent(model_path, task=task, backend="hf", attn_implementation="sdpa")
    bundle = agent.engine.bundle
    model = bundle.model
    parameter = next(model.parameters())
    if parameter.device.type != "cuda":
        raise RuntimeError(f"Original model loaded on unexpected device: {parameter.device}")
    write("LIGHTNAV_TASK", {
        "task": task, "model_device": str(parameter.device), "model_dtype": str(parameter.dtype),
        "attn": model.config._attn_implementation, "video_fps": bundle.video_fps,
        "rvq_horizon": agent.H, "gpu_name": torch.cuda.get_device_name(parameter.device),
    })
    trace = {}
    original = record_generation(bundle, trace)
    try:
        for index, case in enumerate(cases, start=1):
            trace.clear()
            frame = frames[case["input"]]
            repeats_same_source = case["id"] == "history-stop"
            if repeats_same_source:
                agent.instruction = case["query"]
            else:
                agent.reset(case["query"], camera="pinhole")
            agent.observe(frame)
            result = {
                **case, "frame_rgb_sha256": hashlib.sha256(frame.tobytes()).hexdigest(),
                "input_shape": list(frame.shape), "source_frames_in_session": agent._buffer_len,
                "reused_frozen_frame": repeats_same_source,
                "embodiment": agent.embodiment, "prior": agent.prior,
            }
            try:
                pred = agent.predict()
            except ValueError as exc:
                result.update(status="invalid_output", error=str(exc), trace=trace.copy())
            else:
                if case["query"] not in trace["prompt_text"]:
                    raise ValueError(f"Submitted instruction missing in actual token stream: {case['id']}")
                payload = prediction_payload(
                    pred, seq=index, step=agent._buffer_len, frame_size=(frame.shape[1], frame.shape[0]),
                    waypoint_dt_s=agent.rvq.prior["dt_s"],
                    axis_bins=bundle.posxy_axis_bins,
                )
                result.update(status="predicted", response=payload, trace=trace.copy())
            write("LIGHTNAV_CASE", result)
    finally:
        model.generate = original


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--input-dir", required=True, type=Path)
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required")
    write("LIGHTNAV_ENV", {
        "torch": torch.__version__, "cuda": torch.version.cuda,
        "transformers": importlib.metadata.version("transformers"),
        "lightnav": importlib.metadata.version("lightnav"),
    })
    plan = json.loads((args.input_dir / "audit-plan.json").read_text())
    frames = {name: source_frame(args.input_dir, name, info) for name, info in plan["inputs"].items()}
    for task in ("tracking", "vlnce"):
        run_task(args.model, task, [case for case in plan["cases"] if case["task"] == task], frames)
        gc.collect()
        torch.cuda.empty_cache()
    write("LIGHTNAV_DONE", {"cases": len(plan["cases"])})


if __name__ == "__main__":
    main()
