"""Localize reproducibility loss without changing the deployed model."""
import contextlib
import json
from pathlib import Path

import torch
from torch.nn.attention import SDPBackend, sdpa_kernel
from transformers import __version__ as transformers_version

from audit import configure_torch_inference_backends, source_images
from repeat import EncoderAudit, run


def register_siglip_hooks(runtime):
    vision = runtime._agent.vision_encoder.siglip.vision_model
    modules = [
        ("patch_projection", vision.embeddings.patch_embedding),
        ("embedding", vision.embeddings),
        ("first_attention", vision.encoder.layers[0].self_attn),
        ("first_layer", vision.encoder.layers[0]),
    ]
    def record(name):
        def observe(_module, _args, output):
            tensor = output[0] if isinstance(output, (tuple, list)) else output
            runtime.samples[name] = tensor.detach().float().cpu().numpy()
        return observe

    for name, module in modules:
        runtime._hooks.append(module.register_forward_hook(record(name)))


directory = Path(__file__).resolve().parent
plan = json.loads((directory / "plan.json").read_text())
_, rgb = source_images(directory, plan)["gazebo"]
queries = {c["case"]: c["query"] for c in plan["cases"]}
selected = [queries["gazebo-stop"]] * 3 + [queries["gazebo-no-person-stop"]] * 2
configure_torch_inference_backends()
runtime = EncoderAudit()
register_siglip_hooks(runtime)
results = {}
for profile, settings in (
    ("ordinary", contextlib.nullcontext()),
    ("sdpa_math_only", sdpa_kernel(SDPBackend.MATH)),
    ("cudnn_disabled", torch.backends.cudnn.flags(enabled=False)),
):
    with settings:
        results[profile] = run(runtime, selected, rgb, profile)
print("VLX_LOCATE_JSON " + json.dumps({
    "transformers": transformers_version,
    "cudnn": torch.backends.cudnn.version(),
    "results": results,
}, allow_nan=False), flush=True)
