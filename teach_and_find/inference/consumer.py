"""Run one durable Huey consumer under exclusive ownership of an evidence store."""

from contextlib import ExitStack
import fcntl
import logging
import os
from pathlib import Path
import sqlite3
from threading import Event, Lock, Thread

from teach_and_find.inference.lifetime import reserve_host_slot, watch_supervisor
from teach_and_find.inference.queue import dispatch, tasks_for
from teach_and_find.storage import EvidenceStore


LOGGER = logging.getLogger(__name__)
JOB_KINDS = {"memory": ("capture", "question"), "vision": ("vision",)}


def consume_jobs(settings, capability, worker_id, service_type, execute, prepare=None, *, local_model=False):
    from huey.exceptions import RetryTask

    config = getattr(settings, capability)
    root = Path(settings.assistant.data_dir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    stopped, ready, executing = Event(), Event(), Event()
    managed = watch_supervisor(stopped)
    admission = Lock()

    with ExitStack() as ownership:
        lock = ownership.enter_context((root / f"{capability}-worker.lock").open("a"))
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f"A {capability} worker already owns this evidence store.") from None
        if local_model:
            reserve_host_slot(ownership)

        with EvidenceStore(root) as store:
            service = service_type(store, settings)
            service.interrupt()
            if prepare is not None:
                prepare(service)
        if stopped.is_set():
            return

        def claim(jobs, job_id):
            with admission:
                if stopped.is_set() or not ready.is_set():
                    # Huey has already dequeued this message. Keep its durable job pending.
                    raise RetryTask()
                return jobs.claim(job_id, worker_id)

        def run_job(job_id):
            executing.set()
            try:
                execute(settings, job_id, claim=claim, stopping=stopped)
            finally:
                executing.clear()

        queue, _ = tasks_for(settings, capability, run_job=run_job)
        consumer = queue.create_consumer(
            workers=1, worker_type="thread", periodic=False,
            initial_delay=config.polling_s, max_delay=config.polling_s,
            shutdown_timeout=3 if managed else None,
        )

        @queue.on_startup()
        def consuming():
            # Persist process ownership before allowing any jobs to start.
            try:
                with EvidenceStore(root) as store:
                    service_type(store, settings).worker_seen(worker_id)
            except (OSError, sqlite3.Error):
                LOGGER.exception("Could not establish %s worker ownership", capability)
                consumer.stop_flag.set()
                return
            ready.set()

        kinds = JOB_KINDS[capability]
        query = (
            "SELECT id FROM memory_jobs WHERE status='queued' AND dispatched_at IS NULL "
            f"AND kind IN ({','.join('?' for _ in kinds)})"
        )

        def heartbeat():
            while not stopped.is_set() and not ready.wait(.2):
                pass
            while not stopped.is_set():
                try:
                    with EvidenceStore(root) as store:
                        service_type(store, settings).worker_seen(worker_id)
                        pending = store.db.execute(query, kinds).fetchall()
                    for (job_id,) in pending:
                        dispatch(settings, job_id, capability)
                except (OSError, sqlite3.Error):
                    LOGGER.exception("Could not refresh the %s worker heartbeat or outbox", capability)
                stopped.wait(config.heartbeat_s)

        def follow_owner():
            stopped.wait()
            consumer.stop_flag.set()

        thread = Thread(target=heartbeat, daemon=True, name=f"{capability}-heartbeat")
        thread.start()
        if managed:
            Thread(target=follow_owner, daemon=True, name=f"{capability}-owner-stop").start()
        try:
            consumer.run()
        finally:
            owner_closed = stopped.is_set()
            stopped.set()
            if managed and owner_closed:
                consumer.stop(graceful=True)
            thread.join(timeout=config.heartbeat_s + 2)
            with admission, EvidenceStore(root) as store:
                service = service_type(store, settings)
                service.interrupt()
                service.worker_seen(worker_id, "stopped")
            if managed and owner_closed and executing.is_set():
                # A native call can exceed the cooperative drain deadline. The job is
                # terminal and SQLite is closed. Exit while the ownership locks are
                # still held, without running Python finalizers against that thread.
                LOGGER.warning("Ending %s worker after its managed drain deadline", capability)
                os._exit(0)
