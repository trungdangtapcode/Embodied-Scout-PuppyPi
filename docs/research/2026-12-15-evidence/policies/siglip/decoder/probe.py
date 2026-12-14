"""Instrument genuine upstream inference to diagnose precision and input handling."""
from __future__ import annotations

import argparse
import hashlib
import html
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / ".upstream/follow-minicpm-robot"
REVISION = "f666593066641d2c0cef06bc17bfb1e954547674"
sys.path.insert(0, str(ROOT))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def snapshot():
    text = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=index,uuid,memory.free,utilization.gpu", "--format=csv,noheader,nounits"],
        text=True,
    )
    rows = []
    for line in text.splitlines():
        index, uuid, free, utilization = [part.strip() for part in line.split(",")]
        rows.append({"index": int(index), "uuid": uuid, "free_mib": int(free), "utilization": int(utilization)})
    return rows


def run(mode, record):
    from teach_and_find.waypoints import validate_prediction

    assert subprocess.check_output(["git", "-C", str(SOURCE), "rev-parse", "HEAD"], text=True).strip() == REVISION
    assert not subprocess.check_output(["git", "-C", str(SOURCE), "status", "--porcelain"], text=True).strip()
    selected = max(snapshot(), key=lambda row: row["free_mib"])
    if selected["free_mib"] < 6500:
        raise RuntimeError("Diagnostic requires at least 6,500 MiB free on one CUDA device")
    os.environ["CUDA_VISIBLE_DEVICES"] = selected["uuid"]
    assets = ROOT / "data/models/manual-waypoints"
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        DINOV3_MODEL_PATH=str(assets / "dino"),
        SIGLIP_MODEL_PATH=str(assets / "siglip"),
    )
    if mode == "int8":
        previous = ROOT / "runs/2026-11-11-siglip-int8"
        os.environ["MINICPM_ROBOT_TRACK_ROOT"] = str(previous)
        sys.path.insert(0, str(previous / "python"))
    else:
        os.environ.pop("MINICPM_ROBOT_TRACK_ROOT", None)

    import numpy as np
    from PIL import Image
    import torch
    import transformers

    torch.set_num_threads(2)
    torch.set_num_interop_threads(2)
    assert torch.cuda.is_available()
    _, total = torch.cuda.mem_get_info()
    torch.cuda.set_per_process_memory_fraction((5500 * 1024**2) / total)
    record.update(source_revision=REVISION, gpu_before=selected,
                  torch_version=torch.__version__, transformers_version=transformers.__version__,
                  allocator_budget_mib=5500,
                  checkpoint_manifest_sha256=sha((assets / "manifest.json").read_bytes()))
    manifest = json.loads((assets / "manifest.json").read_text())
    for name, metadata in manifest["assets"].items():
        for relative, evidence in metadata["files"].items():
            if sha((assets / name / relative).read_bytes()) != evidence["sha256"]:
                raise RuntimeError(f"Checkpoint hash mismatch: {name}/{relative}")

    example = SOURCE / "MiniCPM-RobotTrack/realworld/sample/http_minicpm_robot_track_server.py"
    sys.path.insert(0, str(example.parent))
    spec = importlib.util.spec_from_file_location("original_agent_audit", example)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    args = module.build_parser().parse_args([
        "--device", "cuda:0", "--model_dir", str(assets / "task"), "--overlay-mode", "off",
    ])
    if mode == "canonical":
        from minicpm_robot_track.evaluation.policy import MiniCPMRobotTrackPolicy
        owner = MiniCPMRobotTrackPolicy(assets / "task", torch.device("cuda:0"))
        model, tokenizer, vision = owner.model, owner.tokenizer, owner.encoder
    else:
        owner = module.MiniCPMRobotTrackRealworldAgent(args)
        model, tokenizer, vision = owner.model, owner.tokenizer, owner._ensure_vision_cache()
        module.agent, module.server_args = owner, args
    assert all(parameter.is_cuda for network in (model, vision.dino, vision.siglip) for parameter in network.parameters())
    record["model_parameter_dtypes"] = {}
    for name, network in [("planner", model), ("dino", vision.dino), ("siglip", vision.siglip)]:
        record["model_parameter_dtypes"][name] = sorted(set(str(p.dtype) for p in network.parameters()))
    vision_file = sys.modules[vision.__class__.__module__].__file__
    record.update(vision_source=str(Path(vision_file).relative_to(ROOT)), vision_source_sha256=sha(Path(vision_file).read_bytes()))
    if mode == "int8":
        import bitsandbytes as bnb
        layers = [layer for layer in vision.siglip.modules() if isinstance(layer, bnb.nn.Linear8bitLt)]
        assert len(layers) == 162 and all(layer.weight.dtype == torch.int8 for layer in layers)
        record["siglip_int8_layers"] = len(layers)

    latest = {}
    current = {"key": ""}
    feature_inputs = {}
    def tensor_bytes(tensor):
        value = tensor.detach().contiguous().cpu()
        return value.view(torch.uint8).numpy().tobytes()

    def image_hook(_module, positional, kwargs):
        pixels = kwargs["pixel_values"]
        latest["siglip_pixel_sha256"] = sha(tensor_bytes(pixels))
        latest["siglip_pixel_shape"] = list(pixels.shape)
        latest["siglip_input_keys"] = sorted(kwargs)
    def feature_hook(_module, _args, result):
        values = result.last_hidden_state.detach()
        latest["siglip_feature_sha256"] = sha(tensor_bytes(values))
        latest["siglip_feature_finite"] = bool(torch.isfinite(values).all())
        latest["siglip_feature_rms"] = float(values.float().square().mean().sqrt())
    def policy_input(_module, positional, kwargs):
        latest["text_ids"] = kwargs["input_ids"].detach().cpu().tolist()
        latest["decoded_text"] = tokenizer.decode(kwargs["input_ids"][0], skip_special_tokens=True)
        coarse, fine = kwargs["coarse_tokens"], kwargs["fine_tokens"]
        latest["coarse_feature_sha256"] = sha(tensor_bytes(coarse))
        latest["fine_feature_sha256"] = sha(tensor_bytes(fine))
        latest["fused_features_finite"] = bool(torch.isfinite(coarse).all() and torch.isfinite(fine).all())
        key = current["key"]
        if key not in feature_inputs:
            feature_inputs[key] = {name: value.detach().cpu() for name, value in kwargs.items() if isinstance(value, torch.Tensor)}
    def policy_output(_module, _args, result):
        latest["trajectory"] = result.trajectories.detach().float().cpu().tolist()[0]

    handles = [
        vision.siglip.register_forward_pre_hook(image_hook, with_kwargs=True),
        vision.siglip.register_forward_hook(feature_hook),
        model.register_forward_pre_hook(policy_input, with_kwargs=True),
        model.register_forward_hook(policy_output),
    ]
    source_inputs = {
        "gazebo_no_person": ROOT / "runs/2026-11-11-siglip-int8-app/probe-6.jpg",
        "author_sim_person_with_overlay": ROOT / "runs/2026-11-11-query-dashboard/upstream-sample.jpg",
    }
    queries = [
        "Follow the target person and keep a safe distance.",
        "Follow the cube",
        "Follow the blue cube",
        "Follow the orange cube",
        "Follow the person wearing a red sports bra and dark blue shorts.",
        "Stop. Do not move.",
    ]
    record["inputs"] = {
        key: {"path": str(path.relative_to(ROOT)), "jpeg_sha256": sha(path.read_bytes())}
        for key, path in source_inputs.items()
    }
    record["outputs"] = []
    def save():
        (OUT / f"{mode}-result.json").write_text(json.dumps(record, indent=2) + "\n")
    for key, path in source_inputs.items():
        rgb = np.asarray(Image.open(path).convert("RGB"))
        for index, query in enumerate(queries):
            current["key"] = key
            latest.clear()
            owner.reset()
            if hasattr(owner, "_prompt_token_cache"):
                owner._prompt_token_cache.clear()
            started = time.perf_counter()
            if mode == "canonical":
                velocity = owner.act(rgb, query)
                prediction = {"waypoints": latest["trajectory"], "base_velocity": velocity, "instruction": query}
            else:
                prediction = validate_prediction(owner.step(rgb, query), query)
            torch.cuda.synchronize()
            assert latest["siglip_feature_finite"] and latest["fused_features_finite"]
            assert latest["decoded_text"].strip() == query
            row = {"input": key, "query": query, "prediction": prediction, "diagnostics": dict(latest),
                   "instrumented_wall_ms": (time.perf_counter() - started) * 1000}
            record["outputs"].append(row)
            save()
            print(json.dumps({"mode": mode, "input": key, "query": query, "velocity": prediction["base_velocity"]}), flush=True)

    # Original Flask route on the same exact RGB/query, with a reset snapshot.
    if mode in ("original", "int8"):
        key = "gazebo_no_person"
        current["key"] = key
        query = queries[0]
        baseline = record["outputs"][0]["prediction"]["waypoints"]
        response = module.app.test_client().post("/eval_dual", data={
            "json": json.dumps({"instruction": query, "reset": True, "client_control_mode": "shadow_no_actuation"}),
            "image": (io.BytesIO(source_inputs[key].read_bytes()), "frame.jpg"),
        })
        assert response.status_code == 200, response.get_data(as_text=True)
        response_value = validate_prediction(response.get_json(), query)
        route_difference = float(np.max(np.abs(np.asarray(response_value["waypoints"]) - np.asarray(baseline))))
        record["original_route_comparison"] = {"status": response.status_code, "max_abs_waypoint_difference": route_difference,
                                               "output": response_value}

    # Original stateful path replay. Actual archived frames, source order retained.
    temporal = []
    owner.reset()
    query = queries[0]
    for number in range(1, 7):
        path = ROOT / f"runs/2026-11-11-siglip-int8-app/probe-{number}.jpg"
        current["key"] = "history_replay"
        rgb = np.asarray(Image.open(path).convert("RGB"))
        latest.clear()
        if mode == "canonical":
            velocity = owner.act(rgb, query)
            prediction = {"waypoints": latest["trajectory"], "base_velocity": velocity}
        else:
            prediction = validate_prediction(owner.step(rgb, query), query)
        temporal.append({"archived_frame": number, "jpeg_sha256": sha(path.read_bytes()), "prediction": prediction})
    record["original_history_replay"] = temporal

    # Compare genuine model-card prediction to the agent on identical visual tokens.
    for handle in handles:
        handle.remove()
    if mode in ("original", "int8"):
        card = (assets / "task/README.md").read_text()
        code = html.unescape(re.search(r'<pre><code class="language-python">(.*?)</code></pre>', card, re.S).group(1))
        scope = {"__name__": "original_modelcard_audit"}
        exec(compile(code, str(assets / "task/README.md"), "exec"), scope)
        instance = scope["MiniCPMRobotTrackInference"].__new__(scope["MiniCPMRobotTrackInference"])
        instance.model, instance.tokenizer, instance.device = model, tokenizer, torch.device("cuda:0")
        inputs = feature_inputs["gazebo_no_person"]
        predicted = instance.predict(queries[0], inputs["coarse_tokens"], inputs["coarse_time_indices"],
                                     inputs["fine_tokens"], inputs["fine_time_indices"]).tolist()[0]
        baseline = record["outputs"][0]["prediction"]["waypoints"]
        record["model_card_paired_max_abs_difference"] = float(np.max(np.abs(np.asarray(predicted) - np.asarray(baseline))))
    torch.save(feature_inputs, OUT / f"{mode}-input-tensors.pt")
    record.update(status="PASS", allocator_peak_bytes=torch.cuda.max_memory_allocated(),
                  allocator_reserved_peak_bytes=torch.cuda.max_memory_reserved(), gpu_before_exit=snapshot())
    save()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["original", "int8", "canonical"])
    args = parser.parse_args()
    record = {"mode": args.mode, "status": "FAIL"}
    try:
        run(args.mode, record)
    except Exception as error:
        record.update(error_type=type(error).__name__, error=str(error))
        (OUT / f"{args.mode}-traceback.txt").write_text(traceback.format_exc())
        (OUT / f"{args.mode}-result.json").write_text(json.dumps(record, indent=2) + "\n")
        raise


if __name__ == "__main__":
    main()
