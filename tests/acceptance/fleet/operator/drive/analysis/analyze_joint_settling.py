"""Measure Gazebo joint settling from raw hosted Drive/Stop records."""

import argparse
from bisect import bisect_left
from collections import defaultdict
from datetime import datetime
import json
import math
from pathlib import Path


NANOSECONDS_PER_MS = 1_000_000
EDGE_WINDOW_NS = 100 * NANOSECONDS_PER_MS
MAX_STAMP_BRACKET_NS = 50 * NANOSECONDS_PER_MS
STOP_PUBLICATIONS = {
    "first_target": "publication",
    "first_all_joints_refreshed": "refreshedPublication",
    "latest_changed_target": "latestChangedPublication",
}


def max_position_error(positions, targets):
    return max(abs(positions[name] - target) for name, target in targets.items())


def position_summary(samples, targets, tolerance, start, end):
    distinct = {}
    for pose in samples:
        feedback = pose["joint_feedback"]
        if feedback is None or not start <= feedback["received_unix_ns"] <= end:
            continue
        if targets.keys() <= feedback["positions_rad"].keys():
            stamp = feedback["sim_stamp_ns"]
            previous = distinct.setdefault(stamp, feedback)
            if previous["positions_rad"] != feedback["positions_rad"]:
                raise ValueError(f"Conflicting joint positions at {stamp}")
    rows = [distinct[stamp] for stamp in sorted(distinct)]
    positions = [row["positions_rad"] for row in rows]
    errors = [max_position_error(row, targets) for row in positions]
    tracks = (tuple(row[joint] for row in positions) for joint in targets) if positions else ()
    return {
        "snapshots": len(rows),
        "within_readiness_tolerance": sum(error <= tolerance for error in errors),
        "best_max_error_rad": min(errors, default=None),
        "last_max_error_rad": errors[-1] if errors else None,
        "last_sim_stamp_ns": rows[-1]["sim_stamp_ns"] if rows else None,
        "last_received_unix_ns": rows[-1]["received_unix_ns"] if rows else None,
        "largest_joint_angle_range_rad": max((max(track) - min(track) for track in tracks), default=None),
    }


def received_controller_frames(states, targets, start, end):
    by_stamp = defaultdict(dict)
    repeated_fields = ("target_rad", "position_rad", "velocity_rad_s", "effort_request_nm")
    for state in states:
        joint = state["joint"]
        if joint not in targets or not start <= state["received_unix_ns"] <= end:
            continue
        frame = by_stamp[state["sim_stamp_ns"]]
        previous = frame.setdefault(joint, state)
        if any(previous[field] != state[field] for field in repeated_fields):
            raise ValueError(f"Conflicting controller states at {state['sim_stamp_ns']} for {joint}")
    return by_stamp


def match_complete_targets(by_stamp, targets):
    return [
        (stamp, frame) for stamp, frame in sorted(by_stamp.items())
        if frame.keys() == targets.keys()
        and all(abs(state["target_rad"] - targets[joint]) <= 1e-9 for joint, state in frame.items())
    ]


def controller_frames(states, targets, start, end):
    by_stamp = received_controller_frames(states, targets, start, end)
    complete_count = sum(frame.keys() == targets.keys() for frame in by_stamp.values())
    matching = [frame for _, frame in match_complete_targets(by_stamp, targets)]
    return {
        "partial_frames": len(by_stamp) - complete_count,
        "complete_frames_with_other_targets": complete_count - len(matching),
        "matching_frames": len(matching),
        "first_100_ms": controller_edge(matching, start, min(start + EDGE_WINDOW_NS, end)),
        "last_100_ms": controller_edge(matching, max(start, end - EDGE_WINDOW_NS), end),
    }


def controller_edge(frames, start, end):
    selected = [
        frame for frame in frames
        if all(start <= state["received_unix_ns"] <= end for state in frame.values())
    ]
    states = [state for frame in selected for state in frame.values()]
    return {
        "frames": len(selected),
        "peak_abs_velocity_rad_s": max((abs(state["velocity_rad_s"]) for state in states), default=None),
        "peak_abs_requested_effort_nm": max((abs(state["effort_request_nm"]) for state in states), default=None),
        "last_max_abs_velocity_rad_s": max(
            (abs(state["velocity_rad_s"]) for state in selected[-1].values()), default=None,
        ) if selected else None,
    }


