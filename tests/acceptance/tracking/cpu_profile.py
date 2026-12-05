"""Measure the pinned CPU Cutie adapter on immutable hosted-run evidence."""

import argparse
from contextlib import ExitStack, nullcontext
from dataclasses import replace
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import statistics
import time
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image

from teach_and_find.config import Settings
from teach_and_find.tracking.models import TrackingModels, interleave_mask_probabilities
from cpu_allocation import process_task_affinity
from encoder_experiment import prepare_encoder
from operator_profile import CpuOperatorTrace


def recorded_png(directory, digest):
    if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
        raise ValueError("Invalid evidence digest.")
    payload = (directory / f"{digest}.png").read_bytes()
    if hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError("Stored PNG digest mismatch.")
    return payload


def decode_source(root, digest):
    payload = recorded_png(root / "images", digest)
    source = cv2.imdecode(np.frombuffer(payload, dtype=np.uint8), cv2.IMREAD_COLOR)
    if source is None:
        raise ValueError("Cannot decode the stored Cutie input.")
    return source


def decode_mask(root, digest):
    payload = recorded_png(root / "tracking-masks", digest)
    return (np.asarray(Image.open(io.BytesIO(payload))) > 0).astype(np.uint8)


def clip(root, session, observations):
    anchor = session["anchor"]
    sequence = [item["sequence"] for item in observations]
    if len(sequence) < 3 or sequence[0] != 0 or sorted(set(sequence)) != sequence:
        raise ValueError("Expected the original seed and ordered post-seed observations.")
    if observations[0]["image_sha"] != anchor["image_sha"]:
        raise ValueError("The seed observation must use the approved source image.")
    camera_session = anchor["provenance"]["session_id"]
    if any(
        item["source"] != "actual_original_cutie_inference"
        or item["provenance"]["session_id"] != camera_session
        for item in observations
    ):
        raise ValueError("Every frame must come from the original recorded Cutie run.")
    preview = session["preview"]
    seed_digest = preview["candidates"][preview["selected"]]["mask_sha"]
    seed = decode_mask(root, seed_digest)
    frames = [
        (item, decode_source(root, item["image_sha"]), decode_mask(root, item["mask_sha"]))
        for item in observations
    ]
    return seed_digest, seed, frames


def interleaved_mask_input(processor):
    original = processor.output_prob_to_mask

    def output_prob_to_mask(probabilities):
        # Keep the original (class, height, width) axes and values. Only
        # make adjacent classes contiguous before the upstream reduction.
        return original(interleave_mask_probabilities(probabilities))

    return patch.object(processor, "output_prob_to_mask", output_prob_to_mask)


