"""Measure a compiled original Cutie pixel encoder on recorded CPU inputs."""

from collections import Counter
import hashlib
import time

from teach_and_find.tracking.models import freeze_pixel_encoder


def encoder_examples(models, clips):
    encoder = models.model.pixel_encoder
    examples = {}
    for name, (_, seed, frames) in clips.items():
        item, image, _ = frames[0]
        captured = []

        def capture(_module, args, outputs):
            captured.append((args[0].detach().clone(), tuple(feature.detach().clone() for feature in outputs)))

        handle = encoder.register_forward_hook(capture)
        try:
            models.reset()
            models.step(image, seed)
        finally:
            handle.remove()
        ((tensor, features),) = captured
        examples[name] = (item, tensor, features)
    return examples


def prepare_encoder(models, clips, variant, graph_path):
    torch = models.torch
    examples = encoder_examples(models, clips)
    tensors = [tensor for _, tensor, _ in examples.values()]
    started = time.perf_counter()
    with torch.inference_mode():
        compiled = freeze_pixel_encoder(torch, models.model.pixel_encoder, tensors[0], checks=tensors[1:])
        if variant == "jit_optimized":
            compiled = torch.jit.optimize_for_inference(compiled)
        preparation_ms = (time.perf_counter() - started) * 1000
        checks = {}
        for name, (item, tensor, reference) in examples.items():
            tested = compiled(tensor)
            features = []
            for actual, expected in zip(tested, reference, strict=True):
                if actual.shape != expected.shape or actual.dtype != expected.dtype or not torch.isfinite(actual).all():
                    raise ValueError(f"Compiled encoder changed the {name} feature contract.")
                features.append({
                    "shape": list(actual.shape),
                    "dtype": str(actual.dtype),
                    "max_absolute_error": (actual - expected).abs().max().item(),
                })
            checks[name] = {"frame_id": item["frame_id"], "image_sha": item["image_sha"],
                            "input_shape": list(tensor.shape), "features": features}
    graph = str(compiled.inlined_graph)
    if graph_path:
        graph_path.write_text(graph + "\n")
    models.model.pixel_encoder = compiled
    return {
        "preparation_ms": preparation_ms,
        "graph_sha256": hashlib.sha256(graph.encode()).hexdigest(),
        "graph_operators": dict(sorted(Counter(node.kind() for node in compiled.inlined_graph.nodes()).items())),
        "checks": checks,
    }
