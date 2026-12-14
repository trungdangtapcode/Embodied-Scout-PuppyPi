"""Summarize measured Gazebo trials without substituting missing evidence.

Usage: python tests/acceptance/world_model/report.py <trial-dir> ... [--json]
"""

import argparse
import base64
import json
import math
from pathlib import Path
import re
from statistics import median


def load(path, default=None):
    return json.loads(path.read_text()) if path.is_file() else default


def text(path):
    return path.read_text().strip() if path.is_file() else None


def drops(trial, role):
    rows = load(trial / (role + "-link") / "final.json", [])
    return next((r["drops"] for r in rows if r.get("kind") == "netem"), None)


def initial_link(trial, role):
    rows = load(trial / (role + "-link") / "initial.json", [])
    return next((r["options"] for r in rows if r.get("kind") == "netem"), None)


def exit_code(trial):
    explicit = text(trial / "exit-code")
    if explicit is not None:
        return int(explicit)
    # Earlier trials kept the wrapper exit status in a sibling log.
    log = text(trial.with_suffix(".log")) or ""
    match = re.search(r"^Trial " + re.escape(trial.name) + r" exited (\d+)\.", log, re.MULTILINE)
    return int(match[1]) if match else None


def release_travel(source, walk):
    """Join the actual pointer event with a separate Gazebo ModelStates stream."""
    direction = walk["name"].split()[0]
    path = source / ("variable-poses.jsonl" if (source / "variable-poses.jsonl").exists()
                     else f"{direction}-poses.jsonl")
    if direction not in {"Forward", "Reverse"} or not path.is_file():
        return None
    releases = [g["at"] for g in load(source / "gestures.json", [])
                if g["type"] == "pointerup" and g["name"] == direction
                and walk["start"] <= g["at"] <= walk["up"] + 2]
    if len(releases) != 1 or not walk.get("motionEnd") or not walk.get("end", {}).get("at"):
        return None
    up, end = releases[0], walk["end"]["at"]
    wire = source / "wire.jsonl"
    # The Playwright observer runs on the host. This is an observation time,
    # not the kernel send timestamp or the time of delivery to Scout.
    observed = []
    if wire.is_file():
        with wire.open() as stream:
            observed = [event["at"] for event in map(json.loads, stream)
                        if event.get("event") == "framesent" and event.get("type") == "release"
                        and walk["start"] <= event["at"] <= end]
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if not rows:
        return None
    start_row, end_row = (min(rows, key=lambda r: abs(r["body_at"] - t)) for t in (up, end))
    error = max(abs(start_row["body_at"] - up), abs(end_row["body_at"] - end))
    if error >= 50 or end <= up:
        return None
    start_pose, end_pose = start_row["pose"], end_row["pose"]
    # Match the body-axis projection in fleet/support/measured-motion.mjs.
    distance = ((end_pose["x_m"] - start_pose["x_m"]) * math.cos(start_pose["yaw_rad"])
                + (end_pose["y_m"] - start_pose["y_m"]) * math.sin(start_pose["yaw_rad"]))
    return {
        "pointer_to_release_observed_ms": observed[0] - up if len(observed) == 1 else None,
        "pointer_to_zero_ack_ms": walk["motionEnd"] - up, "through_observation_ms": end - up,
        "max_pair_gap_ms": round(error, 2), "body_cm": round(100 * distance, 2),
    }