def body_excursion(samples):
    if len(samples) < 2:
        return None
    origin = samples[0]["pose"]
    return 100 * max(
        math.hypot(pose["x_m"] - origin["x_m"], pose["y_m"] - origin["y_m"])
        for pose in (sample["pose"] for sample in samples)
    )


def yaw_excursion(samples):
    if len(samples) < 2:
        return None
    origin = samples[0]["pose"]["yaw_rad"]
    deltas = (sample["pose"]["yaw_rad"] - origin for sample in samples)
    return max(abs(math.atan2(math.sin(delta), math.cos(delta))) for delta in deltas)


def world_pose_rows(path):
    if not path.is_file():
        return None
    samples = [json.loads(line) for line in path.read_text().splitlines()]
    if len({(pose["model"], pose["model_id"]) for pose in samples}) != 1:
        raise ValueError("Expected one original top-level Gazebo model in the stamped pose stream")
    if any(a["sim_stamp_ns"] >= b["sim_stamp_ns"] for a, b in zip(samples, samples[1:])):
        raise ValueError("Stamped world pose simulation timestamps must strictly increase")
    return samples


def stamped_excursion(world, states, publication, native):
    end_ns = round(native["window_end"]["receivedAtMs"] * NANOSECONDS_PER_MS)
    targets = publication["joint_positions_rad"]
    frames = received_controller_frames(states, targets, publication["published_unix_ns"], end_ns)
    matching = match_complete_targets(frames, targets)
    if not matching:
        return {"status": "complete_target_frame_unavailable"}
    target_stamp, frame = matching[0]
    stamps = [pose["sim_stamp_ns"] for pose in world]
    index = bisect_left(stamps, target_stamp)
    exact = index < len(stamps) and stamps[index] == target_stamp
    before, after = (index if exact else index - 1), index
    result = {
        "first_complete_target_sim_stamp_ns": target_stamp,
        "first_complete_target_latest_receipt_unix_ns": max(state["received_unix_ns"] for state in frame.values()),
    }
    if not 0 <= before <= after < len(stamps) or stamps[after] - stamps[before] > MAX_STAMP_BRACKET_NS:
        return {**result, "status": "bounded_model_pose_bracket_unavailable"}
    poses = [pose for pose in world[after:] if pose["received_unix_ns"] <= end_ns]
    if len(poses) < 2:
        return {**result, "status": "insufficient_post_target_model_poses"}
    largest_gap = max(b["sim_stamp_ns"] - a["sim_stamp_ns"] for a, b in zip(poses, poses[1:]))
    return {
        **result,
        "status": "observed" if largest_gap <= MAX_STAMP_BRACKET_NS else "observed_with_pose_gaps",
        "before": world[before],
        "after": world[after],
        "last": poses[-1],
        "pose_bracket_ms": (stamps[after] - stamps[before]) / NANOSECONDS_PER_MS,
        "largest_post_match_gap_ms": largest_gap / NANOSECONDS_PER_MS,
        "model_samples": len(poses),
        "body_peak_post_match_cm": body_excursion(poses),
    }


def split_endpoint(native, first_matching_pose):
    before, end = native["before_ack"], native["window_end"]
    if not before or not end or not before["receivedAtMs"] <= first_matching_pose["receivedAtMs"] <= end["receivedAtMs"]:
        return None
    net = [end["pose"][key] - before["pose"][key] for key in ("x_m", "y_m")]
    distance = math.hypot(*net)
    if distance == 0:
        return None
    earlier = [first_matching_pose["pose"][key] - before["pose"][key] for key in ("x_m", "y_m")]
    projected = 100 * sum(a * b for a, b in zip(earlier, net)) / distance
    ack_ms = datetime.fromisoformat(native["acknowledged_at"]).timestamp() * 1000
    return {
        "before_target_match_pose_projected_cm": projected,
        "after_target_match_pose_projected_cm": distance * 100 - projected,
        "start_pose_ms_from_ack": before["receivedAtMs"] - ack_ms,
        "target_match_pose_ms_from_ack": first_matching_pose["receivedAtMs"] - ack_ms,
        "end_pose_ms_from_ack": end["receivedAtMs"] - ack_ms,
    }


