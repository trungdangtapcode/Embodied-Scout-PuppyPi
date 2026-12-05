"""A single local model process owned by an Admin supervisor."""

from contextlib import ExitStack
import os
from pathlib import Path
import signal
import subprocess
from threading import Lock
import time

from teach_and_find.errors import AssistantError
from teach_and_find.inference.lifetime import host_model_slot


class ManagedWorker:
    def __init__(self, settings, root, run, kind, label, entrypoint):
        self.settings = settings
        self.root = Path(root)
        self.kind, self.label, self.entrypoint = kind, label, entrypoint
        self.log = Path(run) / f"admin-{kind}.log"
        self.python = self.root / ".venv-tracking/bin/python"
        self.lock = Lock()
        self.process = None
        self.started_at = None
        self.owner = None
        self.stopping = False
        self.failure = None
        self.last_exit = None

    def _reap(self):
        if self.process is None or self.stopping:
            return
        code = self.process.poll()
        if code is not None:
            self._drop_owner()
            self.failure = f"{self.label} worker exited ({code}). See {self.log.name}."
            self.last_exit = {"pid": self.process.pid, "started_at": self.started_at}
            self.process = None

    def _drop_owner(self):
        if self.owner is not None:
            os.close(self.owner)
            self.owner = None

    def info(self):
        with self.lock:
            self._reap()
            pid = self.process.pid if self.process else None
            reason = "Worker is stopping." if self.stopping else None if pid else self.unavailable_reason()
            return {
                "pid": pid,
                "started_at": self.started_at if pid else None,
                "profile": self.profile() if pid else None,
                "action": None if reason else "stop" if pid else "start",
                "reason": reason,
                "stopping": self.stopping,
                "failure": self.failure,
                "last_exit": self.last_exit,
            }

    def process_environment(self):
        return dict(
            os.environ, PYTHONPATH=str(self.root), CUDA_VISIBLE_DEVICES="-1",
            TEACH_FIND_DATA_DIR=str(Path(self.settings.assistant.data_dir).resolve()),
            **self.environment(),
        )

    def start(self):
        with self.lock:
            self._reap()
            if self.stopping:
                raise AssistantError(f"{self.kind.upper()}_WORKER_BUSY", "Worker is stopping.")
            if self.process:
                return
            if reason := self.unavailable_reason():
                raise AssistantError(f"{self.kind.upper()}_SETUP_REQUIRED", reason)
            read_fd, write_fd = os.pipe()
            try:
                env = self.process_environment()
                env["SCOUT_MODEL_OWNER_FD"] = str(read_fd)
                env.pop("SCOUT_MODEL_HOST_LOCK", None)
                env.pop("SCOUT_MODEL_HOST_LOCK_FD", None)
                inherited = [read_fd]
                with ExitStack() as launch:
                    if self.kind != "memory":
                        try:
                            slot = launch.enter_context(
                                host_model_slot(self.root / "runs/scout-admin/cpu-enrollment.lock")
                            )
                        except BlockingIOError:
                            raise AssistantError(
                                "CPU_MODEL_SLOT_BUSY",
                                "Another worker still owns the host CPU model slot. Retry after it exits.",
                            ) from None
                        # The child retains the same flock across exec and supervisor loss.
                        inherited.append(slot)
                        env["SCOUT_MODEL_HOST_LOCK_FD"] = str(slot)
                    log = launch.enter_context(self.log.open("ab"))
                    started_at = time.time()
                    self.process = subprocess.Popen(
                        [str(self.python), "-m", self.entrypoint], cwd=self.root, env=env,
                        stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                        start_new_session=True, pass_fds=tuple(inherited),
                    )
                self.started_at, self.owner = started_at, write_fd
                self.failure = self.last_exit = None
            finally:
                os.close(read_fd)
                if self.owner != write_fd:
                    os.close(write_fd)

    def stop(self):
        with self.lock:
            self._reap()
            if self.stopping:
                raise AssistantError(f"{self.kind.upper()}_WORKER_BUSY", "Worker is stopping.")
            process = self.process
            if not process:
                self.failure = self.last_exit = None
                return
            self.stopping = True
            self._drop_owner()
        try:
            try:
                code = process.wait(timeout=9)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                code = process.wait(timeout=3)
        finally:
            with self.lock:
                self.stopping = False
                if (status := process.poll()) is not None:
                    self.process = None
                    self.failure = (
                        f"{self.label} worker exited during stop ({status}). See {self.log.name}."
                        if status else None
                    )
                    self.last_exit = {"pid": process.pid, "started_at": self.started_at} if status else None
        if code:
            raise AssistantError(f"{self.kind.upper()}_STOP_FAILED", self.failure)
