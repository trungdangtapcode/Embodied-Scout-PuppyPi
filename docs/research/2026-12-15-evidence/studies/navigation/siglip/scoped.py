"""Test the real VLX-Go runtime with math-only attention scoped to SigLIP."""
import functools
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch.nn.attention import SDPBackend, sdpa_kernel

from vlxgo.attention import configure_torch_inference_backends
from vlxgo.runtime import EngineRuntime


def load_image(root, plan, key):
    path = root / f"{key}.jpg"
    if hashlib.sha256(path.read_bytes()).hexdigest() != plan["inputs"][key]["sha256"]:
        raise ValueError(f"Input JPEG hash mismatch for {key}")
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"))


def main():
    root = Path(sys.argv[1])
    plan = json.loads((root / "plan.json").read_text())
    wanted = ("gazebo-stop", "gazebo-no-person-stop", "person-follow")
    cases = [case for case in plan["cases"] if case["case"] in wanted]
    images = {key: load_image(root, plan, key) for key in ("gazebo", "person")}
    configure_torch_inference_backends()
    runtime = EngineRuntime()
    device = runtime._agent.planner_device
    if device.type != "cuda":
        raise RuntimeError("The requested upstream CUDA engine did not select CUDA")
    encoder = runtime._agent.vision_encoder
    original = encoder.encode_siglip

    @functools.wraps(original)
    def math_siglip(*args, **kwargs):
        with sdpa_kernel(SDPBackend.MATH):
            return original(*args, **kwargs)

    variants = {"default": original, "siglip_math": math_siglip}
    observations = []
    try:
        for profile, encode in variants.items():
            encoder.encode_siglip = encode
            for case in cases:
                warm_id = f"warm-{profile}-{case['case']}"
                runtime.infer(warm_id, images[case["input"]], case["query"])
                runtime.clear_cache(warm_id)
        for index in range(8):
            order = list(variants) if index % 2 == 0 else list(reversed(variants))
            for case in cases:
                for profile in order:
                    encoder.encode_siglip = variants[profile]
                    session = f"{case['case']}-{profile}-{index}"
                    result = runtime.infer(session, images[case["input"]], case["query"])
                    runtime.clear_cache(session)
                    if result["history_length"] != 1:
                        raise RuntimeError("Expected one newly stored observation in the fresh session")
                    observations.append({
                        "profile": profile, "repetition": index, "case": case["case"],
                        "input": case["input"], "query": case["query"], "result": result,
                    })
    finally:
        encoder.encode_siglip = original
    print("VLX_SCOPED_JSON " + json.dumps({
        "torch": torch.__version__, "gpu": torch.cuda.get_device_name(device),
        "device": str(device), "inputs": plan["inputs"], "observations": observations,
    }, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
