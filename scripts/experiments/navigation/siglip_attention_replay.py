"""Replay one real VLX-Go SigLIP attention call across explicit PyTorch backends."""

import argparse
import hashlib
import json
import warnings
from collections.abc import Callable
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import torch
import torch.nn.functional as F
from PIL import Image
from torch.nn.attention import SDPBackend, sdpa_kernel
from torch.profiler import ProfilerActivity, profile

from vlxgo.attention import configure_torch_inference_backends
from vlxgo.vision import VisionCacheConfig, VisionFeatureCacher


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tensor_digest(tensor: torch.Tensor) -> str:
    return digest(tensor.detach().contiguous().cpu().view(torch.uint8).numpy().tobytes())


def describe(value):
    if torch.is_tensor(value):
        return {
            "shape": list(value.shape),
            "stride": list(value.stride()),
            "dtype": str(value.dtype),
            "sha256": tensor_digest(value),
        }
    return value


def capture_first_attention(encoder, image, sdpa: Callable) -> tuple[tuple, dict]:
    calls: list[tuple[tuple, dict]] = []

    def observe(*args, **kwargs):
        if not calls:
            calls.append((args, kwargs))
        return sdpa(*args, **kwargs)

    with patch.object(F, "scaled_dot_product_attention", observe), torch.inference_mode():
        encoder.encode_siglip([image], out_hw=(24, 24))
    if not calls:
        raise RuntimeError("The upstream SigLIP encoder did not call PyTorch SDPA")
    return calls[0]


def replay(sdpa, call, backend, repetitions):
    args, kwargs = call
    context = nullcontext() if backend is None else sdpa_kernel(backend)
    with context, warnings.catch_warnings(record=True) as log, torch.inference_mode():
        warnings.simplefilter("always")
        try:
            with profile(activities=[ProfilerActivity.CPU]) as trace:
                first = sdpa(*args, **kwargs)
        except RuntimeError as exc:
            return {"error": str(exc), "warnings": [str(entry.message) for entry in log]}, None
        hashes = [tensor_digest(first)]
        repeat_delta = 0.0
        if not torch.isfinite(first).all().item():
            raise RuntimeError("SDPA returned a non-finite reference result")
        for _ in range(repetitions - 1):
            received = sdpa(*args, **kwargs)
            if not torch.isfinite(received).all().item():
                raise RuntimeError("SDPA repeat returned non-finite results")
            hashes.append(tensor_digest(received))
            repeat_delta = max(repeat_delta, (received.float() - first.float()).abs().max().item())
        return {
            "aten_attention_operators": sorted({
                event.key for event in trace.key_averages()
                if event.key.startswith("aten::") and "scaled_dot_product" in event.key
            }),
            "hashes": hashes,
            "maximum_repeat_delta": repeat_delta,
            "warnings": sorted({str(entry.message) for entry in log}),
        }, first


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--image-sha256", required=True)
    parser.add_argument("--dino", required=True, type=Path)
    parser.add_argument("--siglip", required=True, type=Path)
    parser.add_argument("--device", required=True, choices=("cpu", "cuda:0"))
    parser.add_argument("--repetitions", type=int, default=8)
    args = parser.parse_args()
    if args.repetitions < 2:
        parser.error("at least two repetitions are required")
    if not args.dino.is_dir() or not args.siglip.is_dir():
        parser.error("both encoder paths must be local model directories")
    if digest(args.image.read_bytes()) != args.image_sha256:
        parser.error("input image hash mismatch")
    device = torch.device(args.device)
    if device.type == "cuda" and not torch.cuda.is_available():
        parser.error("requested CUDA device is unavailable")
    configure_torch_inference_backends()
    encoder = VisionFeatureCacher(VisionCacheConfig(
        dino_model_name=str(args.dino.resolve()),
        siglip_model_name=str(args.siglip.resolve()),
        device=str(device),
        local_files_only=True,
    ))
    with Image.open(args.image) as source:
        image = source.convert("RGB")
    sdpa = F.scaled_dot_product_attention
    call = capture_first_attention(encoder, image, sdpa)
    ablations = [("automatic", None), ("math", SDPBackend.MATH)]
    if device.type == "cuda":
        ablations.extend([
            ("flash", SDPBackend.FLASH_ATTENTION),
            ("efficient", SDPBackend.EFFICIENT_ATTENTION),
            ("cudnn", SDPBackend.CUDNN_ATTENTION),
        ])
    records, outputs = {}, {}
    for name, backend in ablations:
        record, output = replay(sdpa, call, backend, args.repetitions)
        records[name] = record
        if output is not None:
            outputs[name] = output
    if "automatic" not in outputs or "math" not in outputs:
        raise RuntimeError(f"Default or reference replay failed: {records}")
    for name, output in outputs.items():
        records[name]["maximum_delta_from_math"] = (
            output.float() - outputs["math"].float()
        ).abs().max().item()
    print("SIGLIP_SDPA_REPLAY " + json.dumps({
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
        "cudnn": torch.backends.cudnn.version(),
        "device": str(device),
        "gpu": torch.cuda.get_device_name(device) if device.type == "cuda" else None,
        "image_sha256": args.image_sha256,
        "attention_implementation": encoder.siglip.config._attn_implementation,
        "args": [describe(value) for value in call[0]],
        "kwargs": {key: describe(value) for key, value in call[1].items()},
        "profiles": records,
    }, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
