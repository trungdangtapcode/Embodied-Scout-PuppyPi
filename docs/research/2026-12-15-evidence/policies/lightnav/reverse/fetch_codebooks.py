"""Fetch and verify only the pinned LightNav CPU decoder assets."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

root = Path("runs/lightnav05-reverse-audit/decoder-assets")
metadata = json.loads(Path("runs/lightnav05-gpu-fsXHQN/hf-lightnav05.json").read_text())
base = f"https://huggingface.co/LightOriginsHQ/LightNav-0.5/resolve/{metadata['sha']}"
allowed = ("manifest.json", "codebook_l0.npy", "codebook_l1.npy", "codebook_l2.npy", "jacobian_weights.npy")

def fetch(item):
    relative = item["rfilename"]
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        data = subprocess.check_output(["curl", "-fsSL", "--retry", "2", "--connect-timeout", "6", "--max-time", "25",
                                        f"{base}/{relative}"])
    else:
        data = target.read_bytes()
    assert len(data) == item["size"], relative
    if "lfs" in item:
        assert hashlib.sha256(data).hexdigest() == item["lfs"]["sha256"], relative
    else:
        blob = f"blob {len(data)}\0".encode() + data
        assert hashlib.sha1(blob).hexdigest() == item["blobId"], relative
    target.write_bytes(data)
    return {"path": relative, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}

entries = [x for x in metadata["siblings"] if x["rfilename"] == "eval_config.json" or (
    x["rfilename"].startswith(("action_tokenizer/vlnce/", "action_tokenizer/trackvla/")) and
    Path(x["rfilename"]).name in allowed)]
assert len(entries) == 11
with ThreadPoolExecutor(max_workers=4) as pool:
    verified = list(pool.map(fetch, entries))
(root / "receipt.json").write_text(json.dumps(verified, indent=2) + "\n")
print(f"Verified {len(verified)} pinned decoder assets")
