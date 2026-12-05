"""Independent recorded-memory worker. Never imports or sends robot commands."""

from __future__ import annotations

import os
from uuid import uuid4

from teach_and_find.config import MemorySettings, Settings
from teach_and_find.inference.consumer import consume_jobs
from teach_and_find.inference.recorded_memory.service import MemoryService
from teach_and_find.storage import AssistantError, EvidenceStore


WORKER_ID = str(uuid4())


def execute_job(settings: Settings, job_id: str, *, adapter_factory=None, claim=None, stopping=None):
    from dataclasses import replace
    from teach_and_find.inference.recorded_memory.mind_palace import MindPalaceAdapter

    with EvidenceStore(settings.assistant.data_dir) as store:
        service = MemoryService(store, settings)
        service.require_enabled()
        kind = store.db.execute(
            "SELECT kind FROM memory_jobs WHERE id=?", (job_id,)
        ).fetchone()
        if kind and kind[0] not in {"capture", "question"}:
            raise AssistantError("WRONG_WORKER", "This job requires another worker.")
        job = service.claim(job_id, WORKER_ID) if claim is None else claim(service, job_id)
        if job is None:
            return

        def check_running():
            if stopping and stopping.is_set():
                raise AssistantError("MEMORY_CANCELLED", "The memory worker is stopping.")
            service.check_running(job_id)

        try:
            # The worker's total paid authorization cannot be bypassed by an old
            # queued profile without a ledger or with a different limit.
            profile = MemorySettings(**job["payload"]["profile"])
            cfg = replace(
                settings,
                memory=replace(
                    profile,
                    global_call_budget_file=settings.memory.global_call_budget_file,
                    global_call_budget=settings.memory.global_call_budget,
                ),
            )
            adapter = (adapter_factory or MindPalaceAdapter)(
                cfg,
                lambda stage, record: service.step(job_id, stage, record),
                check_running,
            )
            if job["kind"] == "capture":
                captures = service.captures(
                    job["mode"], capture_id=job["payload"]["capture_id"]
                )
                if len(captures) != 1:
                    raise AssistantError(
                        "MEMORY_CAPTURE_NOT_FOUND",
                        "The job's exact source capture is unavailable.",
                    )
                capture = captures[0]
                result = adapter.describe(
                    capture, store.images / (capture["image_sha"] + ".png")
                )
            else:
                snapshot = job["payload"]["snapshot"]
                result = adapter.question(
                    job["payload"]["request"]["question"],
                    snapshot,
                    {
                        c["id"]: str(store.images / (c["image_sha"] + ".png"))
                        for c in snapshot
                    },
                )
            state = (
                "inconclusive"
                if result.get("outcome") == "inconclusive"
                else "succeeded"
            )
            check_running()
            service.finish(job, state, result)
        except Exception as error:
            code = (
                error.code
                if isinstance(error, AssistantError)
                else "MEMORY_EXECUTION_FAILED"
            )
            if code != "MEMORY_CANCELLED":
                try:
                    service.finish(job, "failed", error_code=code)
                except AssistantError:
                    # Cancellation won the transaction; never overwrite it.
                    pass


def main():
    from teach_and_find.inference.recorded_memory.mind_palace import load_upstream

    settings = Settings()
    if not settings.memory.enabled:
        raise SystemExit("MEMORY_DISABLED")

    def prepare(service):
        try:
            load_upstream(settings)
            if not os.environ.get("OPENAI_API_KEY"):
                raise AssistantError(
                    "MODEL_KEY_REQUIRED",
                    "Export OPENAI_API_KEY in the worker environment.",
                )
        except AssistantError as error:
            service.worker_seen(WORKER_ID, "failed", error.code)
            raise SystemExit(error.code) from error

    consume_jobs(settings, "memory", WORKER_ID, MemoryService, execute_job, prepare)


if __name__ == "__main__":
    main()
