"""Align sampled Gazebo contacts with the recorded controller Stop windows."""

import argparse
from bisect import bisect_left
from collections import Counter
from datetime import datetime
import json
import math
from pathlib import Path
import re
from statistics import median


FLOOR = "ground_plane::link::collision"
FOOT = re.compile(r"([lr][fb])_link3_collision(?:_\d+)?$")
MAX_PAIR_GAP_NS = 15_000_000


def sample_contacts(samples):
    feet = Counter()
    objects = Counter()
    supported = 0
    other_floor_pairs = 0
    incomplete_forces = 0
    largest_force_sum = None
    for sample in samples:
        support = set()
        forces = []
        for pair in sample["pairs"]:
            if pair["other_collision"] != FLOOR:
                objects[pair["other_collision"]] += 1
                continue
            foot = FOOT.search(pair["robot_collision"])
            if not foot:
                other_floor_pairs += 1
                continue
            support.add(foot[1])
            if pair["robot_force_link_n"] is None:
                incomplete_forces += 1
            else:
                forces.append(math.hypot(*pair["robot_force_link_n"]))
        feet.update(support)
        supported += bool(support)
        if forces:
            largest_force_sum = max(largest_force_sum or 0, sum(forces))
    return {
        "observations": len(samples),
        "observations_with_foot_floor_contact": supported,
        "floor_contact_observations_by_foot": dict(sorted(feet.items())),
        "other_floor_pairs": other_floor_pairs,
        "other_robot_collision_pairs": dict(sorted(objects.items())),
        "foot_floor_pairs_missing_wrench": incomplete_forces,
        "peak_sampled_sum_of_foot_force_magnitudes_n": largest_force_sum,
    }


def foot_samples(run):
    path = run / "gazebo-pose.jsonl"
    if not path.exists():
        return [], None
    batches = [
        batch for line in path.read_text().splitlines()
        if (batch := json.loads(line).get("foot_kinematics")) is not None
    ]
    states = sorted(
        (state for batch in batches for state in batch["states"]),
        key=lambda state: state["received_unix_ns"],
    )
    return states, max((batch["discarded"] for batch in batches), default=None)


def horizontal_speed_cm_s(point, link):
    dx, dy, dz = (p - o for p, o in zip(point, link["origin_world_m"]))
    wx, wy, wz = link["angular_world_rad_s"]
    vx, vy, _ = link["linear_world_m_s"]
    return 100 * math.hypot(vx + wy * dz - wz * dy, vy + wz * dx - wx * dz)


def sampled_floor_speeds(contacts, states):
    stamps = [state["received_unix_ns"] for state in states]
    points, estimates = 0, []
    for contact in contacts:
        received = contact["received_unix_ns"]
        index = bisect_left(stamps, received)
        candidates = states[max(0, index - 1):index + 1]
        nearest = min(candidates, key=lambda state: abs(state["received_unix_ns"] - received), default=None)
        if nearest is None:
            links = {}
        else:
            gap = abs(nearest["received_unix_ns"] - received)
            links = nearest["links"] if gap <= MAX_PAIR_GAP_NS else {}
        for pair in contact["pairs"]:
            collision = pair["robot_collision"]
            if pair["other_collision"] != FLOOR or not FOOT.search(collision):
                continue
            points += len(pair["points_world_m"])
            link = links.get(collision.rsplit("::", 1)[0])
            if link is not None:
                estimates.extend({
                    "speed_cm_s": horizontal_speed_cm_s(point, link),
                    "collision": collision,
                    "point_world_m": point,
                    "contact_sim_stamp_ns": contact["sim_stamp_ns"],
                    "contact_received_unix_ns": received,
                    "link_received_unix_ns": nearest["received_unix_ns"],
                    "receipt_gap_ms": gap / 1_000_000,
                } for point in pair["points_world_m"])
    speeds = sorted(row["speed_cm_s"] for row in estimates)
    return {
        "floor_contact_points": points,
        "matched_points": len(estimates),
        "unmatched_points": points - len(estimates),
        "median_speed_cm_s": median(speeds) if speeds else None,
        "p95_speed_cm_s": speeds[math.ceil(0.95 * len(speeds)) - 1] if speeds else None,
        "peak_estimate": max(estimates, key=lambda row: row["speed_cm_s"], default=None),
        "max_receipt_gap_ms": max((row["receipt_gap_ms"] for row in estimates), default=None),
    }