def target_receipts(joints, publication_ns):
    receipts = [row["first_matching_state"]["received_unix_ns"] for row in joints]
    stamps = [row["first_matching_state"]["sim_stamp_ns"] for row in joints]
    return {
        "first_ms_after_publication": (min(receipts) - publication_ns) / NANOSECONDS_PER_MS,
        "last_ms_after_publication": (max(receipts) - publication_ns) / NANOSECONDS_PER_MS,
        "receipt_span_ms": (max(receipts) - min(receipts)) / NANOSECONDS_PER_MS,
        "simulation_stamp_span_ms": (max(stamps) - min(stamps)) / NANOSECONDS_PER_MS,
    }


def publication_checkpoint(publication, callback, states, samples, native, cutoff_ns):
    published_ns = publication["published_unix_ns"]
    ack_ms = datetime.fromisoformat(native["acknowledged_at"]).timestamp() * 1000
    targets = publication["joint_positions_rad"]
    accepted = publication.get("accepted_pulse_monotonic_by_joint") or {}
    result = {
        "sdk_snapshot_sequence": publication["sdk_snapshot_sequence"],
        "publication_ms_from_ack": published_ns / NANOSECONDS_PER_MS - ack_ms,
        "callback_return_to_publication_ms": (published_ns - callback["callback_returned_unix_ns"]) / NANOSECONDS_PER_MS,
        "joint_writes_after_callback": sum(stamp > callback["callback_returned_monotonic"] for stamp in accepted.values()),
        "joint_writes_observed": len(accepted),
    }
    if accepted:
        latest_pulse = max(accepted.values())
        result.update(
            latest_pulse_ms_from_callback_return=(latest_pulse - callback["callback_returned_monotonic"]) * 1000,
            latest_pulse_to_publication_ms=(publication["published_monotonic"] - latest_pulse) * 1000,
        )
    frames = received_controller_frames(states, targets, published_ns, cutoff_ns)
    matches = match_complete_targets(frames, targets)
    if not matches:
        return {**result, "status": "complete_target_frame_unavailable"}
    stamp, frame = matches[0]
    received_ns = max(state["received_unix_ns"] for state in frame.values())
    result.update(
        first_complete_target_sim_stamp_ns=stamp,
        publication_to_controller_ms=(received_ns - published_ns) / NANOSECONDS_PER_MS,
    )
    end_ns = round(native["window_end"]["receivedAtMs"] * NANOSECONDS_PER_MS)
    pose = next((sample for sample in samples if received_ns <= sample["received_unix_ns"] <= end_ns), None)
    if pose is None:
        return {**result, "status": "post_match_pose_unavailable"}
    boundary = split_endpoint(native, {"receivedAtMs": pose["received_unix_ns"] / NANOSECONDS_PER_MS,
                                       "pose": pose["pose"]})
    return {**result, "status": "observed" if boundary else "endpoint_projection_unavailable",
            "endpoint_projection": boundary}


def stop_timeline(timing, states, samples, native):
    if not timing or not timing.get("publication") or not native.get("window_end"):
        return {"status": "stop_timing_unavailable"}
    callback = timing["callback"]
    first = timing["publication"]
    end_ns = round(native["window_end"]["receivedAtMs"] * NANOSECONDS_PER_MS)
    publications = {name: timing.get(key) for name, key in STOP_PUBLICATIONS.items()}
    observed = [row for row in publications.values() if row is not None]
    if any(row["stop_count"] != callback["stop_count"] or row["sdk_session"] != first["sdk_session"]
           for row in observed):
        raise ValueError("Stop timeline has mismatched SDK session or counter")
    stages = {}
    for name, publication in publications.items():
        if publication is None:
            stages[name] = {"status": "publication_unavailable"}
            continue
        later = [row["published_unix_ns"] - 1 for row in observed
                 if row["published_unix_ns"] > publication["published_unix_ns"]]
        stages[name] = publication_checkpoint(publication, callback, states, samples, native, min([end_ns, *later]))
    halt_ms = timing.get("relayHaltMs")
    entered_ms = callback["callback_entered_unix_ns"] / NANOSECONDS_PER_MS
    return {
        "status": "recorded",
        "sdk_stop_count": callback["stop_count"],
        "callback_cause": callback["cause"],
        "relay_halt_to_callback_ms": entered_ms - halt_ms if halt_ms is not None else None,
        "callback_wall_ms": (callback["callback_returned_unix_ns"] - callback["callback_entered_unix_ns"]) / NANOSECONDS_PER_MS,
        "publications": stages,
    }


