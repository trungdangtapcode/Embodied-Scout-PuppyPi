"""Match bridge halt requests and receive failures to the original SDK trace."""

import argparse
import json
from pathlib import Path


def json_rows(path, compose_log=False):
    if not path.exists():
        return
    with path.open() as source:
        for line in source:
            if compose_log:
                line = line.partition("|")[2].lstrip()
                if not line.startswith("{"):
                    continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                if not compose_log:
                    raise


def cgroup_window(samples, start, end):
    if start is None:
        return None
    before = next((row for row in reversed(samples) if row["read_finished_monotonic"] <= start), None)
    after = next((row for row in samples if row["read_started_monotonic"] >= end), None)
    if before is None or after is None:
        return None
    return {
        "read_started_monotonic": before["read_started_monotonic"],
        "read_finished_monotonic": after["read_finished_monotonic"],
        "cgroups": {
            service: {
                "quota": before["cgroups"][service]["cpu_max"],
                **{
                    key: state["cpu_stat"][key] - before["cgroups"][service]["cpu_stat"][key]
                    for key in ("nr_throttled", "throttled_usec")
                },
            }
            for service, state in after["cgroups"].items()
        },
    }


def report_failure(bridge, guest, cgroups):
    sent = bridge["request_sent_monotonic"]
    marks = bridge["marks"]
    began = marks.get("receive_started")
    completed = marks.get("frame_complete")
    failure = marks["failure"]
    guest_timing = guest["times"] if guest else {}
    guest_response_sent = guest_timing.get("response_send_completed")
    if guest_response_sent is None and guest and guest.get("error") is None and "response_encoded" in guest_timing:
        # Older captures sampled the successful send indirectly at logger entry.
        guest_response_sent = guest_timing["end"]
    guest_cpu = guest["thread_cpu"] if guest else {}
    guest_header = guest_timing.get("header_read")
    guest_end = guest_timing.get("end")
    return {
        "deadline_monotonic": bridge["deadline_monotonic"],
        "stage": bridge["stage"],
        "guest": guest,
        "phase_ms_after_bridge_send": {
            phase: 1000 * (mark["monotonic"] - sent) for phase, mark in marks.items()
        } if sent is not None else {},
        "guest_ms_after_bridge_send": {
            phase: 1000 * (mark - sent) for phase, mark in guest_timing.items()
        } if sent is not None else {},
        "guest_header_to_request_end_ms": (
            1000 * (guest_end - guest_header) if guest_header is not None and guest_end is not None else None
        ),
        "guest_header_to_request_end_thread_cpu_ms": (
            1000 * (guest_cpu["end"] - guest_cpu["header_read"])
            if "header_read" in guest_cpu and "end" in guest_cpu else None
        ),
        "guest_send_ms_before_deadline": (
            1000 * (bridge["deadline_monotonic"] - guest_response_sent)
            if guest_response_sent is not None else None
        ),
        "guest_send_to_complete_frame_ms": (
            1000 * (completed["monotonic"] - guest_response_sent)
            if completed and guest_response_sent is not None else None
        ),
        "receiver_cpu_ms_until_failure": (
            (failure["thread_cpu_ns"] - began["thread_cpu_ns"]) / 1_000_000 if began else None
        ),
        "receiver_schedule_delta": bridge["receiver_schedule_delta"],
        "cgroup_samples_around_rpc": cgroup_window(cgroups, sent, failure["monotonic"]),
    }


def report_halt_requests(run, guests):
    report = run / "drive-loss-results.json"
    if not report.is_file():
        return []
    matches = []
    for stage in json.loads(report.read_text())["stages"]:
        stop = stage.get("sdk_stop_timing")
        if not stop:
            continue
        publication = stop["publication"]
        bridge = publication.get("halt_rpc")
        row = {"case": stage["name"], "stop_count": publication["stop_count"]}
        matches.append(row)
        if bridge is None:
            row["status"] = "bridge_halt_trace_unavailable"
            continue
        deadline = bridge["deadline_monotonic"]
        sent = bridge["request_sent_monotonic"]
        halt_ms = stop.get("relayHaltMs")
        row.update(
            deadline_monotonic=deadline,
            relay_halt_to_rpc_start_ms=(bridge["rpc_started_unix_ns"] / 1_000_000 - halt_ms
                                       if halt_ms is not None else None),
            decoded_ms_after_bridge_send=1000 * (bridge["marks"]["decoded"]["monotonic"] - sent),
        )
        guest = guests.get(deadline)
        if guest is None:
            row["status"] = "guest_halt_trace_unavailable"
            continue
        if (guest.get("force_halt") is not True or guest.get("error") is not None or
                guest.get("result_sequence") != publication["sdk_snapshot_sequence"] or
                guest.get("result_stop_count") != publication["stop_count"] or
                bridge["sdk_snapshot_sequence"] != publication["sdk_snapshot_sequence"]):
            row["status"] = "halt_trace_identity_mismatch"
            continue
        times = guest["times"]
        row.update(
            status="matched",
            guest_header_ms_after_bridge_send=1000 * (times["header_read"] - sent),
            guest_lock_wait_ms=1000 * (times["request_lock_enter"] - times["payload_read"]),
            callback_return_ms_after_bridge_send=1000 * (stop["callback"]["callback_returned_monotonic"] - sent),
            guest_socket_reply_ms_after_bridge_send=1000 * (times["response_send_completed"] - sent),
            publication_ms_after_bridge_decode=1000 * (publication["published_monotonic"] - bridge["marks"]["decoded"]["monotonic"]),
        )
    return matches


def analyze(run):
    events = list(json_rows(run / "alpha.log", compose_log=True))
    cgroups = list(json_rows(run / "alpha-cgroup-cpu.jsonl"))
    guests = {
        row["deadline_monotonic"]: row
        for row in events
        if row.get("event") in ("sdk_rpc_timing", "sdk_rpc_previous_response") and row.get("deadline_monotonic") is not None
    }
    return {
        "run": str(run),
        "scope": "observed bridge userspace and guest socket timings on a shared host",
        "failures": [
            report_failure(row, guests.get(row["deadline_monotonic"]), cgroups)
            for row in events if row.get("event") == "sdk_bridge_receive_failed"
        ],
        "halt_requests": report_halt_requests(run, guests),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    print(json.dumps(analyze(parser.parse_args().run), indent=2))