def contact_window(rows, start_ns, end_ns, foot_states=None):
    samples = [row for row in rows if start_ns <= row["received_unix_ns"] <= end_ns]
    stamps = [row["received_unix_ns"] for row in samples]
    summary = {
        "start_unix_ns": start_ns,
        "end_unix_ns": end_ns,
        "first_receipt_after_start_ms": (stamps[0] - start_ns) / 1_000_000 if stamps else None,
        "last_receipt_before_end_ms": (end_ns - stamps[-1]) / 1_000_000 if stamps else None,
        "largest_receipt_gap_ms": max(
            ((right - left) / 1_000_000 for left, right in zip(stamps, stamps[1:])),
            default=None,
        ),
        **sample_contacts(samples),
    }
    if foot_states is not None:
        summary["foot_floor_point_speed"] = sampled_floor_speeds(samples, foot_states)
    return summary


def analyze(run):
    results = json.loads((run / "drive-loss-results.json").read_text())
    source = results.get("contact_source", "global")
    rows = sorted(
        (json.loads(line) for line in (run / "gazebo-contacts.jsonl").read_text().splitlines()),
        key=lambda sample: sample["received_unix_ns"],
    )
    if source == "ground-plane" and any(pair["other_collision"] != FLOOR for row in rows for pair in row["pairs"]):
        raise ValueError("The scoped ground-plane stream includes an unexpected collision")
    states, discarded = foot_samples(run)
    windows = []
    for stage in results["stages"]:
        native = stage.get("native_pose_window")
        controller = stage.get("controller_evidence")
        if not native or not controller:
            continue
        latest = (stage.get("sdk_stop_timing") or {}).get("latestChangedPublication")
        match_delay_ms = controller["all_targets_seen_ms_after_publication"]
        if latest is None or match_delay_ms is None:
            windows.append({"case": stage["name"], "status": "controller_target_match_unavailable"})
            continue
        after_ns = latest["published_unix_ns"] + round(match_delay_ms * 1_000_000)
        end_ns = round(datetime.fromisoformat(native["acknowledged_at"]).timestamp() * 1_000_000_000) + 500_000_000
        contacts = contact_window(rows, after_ns, end_ns)
        motion = controller["motion_after_last_first_match"]
        first_pose, last_pose = motion["first_pose"], motion["last_pose"]
        motion_contacts = None
        if motion["sampled_poses"] >= 2:
            motion_contacts = contact_window(
                rows, round(first_pose["receivedAtMs"] * 1_000_000),
                round(last_pose["receivedAtMs"] * 1_000_000),
                foot_states=states if discarded is not None else None,
            )
        windows.append({
            "case": stage["name"],
            "status": "observed" if contacts["observations"] else "contact_samples_unavailable",
            "last_first_controller_match_unix_ns": after_ns,
            "window_end_unix_ns": end_ns,
            "native_endpoint_cm": native["observed_pre_ack_to_end_cm"],
            "body_peak_after_controller_match_cm": motion["observed_peak_cm"],
            "body_poses_after_controller_match": motion["sampled_poses"],
            "contact_during_sampled_body_motion": motion_contacts,
            **contacts,
        })

    failure = results.get("failure")
    return {
        "scope": "sampled Gazebo ODE robot-side contacts; force magnitudes are not net world-frame force",
        "contact_source": source,
        "run": str(run),
        "requested_speed_cm_s": results.get("requested_joystick_speed_cm_s"),
        "original_test_failure_step": failure["step"] if failure else None,
        "capture": sample_contacts(rows),
        "foot_link_capture": {
            "states": len(states),
            "discarded": discarded,
            "max_allowed_receipt_gap_ms": MAX_PAIR_GAP_NS / 1_000_000,
        } if discarded is not None else None,
        "stop_windows": windows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    print(json.dumps(analyze(parser.parse_args().run), indent=2))
