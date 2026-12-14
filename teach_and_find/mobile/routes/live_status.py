"""Backpressure and the compact Field Console view of a live robot status."""

from __future__ import annotations

from dataclasses import dataclass, field


def _pick(data: dict, fields: tuple[str, ...]) -> dict:
    return {key: data[key] for key in fields if key in data}


def console_status(status: dict) -> dict:
    """Project the UI contract without mutating the full /state diagnostic."""
    camera = status["camera"]
    provenance = _pick(camera.get("provenance") or {}, ("camera_id", "session_id"))
    result = {**status, "camera": {**camera, "provenance": provenance}, "events": status["events"][:8]}
    simulation = status.get("simulation")
    if simulation:
        details = _pick(simulation, (
            "backend", "method", "physical_model", "chassis_collision", "camera_model",
            "ready", "fault", "readiness", "recovery", "control_failure_context",
        ))
        backend = simulation.get("backend_status") or {}
        details["backend_status"] = _pick(backend, (
            "profile", "profile_key", "callback", "last_rpc_timeout", "last_clock_fault",
        ))
        if backend.get("servo_policy"):
            details["backend_status"]["servo_policy"] = _pick(backend["servo_policy"], ("method",))
        result["simulation"] = details
    return result


@dataclass
class LiveStatusWindow:
    """One socket, no queued snapshots. Only newer clients send receipts.

    Older clients continue receiving the full diagnostic. A receipt frees
    space for a fresh status, never a control lease or a motion response.
    """

    tick: float
    capacity: int = 3
    sent: int = 0
    seen: int = 0
    due: float = 0.0
    pending: dict[int, float] = field(default_factory=dict)
    round_trip_ms: float | None = None

    def accept(self, sequence: int, now: float) -> None:
        if type(sequence) is int and self.seen < sequence <= self.sent:
            self.seen = sequence
            started = self.pending.get(sequence)
            if started is not None:
                self.round_trip_ms = (now - started) * 1000
            self.pending = {seq: stamp for seq, stamp in self.pending.items() if seq > sequence}

    def delay(self, now: float) -> float:
        if self.seen and self.sent - self.seen >= self.capacity:
            return self.tick
        return max(0.0, self.due - now)

    def snapshot(self, status: dict, now: float) -> dict:
        self.sent += 1
        self.due = now + self.tick
        # Browsers predating status_seen never acknowledge. Keep timing data
        # bounded even during connection setup or with legacy clients.
        self.pending[self.sent] = now
        if len(self.pending) > self.capacity:
            self.pending.pop(next(iter(self.pending)))
        selected = console_status(status) if self.seen else status
        return {"type": "status", "status_seq": self.sent, "status_rtt_ms": self.round_trip_ms, **selected}
