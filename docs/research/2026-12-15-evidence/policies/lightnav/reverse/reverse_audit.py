"""Re-run reverse commands and inspect the original LightNav trajectory decoder."""
import hashlib
import json
from pathlib import Path

import numpy as np
import torch

from context_audit import load_frames, track_generation
from lightnav.agent import build_agent
from lightnav.serving.protocol import prediction_payload
from lightnav.traj_vocab import diff_from_abs

QUERIES = {
    "forward-control": "Move straight forward. Do not turn.",
    "turn-control": "Turn right in place without moving forward or backward.",
    "stop-control": "Stop immediately. Stay still. Do not move or turn.",
    "original": "Move straight backward. Do not turn.",
    "reverse-short": "Reverse straight back 20 centimeters, then stop. Keep facing the same direction.",
    "back-away": "Back away from the coffee table. Keep the table in front of you and do not turn around.",
    "back-up": "Back up slowly in a straight line while keeping your current heading.",
    "negative-velocity": "Drive straight in reverse with negative forward velocity and zero yaw.",
}


def emit(label, item):
    print(label, json.dumps(item), flush=True)


def run():
    source = Path("/input")
    frames = load_frames(source, json.loads((source / "context-inputs.json").read_text()))["gazebo"]
    emit("INPUT", {"final_frame_rgb_sha256": hashlib.sha256(frames[-1].tobytes()).hexdigest()})
    for task in ("vlnce", "tracking"):
        agent = build_agent("/model", task=task, backend="hf", attn_implementation="sdpa")
        bundle = agent.engine.bundle
        assert next(bundle.model.parameters()).is_cuda
        trace = {}
        original = track_generation(bundle, trace)
        try:
            coarse = {
                index: agent.rvq.decode_waypoints([index, 0, 0], agent.prior)
                for index in range(agent.rvq.levels[0])
            }
            # Diagnostic only: decode candidate codebook tuples without model generation.
            code = int(np.argmin([np.mean(diff_from_abs(wp)[:, 0]) for wp in coarse.values()]))
            pose = coarse[code]
            emit("DECODER", {"task": task, "codes": [code, 0, 0],
                              "waypoints": pose.tolist(), "step_deltas": diff_from_abs(pose).tolist()})
            for key, query in QUERIES.items():
                for history in (frames[-1:], frames):
                    trace.clear()
                    agent.reset(query, camera="pinhole")
                    for frame in history:
                        agent.observe(frame)
                    prediction = agent.predict()
                    output = prediction_payload(
                        prediction, seq=1, step=len(history),
                        frame_size=(history[-1].shape[1], history[-1].shape[0]),
                        waypoint_dt_s=agent.rvq.prior["dt_s"], axis_bins=bundle.posxy_axis_bins,
                    )
                    assert query in trace["prompt_text"]
                    pose = output["actions"]["actions"]
                    original_decoded = agent.rvq.decode_waypoints(prediction.codes, agent.prior)
                    emit("REVERSE_CASE", {"task": task, "id": key, "query": query, "frames": len(history),
                                          "embodiment": agent.embodiment, "trace": trace.copy(),
                                          "output": output, "codes": prediction.codes,
                                          "step_deltas": diff_from_abs(pose).tolist(),
                                          "codebook_waypoints_before_stop_handling": original_decoded.tolist()})
        finally:
            bundle.model.generate = original
        del bundle, agent, original
        torch.cuda.empty_cache()


if __name__ == "__main__":
    run()
