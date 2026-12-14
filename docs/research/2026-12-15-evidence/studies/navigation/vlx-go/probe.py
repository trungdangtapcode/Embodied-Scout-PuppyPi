"""Original VLX-Go snapshot/history/HTTP diagnostics; outputs never actuate motion."""
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
MODE = sys.argv[1] if len(sys.argv) > 1 else "cuda"
assert MODE in {"cpu", "cuda"}
SCENARIO = sys.argv[2] if len(sys.argv) > 2 else "full"
assert SCENARIO in {"full", "http-only"}
OUT = Path(__file__).resolve().parent / (MODE if SCENARIO == "full" else MODE + "-http")
OUT.mkdir(exist_ok=True)
SOURCE = ROOT / ".upstream/follow-vlx-go"
ASSETS = ROOT / "data/models/vlx-go-1.0"
REVISION = "1818ba22e2c8e472653b60fa57eaea9bd14743c5"
MODEL_REVISION = "c4a5b311200a0ceafb7b2061e8ae33705ab0bce7"


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def run(record):
    assert subprocess.check_output(["git", "-C", str(SOURCE), "rev-parse", "HEAD"], text=True).strip() == REVISION
    assert not subprocess.check_output(["git", "-C", str(SOURCE), "status", "--porcelain"], text=True).strip()
    remote = json.loads((ROOT / "runs/2026-11-07-small-followers/vlx-manifest.json").read_text())
    assert remote["sha"] == MODEL_REVISION
    receipts = []
    for entry in remote["siblings"]:
        path = ASSETS / entry["rfilename"]
        assert path.is_file(), f"Incomplete snapshot: {path}"
        digest = sha(path)
        assert path.stat().st_size == entry["size"], str(path)
        if "lfs" in entry:
            assert digest == entry["lfs"]["sha256"], str(path)
        receipts.append({"path": str(path.relative_to(ROOT)), "bytes": path.stat().st_size, "sha256": digest})
    for relative in ["LICENSE", "vlxgo/agent.py", "vlxgo/runtime.py", "vlxgo/vision.py", "vlxgo/attention.py", "deployment/engine_server.py"]:
        receipts.append({"path": str((SOURCE / relative).relative_to(ROOT)), "sha256": sha(SOURCE / relative)})
    (OUT / "source-receipts.json").write_text(json.dumps({"source_revision": REVISION, "model_revision": MODEL_REVISION, "files": receipts}, indent=2) + "\n")
    available = [line.split(", ") for line in subprocess.check_output(
        ["nvidia-smi", "--query-gpu=uuid,memory.free", "--format=csv,noheader,nounits"], text=True
    ).strip().splitlines()]
    selected = max(available, key=lambda row: int(row[1]))
    record.update(requested_device=MODE, gpu_admission=selected)
    if MODE == "cuda":
        assert int(selected[1]) >= 6500, "Insufficient diagnostic GPU admission budget"
    vision_assets = ROOT / "data/models/manual-waypoints"
    vision_manifest = json.loads((vision_assets / "manifest.json").read_text())
    for name in ["dino", "siglip"]:
        for relative, expected in vision_manifest["assets"][name]["files"].items():
            assert sha(vision_assets / name / relative) == expected["sha256"]
    device = "cuda:0" if MODE == "cuda" else "cpu"
    os.environ.update(CUDA_VISIBLE_DEVICES=selected[0] if MODE == "cuda" else "", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_LOCAL_FILES_ONLY="1",
                      HF_MODEL_REVISION=MODEL_REVISION, VLXGO_DEVICE=device, VLXGO_ATTN_IMPL="sdpa", VLXGO_ATTN_STRICT="1",
                      DINOV3_MODEL_PATH=str(vision_assets / "dino"), SIGLIP_MODEL_PATH=str(vision_assets / "siglip"))
    sys.path.insert(0, str(SOURCE))
    import numpy as np
    from PIL import Image
    import torch
    from safetensors import safe_open
    from vlxgo.agent import VlxgoAgent
    from vlxgo.runtime import EngineRuntime

    assert np.__version__ == "1.26.4"
    assert importlib.metadata.version("transformers") == "4.57.3"
    torch.set_num_threads(2)
    torch.set_num_interop_threads(2)
    torch.manual_seed(7)
    if MODE == "cuda":
        torch.cuda.set_per_process_memory_fraction(5500 * 1024**2 / torch.cuda.get_device_properties(0).total_memory)
    record.update(source_revision=REVISION, model_revision=MODEL_REVISION, gpu_admission=selected,
                  environment={name: importlib.metadata.version(name) for name in ["torch", "torchvision", "numpy", "transformers", "safetensors", "fastapi"]},
                  scope="Original VLX-Go inference only; no model output reaches robot controls")
    agent = VlxgoAgent(str(ASSETS), device=device)
    runtime = EngineRuntime(agent=agent)
    record["weight_audit"] = {}
    for name, model, checkpoint in [
        ("planner", agent.planner_model, ASSETS / "model.safetensors"),
        ("dino", agent.vision_encoder.dino, vision_assets / "dino/model.safetensors"),
        ("siglip", agent.vision_encoder.siglip, vision_assets / "siglip/model.safetensors"),
    ]:
        assert all(p.device.type == MODE for p in model.parameters())
        state = model.state_dict()
        rows = []
        with safe_open(checkpoint, framework="pt", device="cpu") as source:
            keys = set(source.keys())
            for key, value in state.items():
                assert key in keys, f"Loaded tensor missing from checkpoint: {name}/{key}"
                actual, expected = value.detach().cpu(), source.get_tensor(key)
                row = {"key": key, "dtype": str(value.dtype), "shape": list(value.shape),
                       "exact_after_dtype_cast": torch.equal(actual, expected.to(actual.dtype)), "finite": bool(torch.isfinite(actual).all())}
                rows.append(row)
                del actual, expected
        record["weight_audit"][name] = {"tensors": rows, "unused_checkpoint_keys": sorted(keys - state.keys()),
                                        "training_modules": [key for key, child in model.named_modules() if child.training]}
        assert all(row["exact_after_dtype_cast"] and row["finite"] for row in rows), f"Checkpoint mismatch: {name}"
        assert not record["weight_audit"][name]["training_modules"], f"Training/dropout remains active: {name}"
        print(json.dumps({"weight_audit": name, "tensors": len(rows), "exact": True}), flush=True)

    observed = {}
    def model_input(_model, args, kwargs):
        observed.update(instructions=args[4], coarse_shape=list(args[0].shape), fine_shape=list(args[2].shape),
                        valid_history_slots=int(kwargs["history_valid_mask"].sum().item()))
    def text_input(_module, args):
        observed["actual_text_ids"] = args[0].detach().cpu().tolist()
        observed["actual_decoded_text"] = agent.planner_model.tokenizer.decode(args[0][0], skip_special_tokens=True)
    handles = [agent.planner_model.register_forward_pre_hook(model_input, with_kwargs=True),
               agent.planner_model.llm.get_input_embeddings().register_forward_pre_hook(text_input)]
    baseline = json.loads((ROOT / "runs/2026-11-12-absent-object-probe/result.json").read_text())
    record["outputs"] = []
    def save():
        (OUT / "result.json").write_text(json.dumps(record, indent=2) + "\n")
    def infer(key, path, query, phase, reset=True):
        if reset:
            runtime.clear_cache("diagnostic")
        rgb = np.asarray(Image.open(path).convert("RGB"))
        answer = runtime.infer("diagnostic", rgb, query)
        assert observed["instructions"] == [query]
        assert observed["actual_decoded_text"].strip() == query
        row = {"phase": phase, "input": key, "query": query, "jpeg_sha256": sha(path),
               "pixel_sha256": hashlib.sha256(rgb.tobytes()).hexdigest(), "model_input": dict(observed), "prediction": answer}
        record["outputs"].append(row)
        save()
        print(json.dumps({"phase": phase, "image": key, "query": query, "action": answer["action"], "history": observed["valid_history_slots"]}), flush=True)
        return answer
    matrix_rows = baseline["outputs"] if SCENARIO == "full" else baseline["outputs"][:1]
    for row in matrix_rows:
        key = row["input"]
        source = baseline["inputs"][key]
        path = ROOT / source["path"]
        assert sha(path) == source["sha256"]
        infer(key, path, row["query"], "paired_matrix")
    person_query = "Follow the target person and keep a safe distance."
    for key in (["gazebo_room", "upstream_person_with_overlay"] if SCENARIO == "full" else []):
        for _ in range(2):
            infer(key, ROOT / baseline["inputs"][key]["path"], person_query, "repeat")
    runtime.clear_cache("diagnostic")
    for index in (range(1, 7) if SCENARIO == "full" else []):
        infer(f"archived_frame_{index}", ROOT / f"runs/2026-11-11-siglip-int8-app/probe-{index}.jpg", person_query, "ordered_history", reset=False)
    # Exercise the author's HTTP route through ASGI without opening a public listener.
    entry = SOURCE / "deployment/engine_server.py"
    spec = importlib.util.spec_from_file_location("original_vlxgo_http", entry)
    server = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = server
    spec.loader.exec_module(server)
    from fastapi.testclient import TestClient
    import base64
    runtime.clear_cache("diagnostic")
    path = ROOT / baseline["inputs"]["gazebo_room"]["path"]
    with TestClient(server.create_app(runtime)) as client:
        health = client.get("/engine/v1/health/ping")
        assert health.status_code == 200 and health.json()["is_alive"] is True
        response = client.post("/engine/act", json={"id": "diagnostic", "image": base64.b64encode(path.read_bytes()).decode(), "instruction": person_query})
        assert response.status_code == 200, response.text
        answer = response.json()
        direct = next(row["prediction"] for row in record["outputs"] if row["input"] == "gazebo_room" and row["query"] == person_query)
        diff = float(np.max(np.abs(np.asarray(answer["waypoints"]) - np.asarray(direct["waypoints"]))))
        assert diff == 0, "Original route/runtime trajectory mismatch"
        cleared = client.post("/engine/clear_cache", json={"id": "diagnostic"})
        assert cleared.status_code == 200 and cleared.json()["cleared"] is True
        record["original_http_asgi"] = {"result": answer, "max_abs_trajectory_difference": diff, "health": health.json(), "cache_clear": cleared.json()}
    for handle in handles:
        handle.remove()
    record.update(status="PASS", peak_allocated_bytes=torch.cuda.max_memory_allocated() if MODE == "cuda" else None,
                  peak_reserved_bytes=torch.cuda.max_memory_reserved() if MODE == "cuda" else None,
                  tf32_enabled=torch.backends.cuda.matmul.allow_tf32, float32_matmul_precision=torch.get_float32_matmul_precision())
    save()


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
