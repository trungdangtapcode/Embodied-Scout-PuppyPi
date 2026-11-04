"""Independent telemetry collection/recording. Diagnostic inputs never own motion."""

from collections import deque
from copy import deepcopy
import importlib.metadata
import os
import queue
import sqlite3
import threading
import time
from datetime import datetime

from teach_and_find.control_trace import command_record
from teach_and_find.errors import AssistantError
from teach_and_find.telemetry_store import TelemetryStore
from teach_and_find.telemetry_live import LiveTelemetry


class ProcessSampler:
    """Original psutil, only this host and verified descendants. No process control."""

    def __init__(self, maximum):
        import psutil
        self.psutil = psutil
        self.root = psutil.Process(os.getpid())
        self.maximum = maximum
        self.processes = {}

    def sample(self):
        result, live = [], set()
        candidates = [self.root, *self.root.children(recursive=True)[:self.maximum - 1]]
        for process in candidates:
            try:
                ident = (process.pid, process.create_time())
                prior = self.processes.get(ident)
                process = prior or process
                with process.oneshot():
                    cpu = process.cpu_percent(interval=None)
                    row = {"pid": process.pid, "started_unix_s": ident[1],
                           "role": "host_api" if process.pid == self.root.pid else "host_descendant",
                           "name": process.name(), "cpu_percent": cpu if prior else None,
                           "rss_bytes": process.memory_info().rss, "threads": process.num_threads(),
                           "status": process.status(), "error": None}
                self.processes[ident] = process
                live.add(ident)
                result.append(row)
            except self.psutil.Error as error:
                result.append({"pid": process.pid, "status": "unavailable", "error": type(error).__name__})
        self.processes = {key: value for key, value in self.processes.items() if key in live}
        return {"sampled_ns": time.time_ns(), "source": "original_psutil_owned_processes",
                "cpu_basis": "process percent, may exceed 100 across cores; first sample unavailable",
                "processes": result, "unavailable_collectors": ["pi", "gpu", "docker_container"]}


def worker_snapshot(directory):
    """Existing durable worker heartbeats; no imports/initialization of models."""
    from pathlib import Path
    path = Path(directory) / "assistant.sqlite3"
    if not path.exists():
        return []
    db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=0.05)
    db.row_factory = sqlite3.Row
    deadline = time.monotonic() + 0.05
    db.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
    try:
        result = []
        for name in ("memory", "vision", "tracking", "search", "enrollment"):
            table = name + "_worker"
            columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
            if not columns:
                continue
            fields = sorted(columns & {"pid", "seen_at", "status", "error_json", "error_code"})
            row = db.execute(f"SELECT {','.join(fields)} FROM {table} WHERE id=1").fetchone()
            if row:
                value = dict(row)
                if value.get("error_json"):
                    value["error_json"] = value["error_json"][:1000]
                seen = value["seen_at"]
                seen_s = datetime.fromisoformat(seen.replace("Z", "+00:00")).timestamp() if isinstance(seen, str) else seen
                table = {"memory": "memory_jobs", "vision": "memory_jobs", "tracking": "tracking_sessions",
                         "search": "searches", "enrollment": "enrollment_jobs"}[name]
                job_columns = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
                job = None
                if job_columns:
                    selected = sorted(job_columns & {"id", "status", "stage", "error_code", "created_at", "kind"})
                    job_row = db.execute(f"SELECT {','.join(selected)} FROM {table} ORDER BY created_at DESC LIMIT 1").fetchone()
                    job = dict(job_row) if job_row else None
                result.append({"worker": name, **value,
                               "heartbeat_age_s": max(0, time.time() - seen_s),
                               "latest_job": job, "job_scope": table,
                               "meaning": "recorded heartbeat, not model-quality or process ownership proof"})
        return result
    finally:
        db.close()


