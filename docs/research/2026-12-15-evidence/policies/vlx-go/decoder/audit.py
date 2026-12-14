"""Observe original VLX-Go inputs and outputs across direct and HTTP calls."""
import base64
import hashlib
import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import torch
import uvicorn
from PIL import Image

sys.path.insert(0, "/app")
from deployment.engine_server import configure_torch_inference_backends, create_app
from vlxgo.runtime import EngineRuntime


class AuditedRuntime(EngineRuntime):
    """Record call boundaries while delegating inference to the original runtime."""

    def __init__(self):
        super().__init__()
        self.records = {}
        self.record = None
        planner = self._agent.planner_model
        self._hooks = [
            planner.register_forward_pre_hook(self.record_planner_input, with_kwargs=True),
            planner.llm.get_input_embeddings().register_forward_pre_hook(self.record_text),
            planner.register_forward_hook(self.record_output),
        ]

    def infer(self, session_id, current_rgb, instruction=None):
        self.record = {
            "rgb_sha256": hashlib.sha256(current_rgb.tobytes()).hexdigest(),
            "rgb_shape": list(current_rgb.shape),
            "rgb_dtype": str(current_rgb.dtype),
            "runtime_instruction": instruction,
            "text_embeddings": [],
        }
        self.records[session_id] = self.record
        return super().infer(session_id, current_rgb, instruction)

    def record_planner_input(self, _module, args, kwargs):
        history, _, fine, _, instructions = args
        fine_bytes = fine.detach().contiguous().cpu().view(torch.uint8).numpy().tobytes()
        self.record.update(
            planner_instructions=instructions,
            coarse_shape=list(history.shape),
            fine_shape=list(fine.shape),
            fine_sha256=hashlib.sha256(fine_bytes).hexdigest(),
            history_valid_slots=int(kwargs["history_valid_mask"].sum().item()),
        )

    def record_text(self, _module, args):
        token_ids = args[0].detach().cpu().tolist()
        tokenizer = self._agent.planner_model.tokenizer
        self.record["text_embeddings"].append({
            "ids": token_ids,
            "decoded": tokenizer.batch_decode(token_ids, skip_special_tokens=True),
        })

    def record_output(self, _module, _args, output):
        self.record["planner_waypoints"] = output.detach().float().cpu().tolist()[0]


def http_json(url, payload=None):
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=40) as response:
        return json.load(response)


def max_delta(first, second):
    return float(np.max(np.abs(np.asarray(first) - np.asarray(second))))


def source_images(directory, plan):
    images = {}
    for key, item in plan["inputs"].items():
        path = directory / f"{key}.jpg"
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != item["sha256"]:
            raise ValueError(f"Source JPEG hash mismatch: {key}")
        with Image.open(path) as image:
            rgb = np.asarray(image.convert("RGB"))
        images[key] = (base64.b64encode(data).decode("ascii"), rgb)
    return images


def compare_case(runtime, url, images, case):
    name, query = case["case"], case["query"]
    session = "history" if name.startswith("history-") else name
    direct_id, http_id = f"direct-{session}", f"http-{session}"
    image, rgb = images[case["input"]]
    direct = runtime.infer(direct_id, rgb, query)
    via_http = http_json(url + "/engine/act", {
        "id": http_id, "image": image, "instruction": query,
    })
    direct_io = runtime.records[direct_id]
    http_io = runtime.records[http_id]
    prior = case["response"]
    return {
        "case": name,
        "input": case["input"],
        "query": query,
        "direct_io": direct_io,
        "http_io": http_io,
        "direct": direct,
        "http": via_http,
        "prior": prior,
        "same_rgb": direct_io["rgb_sha256"] == http_io["rgb_sha256"],
        "same_fine_tokens": direct_io["fine_sha256"] == http_io["fine_sha256"],
        "same_text_token_ids": direct_io["text_embeddings"] == http_io["text_embeddings"],
        "exact_planner_instruction": (
            direct_io["planner_instructions"] == http_io["planner_instructions"] == [query]
            and direct_io["runtime_instruction"] == http_io["runtime_instruction"] == query
        ),
        "http_direct_waypoint_delta": max_delta(via_http["waypoints"], direct["waypoints"]),
        "http_direct_action_delta": max_delta(via_http["action"], direct["action"]),
        "prior_http_action_delta": max_delta(prior["action"], via_http["action"]),
        "model_http_waypoint_delta": max_delta(http_io["planner_waypoints"], via_http["waypoints"]),
        "velocity_conversion_delta": max_delta(np.asarray(via_http["waypoints"][1]) / 0.1, via_http["action"]),
    }


def main():
    directory = Path(__file__).resolve().parent
    plan = json.loads((directory / "plan.json").read_text())
    images = source_images(directory, plan)
    configure_torch_inference_backends()
    runtime = AuditedRuntime()
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(128)
        url = f"http://127.0.0.1:{listener.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(create_app(runtime), log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                try:
                    if http_json(url + "/engine/v1/health/ping")["is_alive"]:
                        break
                except urllib.error.URLError:
                    time.sleep(0.05)
            else:
                raise TimeoutError("Upstream loopback server did not report readiness")
            results = [compare_case(runtime, url, images, case) for case in plan["cases"]]
        finally:
            server.should_exit = True
            thread.join(timeout=5)
    print("VLX_IO_JSON " + json.dumps({
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
        "gpu": torch.cuda.get_device_name(runtime._agent.planner_device),
        "planner_device": str(runtime._agent.planner_device),
        "attention_requested": os.environ["VLXGO_ATTN_IMPL"],
        "attention_strict": os.environ["VLXGO_ATTN_STRICT"],
        "actual_llm_attention": runtime._agent.planner_model.llm.config._attn_implementation,
        "inputs": plan["inputs"],
        "prior_result": plan["prior_result"],
        "results": results,
    }, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
