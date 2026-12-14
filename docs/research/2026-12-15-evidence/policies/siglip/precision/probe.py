"""Run the pinned MiniCPM example with one experimental SigLIP loader change."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
import traceback

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
from teach_and_find.waypoints import validate_prediction


def sha256(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
        return digest.hexdigest()


def gpu_snapshot():
    rows = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=index,uuid,memory.free", "--format=csv,noheader,nounits"],
        text=True,
    ).splitlines()
    return [
        {"index": int(index), "uuid": uuid, "free_mib": int(free)}
        for index, uuid, free in ([part.strip() for part in row.split(",")] for row in rows)
    ]


def run(mode, result):
    source = ROOT / ".upstream/follow-minicpm-robot"
    revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    if revision != "f666593066641d2c0cef06bc17bfb1e954547674":
        raise RuntimeError("Unexpected OpenBMB source revision")
    model_dir = ROOT / "data/models/manual-waypoints"
    checkpoint_manifest = model_dir / "manifest.json"
    result.update(source_revision=revision, manifest_sha256=sha256(checkpoint_manifest))
    cuda = mode == "int8-cuda"
    if cuda:
        gpu = max(gpu_snapshot(), key=lambda item: item["free_mib"])
        if gpu["free_mib"] < 2600:
            raise RuntimeError("Insufficient free memory for this diagnostic allocation")
        os.environ["CUDA_VISIBLE_DEVICES"] = gpu["uuid"]
        result["gpu_before"] = gpu
        os.environ["MINICPM_ROBOT_TRACK_ROOT"] = str(OUT)
        sys.path.insert(0, str(OUT / "python"))
    else:
        os.environ["CUDA_VISIBLE_DEVICES"] = ""
        os.environ.pop("MINICPM_ROBOT_TRACK_ROOT", None)
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        DINOV3_MODEL_PATH=str(model_dir / "dino"),
        SIGLIP_MODEL_PATH=str(model_dir / "siglip"),
    )

    import numpy as np
    from PIL import Image
    import torch
    import transformers

    torch.set_num_threads(2 if cuda else 4)
    torch.set_num_interop_threads(2)
    result.update(torch_version=torch.__version__, transformers_version=transformers.__version__)
    if cuda:
        free, total = torch.cuda.mem_get_info(0)
        budget = min((gpu["free_mib"] - 128) * 1024**2, total)
        torch.cuda.set_per_process_memory_fraction(budget / total, 0)
        result.update(free_after_cuda_init_bytes=free, allocator_budget_bytes=budget)

    example = source / "MiniCPM-RobotTrack/realworld/sample/http_minicpm_robot_track_server.py"
    sys.path.insert(0, str(example.parent))
    spec = importlib.util.spec_from_file_location("original_minicpm_quant_probe", example)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    import minicpm_robot_track.vision_cache as vision_cache

    result["vision_source"] = str(Path(vision_cache.__file__).relative_to(ROOT))
    result["vision_source_sha256"] = sha256(Path(vision_cache.__file__))
    if cuda and not Path(vision_cache.__file__).is_relative_to(OUT):
        raise RuntimeError("Expected the reviewable experiment loader patch")
    args = module.build_parser().parse_args([
        "--device", "cuda:0" if cuda else "cpu",
        "--model_dir", str(model_dir / "task"),
        "--overlay-mode", "off",
    ])
    result["stage"] = "planner_load"
    agent = module.MiniCPMRobotTrackRealworldAgent(args)
    expected_device = "cuda" if cuda else "cpu"
    if agent.device.type != expected_device:
        raise RuntimeError("Unexpected planner device")
    result["stage"] = "vision_load"
    vision = agent._ensure_vision_cache()
    if cuda:
        import bitsandbytes as bnb

        layers = [layer for layer in vision.siglip.modules() if isinstance(layer, bnb.nn.Linear8bitLt)]
        if not layers or not all(layer.weight.dtype == torch.int8 and layer.weight.is_cuda for layer in layers):
            raise RuntimeError("SigLIP INT8 CUDA weights were not materialized")
        if next(vision.siglip.vision_model.head.parameters()).dtype != torch.float32:
            raise RuntimeError("Unexpected SigLIP pooling head precision")
        result.update(
            bitsandbytes_version=bnb.__version__,
            bitsandbytes_source=str(Path(bnb.__file__).relative_to(ROOT)),
            siglip_int8_layers=len(layers),
            siglip_int8_weight_bytes=sum(layer.weight.numel() * layer.weight.element_size() for layer in layers),
            allocator_peak_load_bytes=torch.cuda.max_memory_allocated(),
            gpu_after_load=gpu_snapshot()[gpu["index"]],
        )
    for name, model in [("planner", agent.model), ("dino", vision.dino), ("siglip", vision.siglip)]:
        dtypes = {}
        for weight in model.parameters():
            if weight.device.type != expected_device:
                raise RuntimeError(f"Unexpected {name} parameter placement: {weight.device}")
            dtype = str(weight.dtype)
            dtypes[dtype] = dtypes.get(dtype, 0) + weight.numel() * weight.element_size()
        result[f"{name}_parameter_bytes"] = dtypes

    old_run = ROOT / "runs/2026-11-11-query-dashboard"
    instruction = json.loads((old_run / "upstream-input-receipt.json").read_text())["instruction"]
    inputs = {
        "upstream": old_run / "upstream-sample.jpg",
        "gazebo": ROOT / "docs/research/2026-11-03-furnished-gazebo/camera.jpg",
    }
    result["stage"] = "inference"
    result["inputs"] = {}
    for key, path in inputs.items():
        rgb = np.asarray(Image.open(path).convert("RGB"))
        result["inputs"][key] = {
            "path": str(path.relative_to(ROOT)), "sha256": sha256(path),
            "instruction": instruction, "rgb_shape": list(rgb.shape),
        }
        timings = []
        for sample in range(13 if cuda else 1):
            agent.reset()
            output = validate_prediction(agent.step(rgb, instruction), instruction)
            if sample == 0:
                (OUT / f"{mode}-{key}-output.json").write_text(json.dumps(output, indent=2) + "\n")
            else:
                timings.append(output["e2e_ms"])
        if timings:
            result["inputs"][key].update(
                warm_step_ms=timings, warm_median_ms=statistics.median(timings),
                warm_max_ms=max(timings),
            )
    result.update(status="PASS", stage="complete")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["int8-cuda", "original-cpu"])
    args = parser.parse_args()
    result = {"mode": args.mode, "pid": os.getpid(), "status": "FAIL", "stage": "setup"}
    started = time.monotonic()
    try:
        run(args.mode, result)
    except Exception as exc:
        result.update(error_type=type(exc).__name__, error=str(exc))
        (OUT / f"{args.mode}-traceback.txt").write_text(traceback.format_exc())
        raise
    finally:
        torch = sys.modules.get("torch")
        if torch and torch.cuda.is_initialized():
            result.update(
                allocator_peak_bytes=torch.cuda.max_memory_allocated(),
                allocator_peak_reserved_bytes=torch.cuda.max_memory_reserved(),
                gpu_before_exit=gpu_snapshot(),
            )
        result["wall_s"] = time.monotonic() - started
        (OUT / f"{args.mode}-result.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
