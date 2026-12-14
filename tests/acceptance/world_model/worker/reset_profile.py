"""Run inside an isolated diagnostic container with a private results mount."""

import json
import hashlib
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def memory():
    root = Path("/sys/fs/cgroup")
    fields = dict(row.split() for row in (root / "memory.stat").read_text().splitlines())
    out = {k: int(fields[k]) for k in ("anon", "file", "kernel")}
    for name in ("current", "peak", "swap.current", "max"):
        out[name] = int((root / ("memory." + name)).read_text())
    return {key: round(value / 2**20, 1) for key, value in out.items()}


def request(path, payload=None):
    url = "http://127.0.0.1:18575" + path
    body = None if payload is None else json.dumps(payload).encode()
    with urlopen(Request(url, data=body, headers={"Content-Type": "application/json"}), timeout=60) as res:
        return json.load(res)


def reject_invalid_images(session, frame):
    import cv2
    import numpy as np

    raw = b64decode(frame["jpeg"])
    image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    ok, cropped = cv2.imencode(".jpg", image[:-4])
    if not ok:
        raise RuntimeError("Could not prepare size mismatch")
    statuses = {}
    for reason, content, status in (
        ("dimensions", cropped.tobytes(), 422), ("digest", raw, 422), ("session", raw, 409),
    ):
        meta = {
            "expected_session_id": "old" if reason == "session" else session["session_id"],
            "timestamp": frame["seconds"], "source": {"frame_id": frame["filename"]},
            "sha256": "0" * 64 if reason == "digest" else hashlib.sha256(content).hexdigest(),
        }
        req = Request("http://127.0.0.1:18575/sessions/measured_replay/frame.jpg", data=content,
                      headers={"Content-Type": "image/jpeg", "X-Frame-Metadata": json.dumps(meta)})
        try:
            with urlopen(req, timeout=10):
                raise RuntimeError(f"Worker accepted invalid {reason}")
        except HTTPError as exc:
            if exc.code != status:
                raise
            statuses[reason] = [exc.code, json.load(exc)["detail"]]
        state = request("/health")
        agent = state["sessions"]["measured_replay"]
        if state["frames"] or state["gaussians"] or agent["last_source"] or agent["depth_seq"]:
            raise RuntimeError("A rejected packet contaminated the map")
    print(json.dumps({"invalid": statuses}), flush=True)


def populate(inputs, check_faults):
    session = request("/sessions/start", {"agent_id": "measured_replay"})
    if check_faults:
        reject_invalid_images(session, inputs[0])
    with ThreadPoolExecutor(2) as readers:
        for frame in inputs:
            # Read the same worker concurrently, like the active console.
            preview = readers.submit(request, "/maps/scene_preview?max_points=3000")
            health = readers.submit(request, "/health")
            result = request("/sessions/measured_replay/frame", {
                "jpeg_b64": frame["jpeg"], "timestamp": frame["seconds"],
                "source": {"frame_id": frame["filename"], "camera_id": "gazebo_scan"},
                "expected_session_id": session["session_id"],
            })
            if result.get("lost") or result.get("skipped"):
                raise RuntimeError(f'Frame was not integrated: {frame["filename"]}')
            health.result()
            preview.result()
    state = request("/health")
    if not state["world_keyframes"] or not state["gaussians"]:
        raise RuntimeError("No visual map to release")
    return state


def profile(calibration, count, inputs):
    seen = set()
    if inputs:
        print(json.dumps({"inputs": {f["filename"]: hashlib.sha256(b64decode(f["jpeg"])).hexdigest()
                                     for f in inputs}, "calibration": calibration}), flush=True)
    for i in range(count + 1):
        start = time.monotonic()
        state = request("/maps/new", dict(calibration, map_id="reset_profile")) if i else request("/health")
        elapsed = time.monotonic() - start
        if i and (state.get("retrieval_images") or state["sessions"] or state["frames"]
                  or state["gaussians"] or state["world_keyframes"]
                  or state["map_keyframes"] or state["map_instance_id"] in seen):
            raise RuntimeError("Map retained old data or identity")
        seen.add(state["map_instance_id"])
        if i and inputs:
            state = populate(inputs, i == 1)
        mib = memory()
        print(json.dumps({"i": i, "seconds": round(elapsed, 4), "mib": mib, "map": state["map_instance_id"],
                          "device": state["device"], "retrieval": state.get("retrieval_images"),
                          "frames": state["frames"], "gaussians": state["gaussians"],
                          "cuda_bytes": state.get("cuda_allocated_bytes")}), flush=True)
        if mib["anon"] + mib["swap.current"] > 0.65 * mib["max"]:
            raise RuntimeError("Growing resident or swapped memory. Stop before the container limit.")


if __name__ == "__main__":
    profile(json.loads(sys.argv[1]), int(sys.argv[2]), json.load(sys.stdin))
