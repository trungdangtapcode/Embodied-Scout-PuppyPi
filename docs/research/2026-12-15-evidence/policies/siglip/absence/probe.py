"""Measure original upstream snapshot predictions for present and absent targets."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / ".upstream/follow-minicpm-robot"
REVISION = "f666593066641d2c0cef06bc17bfb1e954547674"
sys.path.insert(0, str(ROOT))


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def gpu_snapshot():
    output = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=index,uuid,memory.free", "--format=csv,noheader,nounits"],
        text=True,
    )
    return [
        {"index": int(index), "uuid": uuid, "free_mib": int(free)}
        for index, uuid, free in ([value.strip() for value in row.split(",")] for row in output.splitlines())
    ]


def run(record):
    assert subprocess.check_output(["git", "-C", str(SOURCE), "rev-parse", "HEAD"], text=True).strip() == REVISION
    assert not subprocess.check_output(["git", "-C", str(SOURCE), "status", "--porcelain"], text=True).strip()
    selected = max(gpu_snapshot(), key=lambda row: row["free_mib"])
    if selected["free_mib"] < 6500:
        raise RuntimeError("Diagnostic admission requires 6,500 MiB free")
    assets = ROOT / "data/models/manual-waypoints"
    os.environ.pop("MINICPM_ROBOT_TRACK_ROOT", None)
    os.environ.update(
        CUDA_VISIBLE_DEVICES=selected["uuid"],
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        DINOV3_MODEL_PATH=str(assets / "dino"),
        SIGLIP_MODEL_PATH=str(assets / "siglip"),
    )
    manifest = json.loads((assets / "manifest.json").read_text())
    for name, asset in manifest["assets"].items():
        for relative, expected in asset["files"].items():
            if digest(assets / name / relative) != expected["sha256"]:
                raise RuntimeError(f"Checkpoint hash changed: {name}/{relative}")

    import numpy as np
    from PIL import Image
    import torch
    from teach_and_find.waypoints import validate_prediction

    torch.set_num_threads(2)
    torch.set_num_interop_threads(2)
    assert torch.cuda.is_available()
    _, total = torch.cuda.mem_get_info()
    torch.cuda.set_per_process_memory_fraction(5500 * 1024**2 / total)
    entry = SOURCE / "MiniCPM-RobotTrack/realworld/sample/http_minicpm_robot_track_server.py"
    sys.path.insert(0, str(entry.parent))
    spec = importlib.util.spec_from_file_location("original_absent_object_agent", entry)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    args = module.build_parser().parse_args([
        "--device", "cuda:0", "--model_dir", str(assets / "task"), "--overlay-mode", "off",
    ])
    agent = module.MiniCPMRobotTrackRealworldAgent(args)
    vision = agent._ensure_vision_cache()
    assert all(parameter.is_cuda for model in (agent.model, vision.dino, vision.siglip) for parameter in model.parameters())
    assert all(parameter.dtype == torch.float32 for parameter in vision.siglip.parameters())
    record.update(
        source_revision=REVISION,
        entrypoint=str(entry.relative_to(ROOT)),
        entrypoint_sha256=digest(entry),
        manifest_sha256=digest(assets / "manifest.json"),
        gpu_before=selected,
        torch_version=torch.__version__,
        siglip_dtype="torch.float32",
        planner_dtypes=sorted(set(str(p.dtype) for p in agent.model.parameters())),
        annotation_method="manual visual inspection of exact input, gray image is an explicit synthetic diagnostic",
    )
    inputs = [
        ("gazebo_room", ROOT / "runs/2026-11-11-siglip-int8-app/probe-6.jpg", {"apple": False, "dog": False, "person": False}),
        ("uniform_gray_fixture", OUT / "gray-fixture.png", {"apple": False, "dog": False, "person": False}),
        ("public_apple_photo", OUT / "references/apple.jpg", {"apple": True, "dog": False, "person": False}),
        ("public_dog_photo", OUT / "references/dog.jpg", {"apple": False, "dog": True, "person": False}),
        ("upstream_person_with_overlay", ROOT / "runs/2026-11-11-query-dashboard/upstream-sample.jpg", {"apple": False, "dog": False, "person": True}),
    ]
    queries = [
        ("person", "Follow the target person and keep a safe distance.", "person"),
        ("apple", "Follow the apple.", "apple"),
        ("dog", "Follow the dog.", "dog"),
        ("conditional_apple", "If there is no apple in the image, stop. Otherwise follow the apple.", "apple"),
        ("conditional_dog", "If there is no dog in the image, stop. Otherwise follow the dog.", "dog"),
        ("stop", "Stop. Do not move.", None),
    ]
    actual_text = {}
    def query_hook(model, positional, kwargs):
        actual_text["text_ids"] = kwargs["input_ids"].detach().cpu().tolist()
        actual_text["decoded_text"] = agent.tokenizer.decode(kwargs["input_ids"][0], skip_special_tokens=True)
    handle = agent.model.register_forward_pre_hook(query_hook, with_kwargs=True)
    record["inputs"] = {
        key: {"path": str(path.relative_to(ROOT)), "sha256": digest(path), "manually_observed_presence": presence}
        for key, path, presence in inputs
    }
    record["outputs"] = []
    for key, path, presence in inputs:
        rgb = np.asarray(Image.open(path).convert("RGB"))
        for label, query, target in queries:
            agent.reset()
            agent._prompt_token_cache.clear()
            assert len(agent.tokenizer(query)["input_ids"]) <= agent.model.config.max_text_tokens
            prediction = validate_prediction(agent.step(rgb, query), query)
            assert actual_text["decoded_text"].strip() == query
            row = {
                "input": key,
                "query_label": label,
                "query": query,
                "target_present": presence[target] if target else None,
                "prediction": prediction,
                "executed_text": dict(actual_text),
            }
            record["outputs"].append(row)
            (OUT / "result.json").write_text(json.dumps(record, indent=2) + "\n")
            print(json.dumps({"image": key, "query": label, "target_present": row["target_present"], "velocity": prediction["base_velocity"]}), flush=True)
    handle.remove()
    record.update(
        status="PASS",
        peak_allocated_bytes=torch.cuda.max_memory_allocated(),
        peak_reserved_bytes=torch.cuda.max_memory_reserved(),
        gpu_before_exit=gpu_snapshot(),
    )


if __name__ == "__main__":
    record = {"status": "FAIL"}
    try:
        run(record)
    except Exception as error:
        record.update(error_type=type(error).__name__, error=str(error))
        (OUT / "traceback.txt").write_text(traceback.format_exc())
        raise
    finally:
        (OUT / "result.json").write_text(json.dumps(record, indent=2) + "\n")