def replay(models, seed, frames, trace=None, *, mask_input_layout, difference_dir=None):
    models.reset()
    samples = []
    with ExitStack() as stack:
        if mask_input_layout == "interleaved":
            stack.enter_context(interleaved_mask_input(models.processor))
        if trace:
            stack.enter_context(trace.record(models))
        for item, image, recorded_mask in frames:
            before = resource.getrusage(resource.RUSAGE_SELF)
            with trace.frame(item) if trace else nullcontext():
                mask, elapsed = models.step(image, seed if item["sequence"] == 0 else None)
            after = resource.getrusage(resource.RUSAGE_SELF)
            sample = {
                "sequence": item["sequence"],
                "frame_id": item["frame_id"],
                "image_sha": item["image_sha"],
                "mask_sha": item["mask_sha"],
                "phase": item["stream_phase_at_claim"],
                "step_ms": elapsed * 1000,
                "voluntary_context_switches": after.ru_nvcsw - before.ru_nvcsw,
                "involuntary_context_switches": after.ru_nivcsw - before.ru_nivcsw,
                "mask_changed_pixels": int(np.count_nonzero(mask != recorded_mask)),
            }
            if sample["mask_changed_pixels"] and difference_dir is not None:
                difference_dir.mkdir(parents=True, exist_ok=True)
                filename = difference_dir / f"sequence-{item['sequence']:06d}.png"
                Image.fromarray(mask * 255).save(filename)
                sample["replayed_mask"] = str(filename)
            samples.append(sample)
    return samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-run", type=Path, required=True)
    parser.add_argument("--native-prefix-frames", type=int, help="Replay this many native observations from the original seed.")
    parser.add_argument("--fleet-run", type=Path, required=True)
    parser.add_argument("--threads", type=int, required=True)
    parser.add_argument("--repeats", type=int, default=4)
    parser.add_argument("--conv2d-layout", choices=("recorded", "channels_last"),
                        default="recorded")
    parser.add_argument("--mask-input-layout", choices=("recorded", "interleaved"),
                        default="recorded")
    parser.add_argument("--operator-profile-dir", type=Path)
    parser.add_argument("--pixel-encoder", choices=("eager", "jit_frozen", "jit_optimized"),
                        default="eager")
    parser.add_argument("--encoder-graph", type=Path)
    parser.add_argument("--mask-differences-dir", type=Path)
    args = parser.parse_args()
    if min(args.threads, args.repeats) < 1:
        parser.error("Thread and repeat counts must be positive.")
    if args.operator_profile_dir:
        args.operator_profile_dir.mkdir(parents=True)
    native = json.loads((args.native_run / "browser/result.json").read_text())
    native_frames = native["observations"]
    if args.native_prefix_frames is not None:
        if not 3 <= args.native_prefix_frames <= len(native_frames):
            parser.error("The native prefix must include the seed and at least two available observations.")
        native_frames = native_frames[:args.native_prefix_frames]
    fleet = json.loads((args.fleet_run / "workload-isolation.json").read_text())
    bravo = fleet["stages"][-1]["terminal"]
    clips = {
        "native": clip(args.native_run / "store", native["final"], native_frames),
        "fleet": clip(args.fleet_run / "evidence/bravo", bravo, bravo["observations"]),
    }
    cfg = replace(Settings().tracking, device="cpu", threads=args.threads, cpu_layout="recorded", cpu_encoder="eager")
    initial_cpus = sorted(os.sched_getaffinity(0))
    loading = time.monotonic()
    models = TrackingModels(cfg)
    load_ms = (time.monotonic() - loading) * 1000
    torch = models.torch
    convolutions = [
        layer for layer in models.model.modules()
        if isinstance(layer, (torch.nn.Conv2d, torch.nn.ConvTranspose2d))
    ]
    original_strides = [layer.weight.stride() for layer in convolutions]
    if args.conv2d_layout == "channels_last":
        originals = [layer.weight.detach().clone() for layer in convolutions]
        torch.nn.utils.convert_conv2d_weight_memory_format(models.model, torch.channels_last)
        if any(layer.weight.dtype != weight.dtype or not torch.equal(layer.weight, weight)
               for layer, weight in zip(convolutions, originals)):
            raise ValueError("Convolution layout conversion changed an original weight value or dtype.")
        del originals
    encoder = (None if args.pixel_encoder == "eager"
               else prepare_encoder(models, clips, args.pixel_encoder, args.encoder_graph))
    results = {name: {"seed_sha": digest, "replays": []}
               for name, (digest, _, _) in clips.items()}
    if args.mask_differences_dir:
        args.mask_differences_dir.mkdir(parents=True)
    for index in range(args.repeats):
        for name, (_, seed, frames) in clips.items():
            differences = (args.mask_differences_dir / name / f"repeat-{index}"
                           if args.mask_differences_dir else None)
            results[name]["replays"].append(replay(
                models, seed, frames, mask_input_layout=args.mask_input_layout, difference_dir=differences
            ))
    if args.operator_profile_dir:
        for name, (_, seed, frames) in clips.items():
            trace = CpuOperatorTrace(args.operator_profile_dir / f"{name}.trace.json")
            differences = (args.mask_differences_dir / name / "profile"
                           if args.mask_differences_dir else None)
            measured = replay(models, seed, frames, trace, mask_input_layout=args.mask_input_layout,
                              difference_dir=differences)
            stats = trace.statistics()
            live_sequences = [sample["sequence"] for sample in measured if sample["phase"] == "live"]
            if [frame["sequence"] for frame in stats] != live_sequences:
                raise ValueError(f"Profiler frame sequence differs from the original {name} replay.")
            results[name]["operator_profile"] = {
                "chrome_trace": str(trace.path),
                "samples": measured,
                "live_frames": stats,
            }
    samples = [
        row for result in results.values()
        for iteration in result["replays"] for row in iteration
    ]
    live = [row["step_ms"] for row in samples if row["phase"] == "live"]
    print(json.dumps({
        "threads": models.torch.get_num_threads(),
        "conv2d_layout": args.conv2d_layout,
        "mask_input_layout": args.mask_input_layout,
        "pixel_encoder": args.pixel_encoder,
        "encoder_experiment": encoder,
        "convolution_weights_with_changed_strides": sum(
            layer.weight.stride() != stride
            for layer, stride in zip(convolutions, original_strides)
        ),
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "initial_cpu_affinity": initial_cpus,
        "process_task_affinity": process_task_affinity(os.getpid()),
        "openmp_environment": {key: os.getenv(key) for key in (
            "OMP_PROC_BIND", "OMP_PLACES", "OMP_WAIT_POLICY", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
            "GOMP_CPU_AFFINITY", "GOMP_SPINCOUNT",
        )},
        "load_ms": load_ms,
        "native_input": str(args.native_run),
        "native_prefix_frames": args.native_prefix_frames,
        "fleet_input": str(args.fleet_run),
        "provenance": models.provenance,
        "live_samples": len(live),
        "live_median_ms": statistics.median(live),
        "live_max_ms": max(live),
        "live_at_or_below_200_ms": sum(value <= 200 for value in live),
        "max_changed_mask_pixels": max(row["mask_changed_pixels"] for row in samples),
        "clips": results,
    }, indent=2))


if __name__ == "__main__":
    main()
