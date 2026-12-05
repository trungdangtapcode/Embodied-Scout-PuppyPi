"""Independent CPU vision consumer using the shared durable job protocol."""

import time
from uuid import uuid4

from teach_and_find.config import Settings, VisionSettings
from teach_and_find.inference.consumer import consume_jobs
from teach_and_find.storage import AssistantError, EvidenceStore
from teach_and_find.inference.vision.service import VisionService


WORKER_ID = str(uuid4())


def execute_job(settings: Settings, job_id: str, *, adapter_factory=None, claim=None, stopping=None):
    from teach_and_find.perception.yoloe import YoloeAdapter

    with EvidenceStore(settings.assistant.data_dir) as store:
        service = VisionService(store, settings)
        row = store.db.execute(
            "SELECT kind FROM memory_jobs WHERE id=?", (job_id,)
        ).fetchone()
        if not row or row[0] != "vision":
            raise AssistantError(
                "WRONG_WORKER", "This worker accepts only visual inference jobs."
            )
        job = service.jobs.claim(job_id, WORKER_ID) if claim is None else claim(service.jobs, job_id)
        if job is None:
            return
        try:
            if job["payload"]["profile"].get("profile_version") != 2:
                raise AssistantError(
                    "VISION_PROFILE_UNSUPPORTED",
                    "Historical jobs without an explicit v2 profile are not reinterpreted or upgraded.",
                )
            profile = VisionSettings(**job["payload"]["profile"])
            if not settings.vision.enabled or not profile.enabled:
                raise AssistantError(
                    "VISION_DISABLED", "Vision is disabled; no substitute is selected."
                )
            deadline = time.monotonic() + profile.job_timeout_s

            def check():
                if stopping and stopping.is_set():
                    raise AssistantError("MEMORY_CANCELLED", "The vision worker is stopping.")
                service.jobs.check_running(job_id)
                if time.monotonic() > deadline:
                    raise AssistantError(
                        "VISION_TIMEOUT", "CPU inference exceeded its job budget."
                    )

            adapter = (adapter_factory or YoloeAdapter)(
                profile,
                lambda stage, record: service.jobs.step(job_id, stage, record),
                check,
            )
            result = adapter.run(store, job["payload"])
            check()
            service.jobs.finish(job, "succeeded", result)
        except Exception as error:
            code = (
                error.code
                if isinstance(error, AssistantError)
                else "VISION_EXECUTION_FAILED"
            )
            if code != "MEMORY_CANCELLED":
                try:
                    service.jobs.step(
                        job_id,
                        "execution_error",
                        {
                            "code": code,
                            "exception_type": type(error).__name__,
                            "message": str(error)[:1000],
                            "required_profile": job["payload"]["profile"],
                        },
                    )
                    service.jobs.finish(job, "failed", error_code=code)
                except AssistantError:
                    pass  # Cancellation wins; no late result publication.


def main():
    settings = Settings()
    if not settings.vision.enabled:
        raise SystemExit("VISION_DISABLED")

    consume_jobs(settings, "vision", WORKER_ID, VisionService, execute_job, local_model=True)


if __name__ == "__main__":
    main()