def direction(walk, paints, source):
    pairs = walk.get("paired", [])
    exposures = [p for p in paints if walk["start"] <= p["at"] <= walk["up"]]
    times = [walk["start"], *[p["at"] for p in exposures], walk["up"]]
    return {
        "body_cm": round(walk["measured_cm"], 2),
        "integrated": len({p["frame"] for p in pairs}) if "paired" in walk else None,
        "max_pair_gap_ms": max((round(abs(p["dt_ms"]), 2) for p in pairs), default=None),
        "matched_body_cm": walk.get("paired_body_cm"),
        "matched_visual_units": walk["paired_map_units_x100"] / 100
        if walk.get("paired_map_units_x100") is not None else None,
        "floor_scaled_cm": walk.get("floor_scaled_cm"),
        "release_ms": walk["zero"]["at"] - walk["up"],
        "after_pointer_up": release_travel(source, walk),
        "hold_paints": len(exposures),
        "hold_painted_hz": round(1000 * len(exposures) / (walk["up"] - walk["start"]), 2),
        "hold_max_paint_age_ms": max((p["age_ms"] for p in exposures), default=None),
        "hold_longest_gap_ms": round(max(t1 - t0 for t0, t1 in zip(times, times[1:])), 1),
        "omissions": walk["end"]["omitted"] - walk["origin"]["omitted"]
        if "omitted" in walk["end"] and "omitted" in walk["origin"] else None,
    }


