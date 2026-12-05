"""Process entry point and ownership for the original-model tracking worker."""

from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import signal
import socket
import threading
import time

from teach_and_find.config import Settings
from teach_and_find.inference.lifetime import reserve_host_slot, watch_supervisor
from teach_and_find.storage import EvidenceStore
from teach_and_find.tracking.profile import validate_profile
from teach_and_find.tracking.runner import TrackingRunner
from teach_and_find.tracking.service import ACTIVE, TrackingService, record_tracking_fault


def main():
    cfg = Settings()
    validate_profile(cfg.tracking)
    root = Path(cfg.assistant.data_dir)
    root.mkdir(parents=True, exist_ok=True)
    if not cfg.tracking.enabled:
        raise RuntimeError("Tracking is disabled.")
    stopped = threading.Event()
    status = {"value": "loading", "error": None}
    signal.signal(signal.SIGTERM, lambda *_: stopped.set())
    signal.signal(signal.SIGINT, lambda *_: stopped.set())
    watch_supervisor(stopped)
    with ExitStack() as ownership:
        reserve_host_slot(ownership)
        lock = ownership.enter_context((root / "tracking-worker.lock").open("a"))
        model_lock = ownership.enter_context((root / "interactive-model.lock").open("a"))
        fcntl.flock(model_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if stopped.is_set():
            return
        with EvidenceStore(root) as store:
            for r in store.db.execute(
                "SELECT id FROM tracking_sessions WHERE status IN (?,?,?,?,?)", ACTIVE
            ).fetchall():
                TrackingService(store, cfg).finish(
                    r[0], "interrupted", "TRACKING_WORKER_RESTARTED"
                )

        def heartbeat():
            while not stopped.is_set():
                try:
                    with EvidenceStore(root) as store, store.db:
                        store.db.execute(
                            "INSERT OR REPLACE INTO tracking_worker VALUES(1,?,?,?,?)",
                            (
                                os.getpid(),
                                time.time(),
                                status["value"],
                                json.dumps(status["error"]),
                            ),
                        )
                except Exception:
                    pass
                stopped.wait(cfg.tracking.heartbeat_s)

        thread = threading.Thread(target=heartbeat, daemon=True)
        thread.start()
        try:
            from teach_and_find.tracking.models import TrackingModels

            # Provisioning is separate; inference cannot perform network downloads.
            def reject_network(*args, **kwargs):
                raise RuntimeError("NETWORK_FORBIDDEN_IN_TRACKING_WORKER")

            socket.socket.connect = reject_network
            models = TrackingModels(cfg.tracking)
            runner = TrackingRunner(cfg, models)
            status["value"] = "ready"
            print("Tracking worker ready; original SAM 2.1 + Cutie.", flush=True)
            with ExitStack() as inference_storage:
                store = None
                while not stopped.is_set():
                    live_published = False
                    runner.active_session = None
                    try:
                        if store is None:
                            store = inference_storage.enter_context(EvidenceStore(root))
                        published = runner.tick(store)
                        if store.db.in_transaction:
                            raise RuntimeError("Tracking tick left an open storage transaction.")
                        live_published = published
                    except Exception as error:
                        # Release SQLite locks before recording the fault on another connection.
                        inference_storage.close()
                        store = None
                        record_tracking_fault(
                            cfg, runner.active_session, error, default_code="TRACKING_INFERENCE_FAILED"
                        )
                    if not live_published:
                        stopped.wait(cfg.tracking.polling_s)
        except Exception as error:
            status["value"] = "failed"
            status["error"] = {
                "code": getattr(error, "code", "TRACKING_WORKER_START_FAILED"),
                "type": type(error).__name__,
                "message": str(error)[:1000],
            }
            with EvidenceStore(root) as store, store.db:
                store.db.execute(
                    "INSERT OR REPLACE INTO tracking_worker VALUES(1,?,?,?,?)",
                    (os.getpid(), time.time(), "failed", json.dumps(status["error"])),
                )
            raise
        finally:
            stopped.set()
            thread.join(timeout=3)
            with EvidenceStore(root) as store, store.db:
                svc = TrackingService(store, cfg, limit_live_storage_wait=False)
                for r in store.db.execute(
                    "SELECT id FROM tracking_sessions WHERE status IN (?,?,?,?,?)",
                    ACTIVE,
                ).fetchall():
                    svc.finish(r[0], "interrupted", "TRACKING_WORKER_STOPPED")
                if status["value"] != "failed":
                    store.db.execute(
                        "UPDATE tracking_worker SET status='stopped',seen_at=? WHERE id=1",
                        (time.time(),),
                    )


if __name__ == "__main__":
    main()
