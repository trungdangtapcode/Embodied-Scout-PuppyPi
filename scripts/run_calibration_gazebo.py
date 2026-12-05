#!/usr/bin/env python3
"""Versioned calibration-runner protocol using genuine SDK/Gazebo, CPU only.

Input request path and output response path. Owns isolated containers; never
connects to a physical relay, old live app, phone tunnel, AI worker or GPU.
"""

import hashlib
import json
import math
import re
from pathlib import Path
import socket
import signal
import struct
import subprocess
import sys
import time
from dataclasses import asdict, replace
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from teach_and_find.config import Settings, VendorSdkSettings
from deployment.simulation.runtime_container import container_run_command, capture_scene_artifacts, source_hashes
from vendor_sdk_runtime import start_guest, stop_guest


def receive(peer, count):
    data = bytearray()
    while len(data) < count:
        chunk = peer.recv(count - len(data))
        if not chunk:
            raise ConnectionError("Gazebo relay closed")
        data.extend(chunk)
    return bytes(data)


def metadata(port, image_path=None):
    with socket.create_connection(("127.0.0.1", port), timeout=2) as peer:
        peer.sendall(b"M")
        data = json.loads(receive(peer, struct.unpack("!I", receive(peer, 4))[0]))
        jpeg = receive(peer, struct.unpack("!I", receive(peer, 4))[0])
        if image_path is not None:
            Path(image_path).write_bytes(jpeg)
        return data


def send(peer, profile, payload):
    body = json.dumps({"profile": profile, **payload}).encode()
    peer.sendall(b"C" + struct.pack("!I", len(body)) + body)
    if receive(peer, 1) != b"O":
        raise RuntimeError("Original Gazebo motion command rejected")


def relative(first, last):
    def pose(m):
        diagnostic = m["simulation"]["diagnostic_motion"]
        if diagnostic is None or diagnostic["age_s"] > .2:
            raise RuntimeError("Actual Gazebo body diagnostic is missing or stale")
        return diagnostic["pose"]
    a, b = pose(first), pose(last)
    dx, dy = b["x_m"] - a["x_m"], b["y_m"] - a["y_m"]
    return {"forward_m": dx * math.cos(a["yaw_rad"]) + dy * math.sin(a["yaw_rad"]),
            "left_m": -dx * math.sin(a["yaw_rad"]) + dy * math.cos(a["yaw_rad"]),
            "yaw_rad": math.atan2(math.sin(b["yaw_rad"]-a["yaw_rad"]), math.cos(b["yaw_rad"]-a["yaw_rad"]))}


