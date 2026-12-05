"""Bounded diagnostic evidence. Never authorizes or alters a motion command."""

from collections import OrderedDict, deque
from copy import deepcopy
from dataclasses import asdict
import hashlib
import math
import time


def command_record(command):
    # Native adapters can carry authority epochs in an internal description.
    # Diagnostic exports need numeric command fields, never that authority.
    return {key: value for key, value in asdict(command).items() if key != "description"}


class ControlTrace:
    """Access is serialized by the runtime lock; no I/O or cross-device clocks."""

    def __init__(self, settings):
        self.records = OrderedDict()
        self.capacity = settings.control_trace_capacity
        self.measurement_gap_s = settings.command_lease_s
        self.shift_threshold_cm = settings.diagnostic_shift_threshold_m * 100
        self.yaw_threshold_deg = math.degrees(settings.diagnostic_yaw_threshold_rad)
        self.observations = deque(maxlen=settings.control_observation_capacity)
        self.rejections = deque(maxlen=self.capacity)
        self.ack_samples = deque(maxlen=settings.control_observation_capacity)
        self.observations_replaced = 0
        self.traces_replaced = 0
        self.ack_samples_replaced = 0
        self.rejections_replaced = 0

    def accept(self, owner, payload, command, motion=None):
        epoch_key = hashlib.sha256(payload["epoch"].encode()).hexdigest()[:12]
        ident = payload.get("intent_id") or f"legacy:{epoch_key}:{payload['sequence']}"
        key = (owner, payload["epoch"], ident)
        now = time.monotonic()
        if key not in self.records:
            self.records[key] = {
                "intent_id": ident, "owner": owner,
                "command_session_id": epoch_key,
                "accepted_monotonic": now, "accepted_unix_ns": time.time_ns(),
                "command": command_record(command), "last_sequence": payload["sequence"],
                "last_ack_sequence": None, "first_adapter_ack_ms": None,
                "host_to_adapter_ack_ms": None, "rejected": None,
                "motion_origin": deepcopy(motion), "measured_shift_cm": None,
                "measured_yaw_delta_deg": None, "motion_observed_after_ms": None,
                "first_motion_threshold_ms": None, "first_motion_sample_unix_ms": None,
                "heartbeat_count": 0, "epoch": payload["epoch"],
            }
            while len(self.records) > self.capacity:
                self.records.popitem(last=False)
                self.traces_replaced += 1
        record = self.records[key]
        record.update(last_sequence=payload["sequence"], last_accepted_monotonic=now,
                      command=command_record(command))
        record["heartbeat_count"] += 1
        return (owner, ident, payload["epoch"], payload["sequence"], now)

    def observe_watchdog_expiry(self, token, deadline, observed):
        if token is None:
            return
        owner, ident, epoch, sequence, _ = token
        record = self.records.get((owner, epoch, ident))
        if record is not None and record["last_sequence"] == sequence:
            record["watchdog_expiry"] = {
                "sequence": sequence,
                "lease_deadline_monotonic": deadline,
                "watchdog_observed_monotonic": observed,
                "watchdog_observed_unix_ns": time.time_ns(),
            }

    def acknowledge(self, token):
        if token is None:
            return
        owner, ident, epoch, sequence, accepted = token
        record = self.records.get((owner, epoch, ident))
        if record is None or record["epoch"] != epoch:
            return
        if record["last_ack_sequence"] is not None and sequence <= record["last_ack_sequence"]:
            return
        now = time.monotonic()
        record.update(last_ack_sequence=sequence, host_to_adapter_ack_ms=(now - accepted) * 1000)
        if len(self.ack_samples) == self.ack_samples.maxlen:
            self.ack_samples_replaced += 1
        self.ack_samples.append({"intent_id": ident, "sequence": sequence,
                                 "host_to_adapter_ack_ms": (now - accepted) * 1000,
                                 "host_monotonic": now})
        if record["first_adapter_ack_ms"] is None:
            record["first_adapter_ack_ms"] = (now - record["accepted_monotonic"]) * 1000

    def reject(self, owner, payload, code, message, control_reason=None):
        if len(self.rejections) == self.rejections.maxlen:
            self.rejections_replaced += 1
        self.rejections.append({"intent_id": payload.get("intent_id"),
                                "sequence": payload.get("sequence"), "code": code,
                                "message": message[:1000], "received_unix_ns": time.time_ns(),
                                "control_reason": control_reason})
        record = self.records.get((owner, payload.get("epoch"), payload.get("intent_id")))
        if record is not None:
            record["rejected"] = {"code": code, "message": message}

    def observe_motion(self, motion):
        if not motion or not motion.get("fresh"):
            return
        for record in self.records.values():
            origin = record["motion_origin"]
            if (not origin or not origin.get("fresh") or
                    origin.get("session_id") != motion.get("session_id") or
                    motion["received_unix_ns"] <= record["accepted_unix_ns"]):
                continue
            # Only an ongoing held intent is measured. A later intent cannot
            # attribute future simulator motion to an old reference command.
            if time.monotonic() - record["last_accepted_monotonic"] > self.measurement_gap_s:
                continue
            a, b = origin["pose"], motion["pose"]
            record["measured_shift_cm"] = math.hypot(b["x_m"] - a["x_m"], b["y_m"] - a["y_m"]) * 100
            yaw = b["yaw_rad"] - a["yaw_rad"]
            record["measured_yaw_delta_deg"] = math.degrees(math.atan2(math.sin(yaw), math.cos(yaw)))
            record["motion_observed_after_ms"] = (time.monotonic() - record["accepted_monotonic"]) * 1000
            if (record["first_motion_threshold_ms"] is None and
                    (record["measured_shift_cm"] >= self.shift_threshold_cm or
                     abs(record["measured_yaw_delta_deg"]) >= self.yaw_threshold_deg)):
                record["first_motion_threshold_ms"] = record["motion_observed_after_ms"]
                record["first_motion_sample_unix_ms"] = motion["received_unix_ns"] / 1_000_000

    def latest(self, owner):
        for (record_owner, _, _), record in reversed(self.records.items()):
            if record_owner == owner:
                return {key: deepcopy(value) for key, value in record.items()
                        if key not in {"owner", "epoch", "motion_origin"}}
        return None

    def report(self, observation):
        if len(self.observations) == self.observations.maxlen:
            self.observations_replaced += 1
        self.observations.append({"received_unix_ns": time.time_ns(), **observation})

    def export(self):
        return {"schema_version": 2, "scope": "bounded_diagnostics_not_motion_authority",
                "clocks": "host_monotonic_stages;client_reported_monotonic_durations;no_cross_device_subtraction",
                "motion_event_definition": {"shift_cm": self.shift_threshold_cm, "yaw_deg": self.yaw_threshold_deg,
                    "meaning": "first_host_observed_threshold_crossing;sampled_diagnostic_not_physical_onset"},
                "traces_replaced": self.traces_replaced,
                "observations_replaced": self.observations_replaced,
                "ack_samples_replaced": self.ack_samples_replaced,
                "rejections_replaced": self.rejections_replaced,
                "traces": [{k: deepcopy(v) for k, v in r.items() if k not in {"owner", "epoch"}}
                           for r in self.records.values()],
                "client_observations": list(self.observations), "rejections": list(self.rejections),
                "adapter_ack_samples": list(self.ack_samples)}