def analyze(run):
    results = json.loads((run / "drive-loss-results.json").read_text())
    profile = json.loads((run / "simulators/alpha/profile.json").read_text())
    tolerance = profile["joint_ready_tolerance_rad"]
    samples = [json.loads(line) for line in (run / "gazebo-pose.jsonl").read_text().splitlines()]
    world = world_pose_rows(run / "gazebo-world-pose.jsonl")
    # The browser converts receipt nanoseconds to a JS Number before division.
    indices = {float(sample["received_unix_ns"]) / NANOSECONDS_PER_MS: i for i, sample in enumerate(samples)}
    batches = [sample["controller_feedback"] for sample in samples if "controller_feedback" in sample]
    states = [state for batch in batches for state in batch["states"]]
    windows = []
    for stage in results["stages"]:
        native = stage.get("native_pose_window")
        if not native:
            continue
        controller = stage.get("controller_evidence") or {}
        motion = controller.get("motion_after_last_first_match")
        window = {
            "case": stage["name"],
            "native_endpoint_cm": native["observed_pre_ack_to_end_cm"],
            "native_endpoint_yaw_rad": native.get("observed_pre_ack_to_end_yaw_rad"),
            "native_post_ack_peak_yaw_rad": native.get("observed_peak_post_ack_yaw_rad"),
            "stop_timeline": stop_timeline(stage.get("sdk_stop_timing"), states, samples, native),
        }
        if motion and motion["sampled_poses"] >= 2:
            publication = stage["sdk_stop_timing"]["latestChangedPublication"]
            targets = publication["joint_positions_rad"]
            first, last = (
                indices[motion[boundary]["receivedAtMs"]]
                for boundary in ("first_pose", "last_pose")
            )
            included = samples[first:last + 1]
            if len(included) != motion["sampled_poses"]:
                raise ValueError(f"Raw pose window does not match the browser record for {stage['name']}")
            start, end = included[0]["received_unix_ns"], included[-1]["received_unix_ns"]
            early = [sample for sample in included if sample["received_unix_ns"] <= start + EDGE_WINDOW_NS]
            tail_start = max(start, end - EDGE_WINDOW_NS)
            tail = [sample for sample in included if sample["received_unix_ns"] >= tail_start]
            position = position_summary(included, targets, tolerance, start, end)
            effort = controller_frames(states, targets, start, end)
            complete = position["snapshots"] >= 2 and effort["matching_frames"] >= 2
            window.update(
                status="observed" if complete else "joint_feedback_incomplete",
                body_peak_after_controller_match_cm=motion["observed_peak_cm"],
                yaw_peak_after_controller_match_rad=yaw_excursion(included),
                early_body_excursion_cm=body_excursion(early),
                early_body_samples=len(early),
                tail_body_excursion_cm=body_excursion(tail),
                tail_yaw_excursion_rad=yaw_excursion(tail),
                tail_body_samples=len(tail),
                endpoint_projection=split_endpoint(native, motion["first_pose"]),
                target_receipts=target_receipts(controller["joints"], publication["published_unix_ns"]),
                position_feedback=position,
                tail_position_feedback=position_summary(included, targets, tolerance, tail_start, end),
                effort_feedback=effort,
            )
            if world is not None:
                window["stamped_world_pose"] = stamped_excursion(world, states, publication, native)
        else:
            window["status"] = "changed_target_window_unavailable"
        windows.append(window)
    return {
        "direction": results.get("direction", "forward"),
        "speed_cm_s": results["requested_joystick_speed_cm_s"],
        "readiness_tolerance_rad": tolerance,
        "controller_probe_discarded": max((batch["discarded"] for batch in batches), default=None),
        "stop_windows": windows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    print(json.dumps(analyze(parser.parse_args().run), indent=2))
