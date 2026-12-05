"""Independent telemetry collection/recording. Diagnostic inputs never own motion."""

from collections import deque
from copy import deepcopy
from dataclasses import dataclass
import importlib.metadata
import queue
import sqlite3
import threading
import time
from uuid import uuid4

from teach_and_find.control_trace import command_record
from teach_and_find.errors import AssistantError
from teach_and_find.telemetry.collectors import ProcessSampler, worker_snapshot
from teach_and_find.telemetry.live import LiveTelemetry
from teach_and_find.telemetry.store import TelemetryStore


@dataclass(frozen=True)
class FailedArchive:
    ident: str
    reason: str
    dropped: int
    ended_ns: int


@dataclass(frozen=True)
class ArchiveFault:
    code: str | None
    diagnostic: str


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
        self.archive_done = threading.Event()
        self.lifecycle = threading.RLock()
        self.archive_thread = None
        self.archive_fault: ArchiveFault | None = None
        self.uncommitted_archive: FailedArchive | None = None
        self.archive_stop_reason = "host_shutdown"
        self.threads = []
        self.ident = None
        self.resource_error = None
        self.sample_error = None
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
        self.live_session_id = None

    @property
    def archive_error(self):
        fault = self.archive_fault
        return fault.diagnostic if fault else None

    @property
    def failure(self):
        with self.state_lock:
            return self.archive_error or self.sample_error or self.resource_error

    def health(self):
        """Admin status without reading archive history or copying live samples."""
        with self.state_lock:
            live_error = self.sample_error or self.resource_error
            live_status = ("fault" if self.sample_error else "warning" if self.resource_error
                           else "waiting" if self.last is None else "running")
        fault = self.archive_fault
        return {
            "live": {"status": live_status, "diagnostic": live_error},
            "archive": {
                "status": "fault" if fault else "recording" if self.accepting else "stopped",
                "diagnostic": fault.diagnostic if fault else None,
                "code": fault.code if fault else None,
            },
        }

    def _archive_failure(self, error):
        self.archive_fault = ArchiveFault(getattr(error, "code", None), f"{type(error).__name__}: {error}")

    def _finish_failed_archive(self):
        failure = self.uncommitted_archive
        if failure is not None:
            self.store.finish(failure.ident, "failed", failure.reason, failure.dropped, ended_ns=failure.ended_ns)
            self.uncommitted_archive = None

    def start(self, *, record=True):
        try:
            self.store.recover()
            if record:
                self.start_archive()
        except (OSError, sqlite3.Error, AssistantError) as error:
            self._archive_failure(error)
        self.live_session_id = self.ident or str(uuid4())
        thread = threading.Thread(target=self._collect, name="telemetry-collector", daemon=True)
        self.threads.append(thread)
        thread.start()

    def start_archive(self, *, retain=False):
        with self.lifecycle:
            if self.done.is_set():
                raise AssistantError("TELEMETRY_CLOSED", "The telemetry service is shutting down.")
            if self.accepting:
                return
            if self.archive_thread:
                self.archive_thread.join(timeout=3)
                if self.archive_thread.is_alive():
                    raise AssistantError("TELEMETRY_ARCHIVE_BUSY", "The archive writer is still closing.")
                self.threads.remove(self.archive_thread)
                self.archive_thread = None
            try:
                self._finish_failed_archive()
                if retain:
                    if not self.archive_fault or self.archive_fault.code not in {
                        "TELEMETRY_STORAGE_QUOTA", "TELEMETRY_SESSION_QUOTA",
                    }:
                        raise AssistantError("TELEMETRY_ROTATION_NOT_NEEDED", "The active archive has not reached quota.")
                    self.store.retain_archive()
                self.store.require_archive_space()
                self.ident = self.store.create({
                    "schema_version": 1, "mode": self.runtime.device.mode,
                    "method": "sampled actual runtime, original psutil, exact JPEG when retained",
                    "period_s": self.cfg.period_s, "resource_period_s": self.cfg.resource_period_s,
                    "clock": "host receipt Unix ns; separate client monotonic durations; no clock synchronization",
                    "mcap_version": importlib.metadata.version("mcap"),
                    "psutil_version": importlib.metadata.version("psutil"),
                    "camera": "existing selected runtime, unchanged compression/transport",
                })
            except (OSError, sqlite3.Error, AssistantError) as error:
                if not retain or getattr(error, "code", None) not in {
                    "TELEMETRY_RETAINED_SLOT_FULL", "TELEMETRY_ARCHIVE_BUSY", "TELEMETRY_ROTATION_NOT_NEEDED",
                }:
                    self._archive_failure(error)
                raise
            self.archive_done.clear()
            self.archive_stop_reason = "host_shutdown"
            thread = threading.Thread(target=self._write, name="telemetry-writer", daemon=True)
            self.archive_thread = thread
            self.threads.append(thread)
            with self.admission:
                self.pending = queue.Queue(maxsize=self.cfg.queue_capacity)
                self.pending_bytes = self.max_depth = self.dropped = 0
                self.archive_fault = None
                self.accepting = True
            thread.start()

    def stop_archive(self, reason="operator_stopped"):
        with self.lifecycle:
            if self.accepting:
                with self.admission:
                    self.accepting = False
                    self.archive_stop_reason = reason
                    self.archive_done.set()
            if self.archive_thread:
                self.archive_thread.join(timeout=3)
                if self.archive_thread.is_alive():
                    raise AssistantError("TELEMETRY_ARCHIVE_BUSY", "The archive writer is still closing.")

    def management(self):
        if self.accepting:
            return {"action": "stop"}
        fault = self.archive_fault
        if fault and fault.code in {"TELEMETRY_STORAGE_QUOTA", "TELEMETRY_SESSION_QUOTA"}:
            if self.store.retained_path.exists():
                return {"action": "start", "reason": "The retained archive slot is occupied. Free space in active history before starting again."}
            return {"action": "retain", "reason": "Keep existing sessions in a read-only archive and start a new recording."}
        return {"action": "start"}

    def manage_archive(self, action):
        if action == "stop":
            self.stop_archive()
        else:
            self.start_archive(retain=action == "retain")

    def offer(self, kind, payload, frame_id=None, jpeg=None):
        """Nonblocking control hook: immutable references, no serialization/I/O."""
        self.live_records.offer(kind, payload, frame_id)
        if not self.accepting:
            return
        pending = self.pending
        if jpeg and len(jpeg) > self.cfg.max_image_bytes:
            jpeg = None
            self.dropped += 1
        reservation = self.cfg.max_item_bytes + (len(jpeg) if jpeg else 0)
        if not self.admission.acquire(blocking=False):
            self.dropped += 1
            return
        try:
            if not self.accepting or pending is not self.pending:
                return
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
            # The last image remains available as historical event evidence.
            # Current host samples have no camera source while disconnected.
            sample = runtime.latest if runtime.connected else None
            trace = runtime.control_trace.latest(runtime.gate.owner) if (
                runtime.gate.owner and runtime.current_control_trace and
                runtime.current_control_trace[2] == runtime.gate.epoch) else None
            frame_id = sample.frame_id if sample else None
            jpeg = runtime.camera_frames.jpeg(frame_id)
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

    def _collect_resources(self):
        process_error = worker_error = None
        try:
            resources = self.sampler.sample()
        except Exception as failure:
            process_error = f"Process sampling failed: {type(failure).__name__}: {failure}"
            resources = {"sampled_ns": time.time_ns(), "error": process_error, "processes": []}
        try:
            workers = worker_snapshot(self.settings.assistant.data_dir)
        except Exception as failure:
            worker_error = f"Worker inventory collection failed: {type(failure).__name__}: {failure}"
            workers = []
        error = " · ".join(item for item in (process_error, worker_error) if item) or None
        with self.state_lock:
            self.resources, self.workers, self.resource_error = resources, workers, error
        if error:
            self.dropped += 1
            self.offer("collector_error", {"error": error[:1000]})
        self.offer("resources", {**resources, "workers": workers, "worker_inventory_error": worker_error})

    def _collect(self):
        resource_at = 0
        while not self.done.is_set():
            started = time.monotonic()
            try:
                if started >= resource_at:
                    self._collect_resources()
                    resource_at = time.monotonic() + self.cfg.resource_period_s
                snapshot = self.snapshot()
                if snapshot:
                    value, frame_id, jpeg = snapshot
                    now = time.time_ns()
                    with self.state_lock:
                        self.last = {"received_ns": now, **value}
                        self.live.append(self.last)
                        self.sample_error = None
                    retain = started - self.last_image_at >= self.cfg.resource_period_s
                    self.offer("host", value, frame_id, jpeg if retain else None)
                    if retain:
                        self.last_image_at = started
            except Exception as error:
                message = f"{type(error).__name__}: {error}"
                with self.state_lock:
                    self.sample_error = message
                self.dropped += 1
                self.offer("collector_error", {"error": message[:1000]})
            self.live_records.collect()
            self.done.wait(max(0, self.cfg.period_s - (time.monotonic() - started)))

    def _write(self):
        previous_dropped = 0
        try:
            while not self.archive_done.is_set() or not self.pending.empty():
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
                              "archive_gaps" if self.dropped else self.archive_stop_reason, self.dropped)
        except Exception as error:
            with self.admission:
                self.accepting = False
                self._archive_failure(error)
                self.dropped += (len(batch) if 'batch' in locals() else 0) + self.pending.qsize()
                self.pending = queue.Queue(maxsize=self.cfg.queue_capacity)
                self.pending_bytes = 0
                self.uncommitted_archive = FailedArchive(
                    self.ident, self.archive_fault.diagnostic[:1000], self.dropped, time.time_ns(),
                )
            try:
                self._finish_failed_archive()
            except (OSError, sqlite3.Error, AssistantError):
                pass  # A later Admin start must commit this outcome before opening a new session.

    def _live_state(self):
        with self.state_lock:
            return {"current": deepcopy(self.last), "resources": self.resources,
                    "workers": self.workers, "live_error": self.sample_error or self.resource_error}

    def overview(self):
        live = self._live_state()
        failure = self.uncommitted_archive
        archive_error = self.archive_error
        return {"schema_version": 1, "active_id": self.ident if self.accepting else None,
                "finalizing_id": failure.ident if failure else None,
                "runtime_session_id": self.live_session_id, **live,
                "error": archive_error or live["live_error"], "archive_error": archive_error,
                "queue_depth": self.pending.qsize(), "queue_capacity": self.cfg.queue_capacity,
                "max_queue_depth": self.max_depth, "dropped": self.dropped,
                "queue_reserved_bytes": self.pending_bytes, "queue_max_bytes": self.cfg.queue_max_bytes,
                "sessions": self.store.sessions(summary=True), "max_bytes": self.cfg.max_bytes,
                "method": "original psutil; project-owned telemetry; MCAP interchange; no authority"}

    def live_page(self, after=-1, limit=500, stream=None):
        """No database/history calls: even blocked SQLite cannot gate Live."""
        page = self.live_records.page(after, limit, stream)
        live = self._live_state()
        failure = self.uncommitted_archive
        archive_error = self.archive_error
        return {**page, "schema_version": 1, "runtime_session_id": self.live_session_id,
                "started_ns": self.started_ns,
                **live, "server_ns": time.time_ns(), "error": archive_error or live["live_error"],
                "archive_error": archive_error,
                "finalizing_id": failure.ident if failure else None,
                "recording": self.accepting, "archive_dropped": self.dropped,
                "max_bytes": self.cfg.max_bytes}

    def close(self):
        self.done.set()
        try:
            with self.lifecycle:
                self.stop_archive("host_shutdown")
                self._finish_failed_archive()
        except (OSError, sqlite3.Error, AssistantError) as error:
            self.archive_fault = ArchiveFault(getattr(error, "code", None), str(error))
        for thread in reversed(self.threads):
            thread.join(timeout=3)
        if any(t.is_alive() for t in self.threads):
            self.archive_fault = ArchiveFault(
                "TELEMETRY_SHUTDOWN_DEADLINE", "Telemetry shutdown deadline exceeded; archive incomplete",
            )
