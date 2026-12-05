"""Optional host supervision for processes that use the shared CPU model slot."""

from contextlib import ExitStack, contextmanager
from datetime import datetime
import fcntl
import os
from pathlib import Path
from threading import Thread


def watch_supervisor(stopped):
    raw_fd = os.environ.pop("SCOUT_MODEL_OWNER_FD", None)
    if raw_fd is None:
        return False
    descriptor = int(raw_fd)
    os.set_inheritable(descriptor, False)

    def follow():
        with os.fdopen(descriptor, "rb") as pipe:
            pipe.read(1)
        stopped.set()

    Thread(target=follow, daemon=True, name="model-host-owner").start()
    return True


@contextmanager
def host_model_slot(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield lock.fileno()


def reserve_host_slot(ownership: ExitStack):
    inherited = os.environ.pop("SCOUT_MODEL_HOST_LOCK_FD", None)
    if inherited is not None:
        descriptor = int(inherited)
        os.set_inheritable(descriptor, False)
        ownership.callback(os.close, descriptor)
        return

    value = os.environ.pop("SCOUT_MODEL_HOST_LOCK", None)
    if value is not None:
        try:
            ownership.enter_context(host_model_slot(Path(value)))
        except BlockingIOError:
            raise RuntimeError("Another admin-managed worker owns the host CPU model slot.") from None


def owned_heartbeat(report, management):
    """Accept only heartbeats written by the current or failed managed launch."""
    if not report or management is None:
        return report
    seen = report["seen_at"]
    seen = datetime.fromisoformat(seen).timestamp() if isinstance(seen, str) else seen
    if management["pid"] and not management.get("stopping"):
        if report.get("pid") == management["pid"] and seen >= (management.get("started_at") or 0):
            return report
    last_exit = management.get("last_exit")
    if (last_exit and report.get("status") in {"error", "failed"}
            and report.get("pid") == last_exit["pid"] and seen >= last_exit["started_at"]):
        return report
    return {}
