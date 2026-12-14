"""Run the actual ReferTrack video example, explicitly on CPU without actuation."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
RUN = Path(__file__).resolve().parent
OUT = RUN / "refertrack"
SOURCE = ROOT / ".upstream/follow-refertrack"
REVISION = "80f8529e182c6a5cb6984d8a6b7d3e8cb1f3a588"


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024**2), b""):h.update(block)
    return h.hexdigest()


def run(record):
    assert subprocess.check_output(["git", "-C", str(SOURCE), "rev-parse", "HEAD"], text=True).strip() == REVISION
    assert not subprocess.check_output(["git", "-C", str(SOURCE), "status", "--porcelain"], text=True).strip()
    assets = [(RUN/"refertrack-hf-manifest.json", ROOT/"data/models/refertrack-qwen3-4b"),
              (RUN/"qwen-manifest.json", ROOT/"data/models/refertrack-qwen3-base")]
    receipts = []
    for meta_path, folder in assets:
        meta = json.loads(meta_path.read_text())
        for entry in meta["siblings"]:
            path = folder / entry["rfilename"]
            if path.is_file():
                digest = sha(path)
                if "lfs" in entry:assert digest == entry["lfs"]["sha256"], str(path)
                assert path.stat().st_size == entry["size"]
                receipts.append({"repository": meta["id"], "revision": meta["sha"], "path": str(path.relative_to(ROOT)), "sha256": digest, "bytes": path.stat().st_size})
    (OUT/"asset-receipts.json").write_text(json.dumps(receipts,indent=2)+"\n")
    os.environ.update(CUDA_VISIBLE_DEVICES="", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_HUB_CACHE=str(OUT/"hf-hub"), DINOV3_MODEL_PATH=str(ROOT/"data/models/manual-waypoints/dino"),
                      YOLO_CONFIG_DIR=str(OUT/"ultralytics-config"), YOLO_AUTOINSTALL="False", TOKENIZERS_PARALLELISM="false")
    os.chdir(OUT)
    sys.path.insert(0,str(SOURCE))
    import torch
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    torch.manual_seed(7)
    assert not torch.cuda.is_available()
    from referTrack.eval.run_eval_refer_video import run_video
    record.update(source_revision=REVISION,device="cpu",scope="Unmodified original video example; no robot/control integration",
                  environment={name: importlib.metadata.version(name) for name in ["torch","transformers","numpy","ultralytics","lap"]})
    result = run_video(
        ckpt_path=str(OUT/"refertrack_qwen3_4b.pt"),
        video_paths={"forward":str(OUT/"inputs/person")},
        instruction="Follow the target person and keep a safe distance.",
        out_dir=str(OUT/"native-person"), max_frames=1, save_frames=True, device=torch.device("cpu"),
    )
    record.update(status="PASS", original_summary=result)


if __name__ == "__main__":
    record={"status":"FAIL"}
    try:run(record)
    except Exception as error:
        record.update(error_type=type(error).__name__,error=str(error))
        (OUT/"native-traceback.txt").write_text(traceback.format_exc())
        raise
    finally:(OUT/"native-result.json").write_text(json.dumps(record,indent=2)+"\n")
