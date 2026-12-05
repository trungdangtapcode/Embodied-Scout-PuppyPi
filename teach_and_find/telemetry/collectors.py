"""Read process metrics and worker heartbeats for Telemetry and Admin."""

from datetime import datetime
import os
from pathlib import Path
import sqlite3
import time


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


def worker_snapshot(directory, *, include_jobs=True):
    """Existing durable worker heartbeats; no imports/initialization of models."""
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
            public = {"pid", "seen_at", "status", "error_json", "error_code"}
            fields = sorted(columns & (public if include_jobs else public | {"profile_json"}))
            row = db.execute(f"SELECT {','.join(fields)} FROM {table} WHERE id=1").fetchone()
            if row:
                value = dict(row)
                if value.get("error_json"):
                    value["error_json"] = value["error_json"][:1000]
                seen = value["seen_at"]
                seen_s = datetime.fromisoformat(seen.replace("Z", "+00:00")).timestamp() if isinstance(seen, str) else seen
                heartbeat = {"worker": name, **value, "heartbeat_age_s": time.time() - seen_s}
                if not include_jobs:
                    result.append(heartbeat)
                    continue
                table = {"memory": "memory_jobs", "vision": "memory_jobs", "tracking": "tracking_sessions",
                         "search": "searches", "enrollment": "enrollment_jobs"}[name]
                job_columns = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
                job = None
                if job_columns:
                    selected = sorted(job_columns & {"id", "status", "stage", "error_code", "created_at", "kind"})
                    job_row = db.execute(f"SELECT {','.join(selected)} FROM {table} ORDER BY created_at DESC LIMIT 1").fetchone()
                    job = dict(job_row) if job_row else None
                result.append({**heartbeat, "heartbeat_age_s": max(0, heartbeat["heartbeat_age_s"]),
                               "latest_job": job, "job_scope": table,
                               "meaning": "recorded heartbeat, not model-quality or process ownership proof"})
        return result
    finally:
        db.close()
