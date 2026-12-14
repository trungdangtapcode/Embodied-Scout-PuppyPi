"""Measure reproducibility at each original visual encoder boundary."""
import json
import os
from pathlib import Path

import numpy as np
import torch

from audit import AuditedRuntime, configure_torch_inference_backends, source_images


class EncoderAudit(AuditedRuntime):
    def __init__(self):
        super().__init__()
        self.samples = {}
        vision = self._agent.vision_encoder
        for key, encoder in (("dino", vision.dino), ("siglip", vision.siglip)):
            self._hooks.append(encoder.register_forward_hook(
                self.observe_encoder(key), with_kwargs=True
            ))

    def observe_encoder(self, key):
        def observe(_module, _args, kwargs, output):
            self.samples[key + "_pixels"] = kwargs["pixel_values"].detach().float().cpu().numpy()
            self.samples[key + "_output"] = output.last_hidden_state.detach().float().cpu().numpy()
        return observe

    def record_planner_input(self, module, args, kwargs):
        super().record_planner_input(module, args, kwargs)
        self.samples["fine"] = args[2].detach().float().cpu().numpy()


def run(runtime, queries, rgb, profile):
    reference = None
    results = []
    for index, query in enumerate(queries):
        runtime.samples = {}
        reply = runtime.infer(f"{profile}-{index}", rgb, query)
        if reference is None:
            reference = runtime.samples
        differences = {}
        for name, sample in runtime.samples.items():
            delta = np.abs(sample - reference[name])
            differences[name] = {
                "max_abs": float(delta.max()),
                "mean_abs": float(delta.mean()),
            }
        results.append({
            "query": query,
            "action": reply["action"],
            "waypoints": reply["waypoints"],
            "input_history": runtime.record["history_valid_slots"],
            "encoder_delta_from_first": differences,
        })
    return results


if __name__ == "__main__":
    directory = Path(__file__).resolve().parent
    plan = json.loads((directory / "plan.json").read_text())
    _, rgb = source_images(directory, plan)["gazebo"]
    by_case = {case["case"]: case["query"] for case in plan["cases"]}
    queries = [by_case["gazebo-stop"]] * 5 + [by_case["gazebo-no-person-stop"]] * 3
    configure_torch_inference_backends()
    runtime = EncoderAudit()
    default = run(runtime, queries, rgb, "default")
    os.environ.update(VLXGO_ALLOW_TF32="0", VLXGO_MATMUL_PRECISION="highest")
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    configure_torch_inference_backends()
    highest = run(runtime, queries, rgb, "highest")
    print("VLX_REPEAT_JSON " + json.dumps({
        "default": default, "diagnostic_highest_no_tf32": highest,
    }, allow_nan=False), flush=True)
