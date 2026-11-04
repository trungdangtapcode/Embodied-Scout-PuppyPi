"""Bounded current diagnostics, independent of archive I/O and motion ownership."""

from collections import deque
import json
import queue
import sys
import threading
import time
from uuid import uuid4


def bounded_metadata(value, maximum):
    """Conservative in-memory/JSON reservation, bounded work and no serialization."""
    pending = [(value, 0)]
    size = 0
    nodes = 0
    while pending:
        item, depth = pending.pop()
        nodes += 1
        if nodes > 2048 or depth > 16:
            return False
        size += sys.getsizeof(item)
        if isinstance(item, str):
            size += 6 * len(item)  # Includes escaped Unicode JSON representation.
        elif isinstance(item, (int, float, bool)) or item is None:
            size += 8 * sys.getsizeof(item)
        elif isinstance(item, dict):
            if len(item) * 2 + len(pending) + nodes > 2048:
                return False
            pending.extend((part, depth + 1) for pair in item.items() for part in pair)
        elif isinstance(item, (list, tuple)):
            if len(item) + len(pending) + nodes > 2048:
                return False
            pending.extend((part, depth + 1) for part in item)
        else:
            return False
        if size > maximum:
            return False
    return True


class LiveTelemetry:
    def __init__(self, cfg):
        self.cfg = cfg
        self.stream_id = str(uuid4())
        self.pending = queue.Queue(maxsize=cfg.live_pending_capacity)
        self.rows = deque()
        self.bytes = 0
        self.sequence = 0
        self.dropped = 0
        self.replaced = 0
        self.lock = threading.Lock()

    def offer(self, kind, payload, frame_id):
        # Inputs already belong to the runtime. No JSON, JPEG or I/O on its thread.
        if not bounded_metadata(payload, self.cfg.max_item_bytes):
            self.dropped += 1
            return
        try:
            self.pending.put_nowait((kind, payload, frame_id, time.time_ns()))
        except queue.Full:
            self.dropped += 1

    def collect(self):
        for _ in range(self.cfg.live_pending_capacity):
            try:
                kind, payload, frame_id, received = self.pending.get_nowait()
            except queue.Empty:
                break
            try:
                encoded = json.dumps(payload, allow_nan=False).encode()
                if len(encoded) > self.cfg.max_item_bytes:
                    self.dropped += 1
                    continue
                value = json.loads(encoded)
            except (ValueError, TypeError, RecursionError):
                self.dropped += 1
                continue
            with self.lock:
                self.sequence += 1
                row = {"ordinal": self.sequence, "received_ns": received, "kind": kind,
                       "payload": value, "frame_id": frame_id, "sha256": None}
                size = len(encoded) + 256
                self.rows.append((row, size))
                self.bytes += size
                while len(self.rows) > self.cfg.live_capacity or self.bytes > self.cfg.live_max_bytes:
                    _, removed = self.rows.popleft()
                    self.bytes -= removed
                    self.replaced += 1

    def page(self, after, limit, stream=None):
        with self.lock:
            if stream and stream != self.stream_id:
                after = -1
            selected = [r for r, _ in self.rows if r['ordinal'] > after][-limit:]
            # JSON round trip prevents callers mutating collector-owned records.
            rows = json.loads(json.dumps(selected))
            omitted = max(0, rows[0]['ordinal'] - after - 1) if rows and after >= 0 else 0
            return {"stream_id": self.stream_id, "records": rows,
                    "next_after": rows[-1]['ordinal'] if rows else after,
                    "has_more": False, "skipped_in_live_view": omitted,
                    "live_dropped": self.dropped, "ring_replaced": self.replaced,
                    "ring_bytes": self.bytes, "pending": self.pending.qsize()}