def camera_reads(source):
    path = source / "images.jsonl"
    times = source / "transfers.jsonl"
    if not path.is_file() and not times.is_file():
        return None
    rows = [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []
    transfers = [json.loads(line) for line in times.read_text().splitlines()] if times.is_file() else []
    images = [r for r in rows if r.get("frame") and r["status"] == 200]
    return {
        "started": sum(r["event"] == "start" for r in transfers) if times.is_file() else None,
        "failed": sum(r["event"] == "failed" for r in transfers) if times.is_file() else None,
        "jpeg_responses": len(images),
        "jpeg_bytes": sum(r["bytes"] for r in images),
        "duplicate_responses": len(images) - len({r["frame"] for r in images}),
        "unchanged_or_concurrent": sum(r["status"] == 204 for r in rows),
        "reported_concurrent": sum(r.get("skipped") == "concurrent" for r in rows),
    }


def acquisition(source, paints, receipts):
    """Use the same observed interval for the relay, unique paints and accepted exposures."""
    path = source / "observations.jsonl"
    if not path.is_file():
        return None
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows = [r for r in rows if r.get("sensor_callbacks") is not None and r.get("omitted") is not None]
    if len(rows) < 2 or len({r.get("sdk") for r in rows}) > 1:
        return None
    start, end = rows[0]["at"], rows[-1]["at"]
    duration = (end - start) / 1000
    callbacks = rows[-1]["sensor_callbacks"] - rows[0]["sensor_callbacks"]
    skipped = rows[-1]["omitted"] - rows[0]["omitted"]
    if duration <= 0 or not 0 <= skipped <= callbacks:
        return None
    painted = sum(start < p["at"] <= end for p in paints)
    integrated = {r["frame_id"] for r in receipts if r.get("outcome") == "INTEGRATED"
                  and r.get("capture_unix_ns") and start < int(r["capture_unix_ns"]) / 1e6 <= end}
    maximum = max((r["max_sdk_rpc_s"] for r in rows if r.get("max_sdk_rpc_s") is not None), default=None)
    return {
        "elapsed_s": duration, "callbacks": callbacks, "omitted": skipped,
        "delivered_callbacks": callbacks - skipped, "unique_paints": painted,
        "integrated_exposures": len(integrated) if receipts else None,
        "source_hz": round((callbacks - skipped) / duration, 2),
        "painted_hz": round(painted / duration, 2),
        "max_observed_rpc_ms": round(1000 * maximum, 2) if maximum is not None else None,
    }


def sdk_settings(trial):
    for path in trial.glob("puppypi-vendor-sdk-*.log"):
        with path.open() as log:
            for line in log:
                if '"original_sdk_ready"' in line and line.startswith("{"):
                    event = json.loads(line)
                    return {key: event.get(key) for key in ("sdk_sha256", "python_switch_s", "profile")}
    return None


def control_samples(source, controls):
    wire = source / "wire.jsonl"
    if not wire.is_file():
        return None
    sent = [e["type"] for e in map(json.loads, wire.read_text().splitlines()) if e["event"] == "framesent"]
    armed = [s for s in controls if s.get("label") == "Disarm and stop"]
    return {
        "arm_requests": sent.count("arm"), "releases": sent.count("release"),
        "armed_hint_variants": len({s.get("hint") for s in armed}) if armed else None,
        "observed_dimmed_while_armed": any(s.get("forwardDisabled") for s in armed) if armed else None,
    }


def receipt_history(source, snapshot):
    """Join overlapping 64-result reads up to the selected session's last receipt."""
    last = load(source / f"{snapshot}-receipts.json", {}).get("receipts", [])
    if not last or not last[-1].get("session_id") or not last[-1].get("capture_unix_ns"):
        return last
    end = last[-1]
    merged = {}
    for path in source.glob("*-receipts.json"):
        for receipt in load(path)["receipts"]:
            if (receipt.get("session_id") != end["session_id"] or not receipt.get("capture_unix_ns")
                    or int(receipt["capture_unix_ns"]) > int(end["capture_unix_ns"])):
                continue
            if merged.setdefault(receipt["frame_id"], receipt) != receipt:
                raise ValueError(f"Conflicting receipt for {receipt['frame_id']} in {path}")
    return sorted(merged.values(), key=lambda r: int(r["capture_unix_ns"]))


def report(trial):
    source = trial / "walk"
    result = load(source / "result.json", {})
    controls = load(source / "controls.json", [])
    # The same image can paint again on tab entry. Never count a remount as FPS.
    unique = {}
    for paint in load(source / "painted.json", []):
        unique.setdefault(paint["frame"], paint)
    paints = list(unique.values())
    bounds = [p["age_bound_ms"] for p in paints if p.get("age_bound_ms") is not None]
    completed = result.get("completed") is True
    rc = exit_code(trial)
    manual = text(trial / "mode") == "interactive"
    name = next((key for key in ("failed", "after-reconnect", "after-restart", "complete", "Reverse", "Forward")
                 if (source / (key + ".json")).is_file()), None)
    snapshot = load(source / (str(name) + ".json"), {})
    receipts = receipt_history(source, name)
    local = snapshot.get("local", {})
    worker = snapshot.get("worker", {})
    session = worker.get("sessions", {}).get(local.get("streaming_agent_id"), {})

    def shift(key):
        positions = [s[key] for s in controls if s.get(key) is not None]
        return max(positions) - min(positions) if positions else None

    return {
        "trial": trial.name, "scope": text(trial / "scope") or result.get("scope", "mapping"),
        "scenario": text(trial / "scenario"), "viewport": result.get("viewport"),
        "exit": rc, "browser_completed": completed,
        "result": ("INTERACTIVE" if manual and rc == 0 else "PASS" if rc == 0 and completed
                   else "FAIL" if rc is not None else "UNVERIFIED"),
        "failure": result.get("failure"),
        "sensor_hz": result.get("sensor_hz"), "omit_every": result.get("drop_every"),
        "operator_drops": drops(trial, "operator"), "worker_drops": drops(trial, "worker"),
        "operator_link": initial_link(trial, "operator"), "worker_link": initial_link(trial, "worker"),
        "reception": result.get("reception", []),
        "painted": len(paints), "camera_reads": camera_reads(source),
        "observed": acquisition(source, paints, receipts),
        "sdk": sdk_settings(trial), "rpc_trace": text(trial / "sdk-rpc-trace"),
        "max_paint_age_ms": max((round(p["age_ms"], 1) for p in paints), default=None),
        "max_paint_age_bound_ms": round(max(bounds), 1) if bounds else None,
        "superseded_reads_at_paint": max(
            (p["superseded_reads"] for p in paints if p.get("superseded_reads") is not None), default=None,
        ),
        "camera_shift_px": shift("camY"), "arm_shift_px": shift("armY"),
        "controls": control_samples(source, controls),
        "control_diagnostics": list(dict.fromkeys(s["fault"].split(":")[0] for s in controls if s.get("fault"))),
        "walks": {w["name"]: direction(w, paints, source) for w in result.get("walks", [])},
        "outage": result.get("outage"),
        "snapshot": name,
        "integrated": local.get("integrated_frames"), "lost": local.get("lost_frames"),
        "submitted": local.get("submitted_frames"), "receipts": len(receipts) if snapshot else None,
        "tracker_misses": session.get("lost_count"),
        "relocalized_in_receipts": sum(r.get("relocalized") is True for r in receipts) if receipts else None,
        "active_seconds": local.get("active_seconds"), "integrated_fps": local.get("integrated_fps"),
        "worker_compute_fps": worker.get("fps"),
        "keyframes": worker.get("world_keyframes"), "gaussians": worker.get("gaussians"),
        "median_ingest_ms": median(r["step_ms"] for r in receipts) if receipts else None,
        "max_ingest_ms": max((r["step_ms"] for r in receipts), default=None),
        "reused_sockets": sum(r["transport_timing"]["connection_reused"] for r in receipts)
        if receipts and all(r.get("transport_timing") for r in receipts) else None,
    }


def inspection(trial, row):
    """Include only the trial's public measurements and unmodified UI captures."""
    source = trial / "walk"
    captures = {}
    for name in ("failed", "wall-still", "gesture-5", "lost-view", "gesture-10", "back", "recovered-compact",
                 "render", "top-down", "outage", "after-restart", "offline", "reconnected", "after-reconnect", "complete",
                 "Forward", "Reverse", "initial", "no-display", "restored", "idle-gap", "idle-restored",
                 "silent-restored", "leg-1", "leg-2", "leg-3", "leg-4", "returned"):
        path = source / (name + ".png")
        if path.is_file():
            captures[name] = base64.b64encode(path.read_bytes()).decode("ascii")
    events = [
        [entry["at"], entry["name"]] for entry in load(source / "gestures.json", [])
        if entry["type"] == "pointerdown"
    ]
    seen = set()
    painted = []
    for entry in load(source / "painted.json", []):
        if entry["frame"] not in seen:
            seen.add(entry["frame"])
            painted.append(entry["at"])
    receipts = receipt_history(source, row["snapshot"])
    mapped = [[int(r["capture_unix_ns"]) / 1e6, "RELOCALIZED" if r.get("relocalized") else r["outcome"]]
              for r in receipts if r.get("capture_unix_ns")]
    steps = [
        {k: action[k] for k in ("name", "body_cm", "yaw_deg", "lost", "integrated")}
        for action in load(source / "wall-actions.json", [])
    ]
    return {**row, "captures": captures, "gestures": events, "paints": painted, "sources": mapped,
            "steps": steps}


def write_inspection(path, trials, rows):
    template = Path(__file__).with_name("report.html").read_text()
    data = [inspection(trial, row) for trial, row in zip(trials, rows, strict=True)]
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    with path.open("x", encoding="utf-8") as output:
        output.write(template.replace("/*TRIAL_DATA*/", payload))


def line(row):
    def part(name):
        legs = []
        for label, w in row["walks"].items():
            if label.split()[0] == name:
                suffix = f' ({w["integrated"]})' if w["integrated"] is not None else ""
                legs.append(f'{w["body_cm"]:+.1f}' + suffix)
        return " / ".join(legs) or None

    values = [row["trial"], row["scope"], row["scenario"], row["result"], row["operator_drops"], row["worker_drops"],
              part("Forward"), part("Reverse"), row["integrated"], row["lost"],
              row["keyframes"], row["gaussians"], row["camera_shift_px"]]
    return "| " + " | ".join("—" if v is None else str(v) for v in values) + " |"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trials", type=Path, nargs="+")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true")
    output.add_argument("--html", type=Path, help="Create a private offline report with real browser screenshots")
    args = parser.parse_args()
    rows = [report(trial) for trial in args.trials]
    if args.html:
        write_inspection(args.html, args.trials, rows)
    elif args.json:
        print(json.dumps(rows, indent=2, allow_nan=False))
    else:
        print("| Trial | Scope | Scenario | E2E | Operator drops | GPU drops | Forward cm (frames) | Reverse cm (frames) "
              "| Integrated | LOST | KF | Gaussians | Camera shift px |")
        print("|" + "---|" * 13)
        for row in rows:
            print(line(row))