class Telemetry:
    def __init__(self, settings, runtime):
        self.settings, self.cfg, self.runtime = settings, settings.telemetry, runtime
        # Required frameworks fail this capability explicitly. No alternate sampler/format.
        self.sampler = ProcessSampler(self.cfg.max_processes)
        from mcap.writer import Writer
        self.writer_type = Writer
        self.store = TelemetryStore(settings.assistant.data_dir, self.cfg)
        self.pending = queue.Queue(maxsize=self.cfg.queue_capacity)
        self.done = threading.Event()
        self.collect_done = threading.Event()
        self.threads = []
        self.ident = None
        self.failure = None
        self.dropped = 0
        self.max_depth = 0
        self.pending_bytes = 0
        self.admission = threading.Lock()
        self.last = None
        self.live = deque(maxlen=240)
        self.state_lock = threading.Lock()
        self.resources = None
        self.workers = []
        self.last_image_at = 0
        self.accepting = False
        self.live_records = LiveTelemetry(self.cfg)
        self.started_ns = time.time_ns()

    def start(self):
        try:
            self.store.recover()
            self.ident = self.store.create({
                "schema_version": 1, "mode": self.runtime.device.mode,
                "method": "sampled actual runtime, original psutil, exact JPEG when retained",
                "period_s": self.cfg.period_s, "resource_period_s": self.cfg.resource_period_s,
                "clock": "host receipt Unix ns; separate client monotonic durations; no clock synchronization",
                "mcap_version": importlib.metadata.version("mcap"),
                "psutil_version": importlib.metadata.version("psutil"),
                "camera": "existing selected runtime, unchanged compression/transport",
            })
            self.accepting = True
        except (OSError, sqlite3.Error, AssistantError) as error:
            self.failure = str(error)
        # A full/unavailable archive must not prevent current collection starting.
        targets = [(self._collect, "telemetry-collector")]
        if self.accepting:
            targets.insert(0, (self._write, "telemetry-writer"))
        for target, name in targets:
            thread = threading.Thread(target=target, name=name, daemon=True)
            self.threads.append(thread)
            thread.start()

    def offer(self, kind, payload, frame_id=None, jpeg=None):
        """Nonblocking control hook: immutable references, no serialization/I/O."""
        self.live_records.offer(kind, payload, frame_id)
        if not self.accepting:
            return
        if jpeg and len(jpeg) > self.cfg.max_image_bytes:
            jpeg = None
            self.dropped += 1
        reservation = self.cfg.max_item_bytes + (len(jpeg) if jpeg else 0)
        if not self.admission.acquire(blocking=False):
            self.dropped += 1
            return
        try:
            if self.pending_bytes + reservation > self.cfg.queue_max_bytes:
                self.dropped += 1
                return
            self.pending.put_nowait({"kind": kind, "payload": payload, "received_ns": time.time_ns(),
                                    "frame_id": frame_id, "jpeg": jpeg, "reservation": reservation})
            self.pending_bytes += reservation
            self.max_depth = max(self.max_depth, self.pending.qsize())
        except queue.Full:
            self.dropped += 1
        finally:
            self.admission.release()

    def snapshot(self):
        runtime = self.runtime
        if not runtime.lock.acquire(timeout=self.cfg.lock_timeout_s):
            self.offer("gap", {"reason": "runtime_snapshot_lock_deadline"})
            self.dropped += 1
            return None
        try:
            sample = runtime.latest
            trace = runtime.control_trace.latest(runtime.gate.owner) if (
                runtime.gate.owner and runtime.current_control_trace and
                runtime.current_control_trace[2] == runtime.gate.epoch) else None
            frame_id = sample.frame_id if sample else None
            jpeg = runtime.frames.get(frame_id, (None, None))[1]
            value = {"mode": runtime.device.mode, "connected": runtime.connected,
                     "control": {"armed": runtime.gate.owner is not None, "reason": runtime.gate.reason,
                                 "stop_acknowledged": runtime.motion_stopped.is_set(),
                                 "command": command_record(runtime.gate.command), "trace": trace},
                     "camera": {"frame_id": frame_id, "captured_at": sample.captured_at,
                                "age_s": sample.age(), "session_id": sample.provenance.get("session_id"),
                                "source": sample.provenance.get("source")} if sample else None,
                     "motion": runtime.motion_observation(), "error": runtime.error}
        finally:
            runtime.lock.release()
        return value, frame_id, jpeg

    def _collect(self):
        resource_at = 0
        while not self.done.is_set():
            started = time.monotonic()
            try:
                if started >= resource_at:
                    try:
                        self.resources = self.sampler.sample()
                        self.workers = worker_snapshot(self.settings.assistant.data_dir)
                        self.offer("resources", {**self.resources, "workers": self.workers})
                    except Exception as error:
                        self.failure = f"Resource collection failed: {type(error).__name__}: {error}"
                        self.resources = {"sampled_ns": time.time_ns(), "error": self.failure,
                                          "processes": []}
                        self.workers = []
                        self.dropped += 1
                        self.offer("collector_error", {"error": self.failure[:1000]})
                    resource_at = time.monotonic() + self.cfg.resource_period_s
                snapshot = self.snapshot()
                if snapshot:
                    value, frame_id, jpeg = snapshot
                    now = time.time_ns()
                    with self.state_lock:
                        self.last = {"received_ns": now, **value}
                        self.live.append(self.last)
                    retain = started - self.last_image_at >= self.cfg.resource_period_s
                    self.offer("host", value, frame_id, jpeg if retain else None)
                    if retain:
                        self.last_image_at = started
            except Exception as error:
                self.failure = f"{type(error).__name__}: {error}"
                self.dropped += 1
                self.offer("collector_error", {"error": self.failure[:1000]})
            self.live_records.collect()
            self.done.wait(max(0, self.cfg.period_s - (time.monotonic() - started)))
        self.collect_done.set()

    def _write(self):
        previous_dropped = 0
        try:
            while not self.collect_done.is_set() or not self.pending.empty():
                try:
                    batch = [self.pending.get(timeout=0.1)]
                except queue.Empty:
                    continue
                for _ in range(max(0, self.cfg.batch_size - 2)):
                    try:
                        batch.append(self.pending.get_nowait())
                    except queue.Empty:
                        break
                dropped = self.dropped
                if dropped > previous_dropped:
                    batch.append({"kind": "gap", "received_ns": time.time_ns(),
                                  "payload": {"reason": "collector_or_admission_loss",
                                              "total_dropped": dropped, "delta": dropped-previous_dropped,
                                              "interval": "observed_at_writer; exact missing interval unknown"}})
                self.store.append(self.ident, batch, dropped=dropped)
                previous_dropped = dropped
                with self.admission:
                    self.pending_bytes -= sum(item.get("reservation", 0) for item in batch)
            self.store.finish(self.ident, "incomplete" if self.dropped else "completed",
                              "archive_gaps" if self.dropped else "host_shutdown", self.dropped)
        except Exception as error:
            self.accepting = False
            self.failure = f"{type(error).__name__}: {error}"
            self.dropped += len(batch) if 'batch' in locals() else 0
            try:
                self.store.finish(self.ident, "failed", self.failure[:1000], self.dropped)
            except (OSError, sqlite3.Error):
                pass  # Live error remains explicit even if storage itself cannot record it.

    def overview(self):
        with self.state_lock:
            current = deepcopy(self.last)
        return {"schema_version": 1, "active_id": self.ident if self.accepting else None,
                "runtime_session_id": self.ident, "current": current,
                "resources": self.resources, "workers": self.workers, "error": self.failure,
                "queue_depth": self.pending.qsize(), "queue_capacity": self.cfg.queue_capacity,
                "max_queue_depth": self.max_depth, "dropped": self.dropped,
                "queue_reserved_bytes": self.pending_bytes, "queue_max_bytes": self.cfg.queue_max_bytes,
                "sessions": self.store.sessions(summary=True), "max_bytes": self.cfg.max_bytes,
                "method": "original psutil; project-owned telemetry; MCAP interchange; no authority"}

    def live_page(self, after=-1, limit=500, stream=None):
        """No database/history calls: even blocked SQLite cannot gate Live."""
        page = self.live_records.page(after, limit, stream)
        with self.state_lock:
            current = deepcopy(self.last)
        return {**page, "schema_version": 1, "runtime_session_id": self.ident,
                "started_ns": self.started_ns,
                "current": current, "resources": self.resources, "workers": self.workers,
                "server_ns": time.time_ns(), "error": self.failure,
                "recording": self.accepting, "archive_dropped": self.dropped,
                "max_bytes": self.cfg.max_bytes}

    def close(self):
        self.accepting = False
        self.done.set()
        if not self.threads:
            return
        for thread in reversed(self.threads):
            thread.join(timeout=3)
        if any(t.is_alive() for t in self.threads):
            self.failure = "Telemetry shutdown deadline exceeded; archive incomplete"