def run(request_path, response_path):
    request = json.loads(request_path.read_text())
    trials = request["trials"]
    if request["schema_version"] != 1 or not 1 <= len(trials) <= 8:
        raise ValueError("Unsupported calibration request or trial budget")
    if len({t["id"] for t in trials}) != len(trials):
        raise ValueError("Duplicate trial identities")
    for trial in trials:
        if not isinstance(trial["id"], str) or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", trial["id"]) is None:
            raise ValueError("Invalid trial artifact identity")
        if (trial["sdk_profile"] != "joystick-autogait" or
                not 0 < trial["release_s"] - trial["start_s"] <= 5 or
                not 0 < trial["settled_s"] - trial["release_s"] <= 3):
            raise ValueError("Unqualified profile or trial duration")
    idle_s = float(request.get("idle_before_trials_s", 1))
    if not math.isfinite(idle_s) or not 0 <= idle_s <= 60:
        raise ValueError("Idle-monitoring experiment must be within 0..60 seconds")
    # Kernel-assigned free port. The container bind must still fail on a race.
    with socket.socket() as temporary:
        temporary.bind(("127.0.0.1", 0)); port = temporary.getsockname()[1]
    cfg = Settings().gazebo
    sdk = VendorSdkSettings()
    profile = asdict(replace(cfg, relay_port=port, scene="diagnostic_room_v1",
                            vendor_sdk_profile="joystick-autogait", vendor_sdk_callback="VelocityAutogaitFun",
                            maximum_forward_m_s=sdk.joystick_forward_max_cm_s / 100,
                            calibration_candidate=request["parameters"]))
    image = json.loads(subprocess.check_output(["docker", "image", "inspect", cfg.image]))[0]["Id"]
    built = json.loads((ROOT / cfg.run_dir / "built-image.json").read_text())
    if built["image_id"] != image or built["sources"] != source_hashes():
        raise RuntimeError("Runtime image differs from source; rebuild explicitly")
    directory = response_path.parent / ("simulation-" + uuid4().hex[:10])
    directory.mkdir()
    (directory / "profile.json").write_text(json.dumps(profile, indent=2))
    name = "puppypi-calibration-" + directory.name
    guest = "puppypi-vendor-sdk-" + directory.name
    predictions = {}
    try:
        start_guest(directory, "joystick-autogait")
        subprocess.run(container_run_command(profile, name, directory, image), check=True, capture_output=True)
        deadline = time.monotonic() + cfg.startup_timeout_s
        while time.monotonic() < deadline:
            state_running = subprocess.check_output(["docker", "inspect", "-f", "{{.State.Running}}", name], text=True).strip()
            if state_running != "true":
                raise RuntimeError("Calibration Gazebo container exited during startup; see gazebo.log")
            try:
                state = metadata(port)
                if state["simulation"]["fault"]:
                    raise RuntimeError(state["simulation"]["fault"])
                if state["simulation"]["ready"]:
                    break
            except OSError:
                pass
            time.sleep(.1)
        else:
            raise RuntimeError("Calibration Gazebo startup expired")
        idle_end = time.monotonic() + idle_s
        idle_records = []
        while time.monotonic() < idle_end:
            monitor = metadata(port)
            idle_records.append(monitor)
            if monitor["simulation"]["fault"]:
                (directory / "idle.json").write_text(json.dumps(idle_records, indent=2))
                raise RuntimeError(monitor["simulation"]["fault"])
            time.sleep(.2)
        (directory / "idle.json").write_text(json.dumps(idle_records, indent=2))
        for trial in trials:
            before = metadata(port, directory / (trial["id"] + "-before.jpg"))
            with socket.create_connection(("127.0.0.1", port), timeout=.3) as peer:
                peer.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                epoch = uuid4().hex
                send(peer, profile["profile"], {"op": "arm", "epoch": epoch})
                end = time.monotonic() + trial["release_s"] - trial["start_s"]
                sequence = 0
                try:
                    while time.monotonic() < end:
                        at = time.monotonic(); sequence += 1
                        send(peer, profile["profile"], {"op": "drive", "epoch": epoch, "sequence": sequence,
                             "velocity_fields": {"x": trial["x_cm_s"], "y": 0, "yaw_rate": trial["yaw_rad_s"]}})
                        time.sleep(max(0, .04 - (time.monotonic() - at)))
                    held = metadata(port, directory / (trial["id"] + "-held.jpg"))
                except BaseException as error:
                    diagnostic = {"error": repr(error)}
                    try:
                        diagnostic["state"] = metadata(port)
                    except Exception as state_error:
                        diagnostic["state_error"] = repr(state_error)
                    (directory / "failure.json").write_text(json.dumps(diagnostic, indent=2))
                    raise
                finally:
                    # Stop over an independent fresh channel if the command
                    # transport failed; never retry held movement or mask it.
                    try:
                        send(peer, profile["profile"], {"op": "halt"})
                    except (OSError, RuntimeError):
                        try:
                            with socket.create_connection(("127.0.0.1", port), timeout=.3) as zero:
                                send(zero, profile["profile"], {"op": "halt"})
                        except (OSError, RuntimeError) as stop_error:
                            (directory / "stop-failure.json").write_text(json.dumps({"error": repr(stop_error)}))
            time.sleep(trial["settled_s"] - trial["release_s"])
            after = metadata(port, directory / (trial["id"] + "-settled.jpg"))
            if after["simulation"]["fault"]:
                raise RuntimeError(after["simulation"]["fault"])
            predictions[trial["id"]] = {"source": "actual_gazebo_model_states", "trial": trial,
                "held": relative(before, held), "settled": relative(before, after),
                "raw": {"before": before, "held": held, "settled": after}}
            (directory / "partial.json").write_text(json.dumps(predictions, indent=2))
        response_path.write_text(json.dumps({"schema_version": 1, "parameters": request["parameters"],
            "image_id": image, "sources": built, "predictions": predictions,
            "sdk_manifest": json.loads((directory / "sdk-manifest.json").read_text())}, indent=2))
    finally:
        capture_scene_artifacts(name, directory)
        with (directory / "gazebo.log").open("wb") as log:
            subprocess.run(["docker", "logs", name], stdout=log, stderr=subprocess.STDOUT)
        # Names are invocation-owned UUIDs; never operate on existing sessions.
        subprocess.run(["docker", "stop", "--time", "5", name], capture_output=True)
        subprocess.run(["docker", "rm", name], capture_output=True)
        stop_guest(guest, directory)
        absent = all(subprocess.run(["docker", "inspect", n], capture_output=True).returncode != 0 for n in (name, guest))
        (directory / "cleanup.json").write_text(json.dumps({"owned_containers_absent": absent}))


if __name__ == "__main__":
    def interrupted(signum, frame):
        raise KeyboardInterrupt("calibration runner interrupted")
    signal.signal(signal.SIGTERM, interrupted)
    if len(sys.argv) != 3:
        raise SystemExit("Usage: run_calibration_gazebo.py REQUEST.json RESPONSE.json")
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
