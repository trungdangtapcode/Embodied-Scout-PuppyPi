"""Summarize real archived Telemetry browser checkpoints without contacting Scout."""

import argparse
import json
from pathlib import Path
from statistics import median


def summarize(report):
    initial = report.get("initial", {})
    observations = report["observations"]
    quota = report.get("quota", {})
    closed = quota.get("session")
    recovery = report.get("recovery", {})
    last = observations[-1] if observations else None
    preceding = observations[:-1] if closed else observations
    pairs = list(zip(observations, observations[1:]))
    advancing_pairs = sum(
        before["live_stream"] == after["live_stream"] == initial.get("stream")
        and before["camera"] != after["camera"]
        and after["server_sample_ns"] > before["server_sample_ns"]
        and after["painted_sample_ns"] > before["painted_sample_ns"]
        for before, after in pairs
        if all(row[field] for row in (before, after)
               for field in ("painted_sample_ns", "server_sample_ns", "camera"))
    )
    recent_rates = [
        (after["bytes"] - before["bytes"]) / (after["elapsed_s"] - before["elapsed_s"])
        for before, after in pairs[-8:] if after["elapsed_s"] > before["elapsed_s"]
    ]
    rate = median(recent_rates) if recent_rates else None
    target = initial.get("quota")
    remaining = None
    if last and target is not None and closed is None and rate is not None and rate > 0:
        remaining = max(0, target - last["bytes"]) / rate
    return {
        "quota_bytes": target,
        "recording_id": initial.get("session"),
        "observation_count": len(observations),
        "latest_observation": last,
        "observed_streams": sorted({row["live_stream"] for row in observations if row["live_stream"]}),
        "poll_intervals_with_advancing_live_and_paint": advancing_pairs,
        "poll_intervals": len(pairs),
        "live_errors_at_polls": [row["live_error"] for row in observations if row["live_error"]],
        "queue_peak": max((row["queue_max_depth"] for row in observations), default=None),
        "max_dropped_before_quota_poll": max((row["dropped"] for row in preceding), default=None),
        "recent_median_bytes_per_second": rate,
        "estimated_seconds_remaining_at_last_poll": remaining,
        "closed_bytes": closed["bytes"] if closed else None,
        "writer_seconds": (closed["ended_ns"] - closed["started_ns"]) / 1e9 if closed else None,
        "drops_at_closure": closed["dropped"] if closed else None,
        "live_at_quota": quota.get("live"),
        "live_after_recovery": recovery.get("live"),
        "retained_jpeg_matches": recovery["sha256"] == initial.get("sha256") if "sha256" in recovery else None,
        "retained_actions": report.get("retainedActions"),
        "new_recording": recovery.get("newRecording"),
        "reported_failure": report.get("failure"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    args = parser.parse_args()
    try:
        result = summarize(json.loads(args.checkpoint.read_bytes()))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Could not read the Telemetry checkpoint: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
