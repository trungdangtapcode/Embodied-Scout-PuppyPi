"""HTTP orchestration for immutable SAM registration; no models in the API."""

from functools import wraps
import re
import secrets
import threading
from typing import Literal

from fastapi import APIRouter, Depends, Response, Request
from pydantic import BaseModel, ConfigDict, Field

from teach_and_find.registration.service import EnrollmentService
from teach_and_find.errors import AssistantError
from teach_and_find.storage import EvidenceStore
from teach_and_find.tracking.service import ACTIVE


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class DraftRequest(Strict):
    request_key: str = Field(min_length=1, max_length=120)
    method: str = "sam21_image_registration_v1"


class CaptureRequest(Strict):
    revision: int = Field(ge=0, strict=True)
    frame_id: str | None = Field(default=None, min_length=1, max_length=150)
    capture_id: str | None = Field(default=None, min_length=1, max_length=100)


class ParentRequest(Strict):
    job_id: str = Field(min_length=1, max_length=100)
    candidate: int = Field(ge=0, le=2, strict=True)


class SelectionRequest(Strict):
    revision: int = Field(ge=0, strict=True)
    image_id: str
    points: list[tuple[float, float]] = Field(default_factory=list, max_length=32)
    labels: list[int] = Field(default_factory=list, max_length=32)
    box: tuple[float, float, float, float] | None = None
    method: Literal["alternatives", "refine"] | None = None
    parent: ParentRequest | None = None


class EditOperation(Strict):
    tool: Literal["lasso", "brush", "wand"]
    mode: Literal["add", "subtract", "replace"]
    points: list[tuple[float, float]] = Field(min_length=1, max_length=2048)
    radius: int = Field(default=12, ge=1, le=128, strict=True)
    tolerance: int = Field(default=24, ge=0, le=255, strict=True)


class EditRequest(Strict):
    revision: int = Field(ge=0, strict=True)
    image_id: str
    parent: ParentRequest
    operation: EditOperation


class RestoreRequest(Strict):
    revision: int = Field(ge=0, strict=True)
    image_id: str
    parent: ParentRequest


class ApprovalRequest(Strict):
    revision: int = Field(ge=0, strict=True)
    job_id: str
    candidate: int = Field(ge=0, le=2, strict=True)


class RevisionRequest(Strict):
    revision: int = Field(ge=0, strict=True)


class CommitRequest(Strict):
    revision: int = Field(ge=0, strict=True)
    name: str = Field(min_length=1, max_length=120)
    request_key: str = Field(min_length=1, max_length=120)
    same_object: bool
    object_id: str | None = None
    gallery_revision: int | None = Field(default=None, ge=1, strict=True)


def enrollment_router(settings, robot, recordings, authorized, managed=None, *, prefix="/api"):
    router = APIRouter(prefix=prefix + "/enrollments")
    admission = threading.RLock()
    edit_admission = threading.Lock()

    def service(store):
        if managed is None:
            return EnrollmentService(store, settings)
        cfg, pid, worker_profile = managed.effective()
        return EnrollmentService(store, cfg, expected_worker_pid=pid or 0, expected_worker_profile=worker_profile)

    def manage(action):
        with admission:
            if action == "start":
                managed.start()
                return
            with EvidenceStore(settings.assistant.data_dir) as store:
                service(store).expire()
                if store.db.execute("SELECT 1 FROM enrollment_drafts WHERE status='editing'").fetchone():
                    raise AssistantError(
                        "ENROLLMENT_BUSY",
                        "Pause or finish the active registration before stopping its worker.",
                    )
            managed.stop()

    if managed:
        router.manage_enrollment = manage

    def device_owner(request: Request, response: Response):
        authorized(request)
        # A durable, opaque same-origin device capability survives host restart
        # and re-pairing. Session authorization is still required on every call.
        owner = request.cookies.get("puppypi_registration_owner", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}", owner):
            owner = secrets.token_urlsafe(32)
            response.set_cookie(
                "puppypi_registration_owner",
                owner,
                httponly=True,
                samesite="strict",
                secure=request.url.scheme == "https",
                max_age=365 * 24 * 3600,
            )
        return owner

    # Host restart never restores registration motion exclusion implicitly.
    # Retain images/views, but require explicit stationary resume and new prompts.
    with EvidenceStore(settings.assistant.data_dir) as store, store.db:
        store.db.execute(
            "UPDATE enrollment_drafts SET status='paused',revision=revision+1 WHERE status='editing'"
        )
        store.db.execute(
            "UPDATE enrollment_jobs SET status='interrupted' WHERE status IN ('pending','running')"
        )

    def refresh_exclusion():
        # Read durable lifecycle before briefly updating the independent motion flag.
        with EvidenceStore(settings.assistant.data_dir) as store:
            active = (
                store.db.execute(
                    "SELECT 1 FROM enrollment_drafts WHERE status='editing'"
                ).fetchone()
                is not None
            )
        with robot.lock:
            if active:
                robot.enrollment_active.set()
            else:
                robot.enrollment_active.clear()

    def serialized(function):
        @wraps(function)
        def wrapped(*args, **kwargs):
            with admission:
                try:
                    return function(*args, **kwargs)
                finally:
                    refresh_exclusion()

        return wrapped

    def stationary(reserve=False):
        # No waits or disk under this lock. Client must request Stop first.
        with robot.lock:
            if (
                robot.gate.owner is not None
                or not robot.motion_stopped.is_set()
                or robot.last_ack_at is None
            ):
                raise AssistantError(
                    "ENROLLMENT_STATIONARY_ONLY",
                    "Wait for Stop/disarm acknowledgement before registration.",
                )
            if (
                robot.last_sent.vx_cm_s
                or robot.last_sent.vy_cm_s
                or robot.last_sent.yaw_rate_rad_s
            ):
                raise AssistantError(
                    "ENROLLMENT_STATIONARY_ONLY",
                    "The last adapter command is not zero.",
                )
            if reserve:
                robot.enrollment_active.set()

    def no_tracking(store):
        if store.db.execute(
            "SELECT 1 FROM tracking_sessions WHERE status IN (?,?,?,?,?)", ACTIVE
        ).fetchone():
            raise AssistantError(
                "ENROLLMENT_BUSY",
                "End interactive tracking before registering an object.",
            )

    @router.get("")
    @serialized
    def overview(session=Depends(device_owner)):
        with EvidenceStore(settings.assistant.data_dir) as store:
            return service(store).overview(session)

    @router.post("", status_code=201)
    @serialized
    def create(body: DraftRequest, session=Depends(device_owner)):
        if body.method != settings.enrollment.profile:
            raise AssistantError(
                "ENROLLMENT_PROFILE_UNSUPPORTED",
                "Unsupported registration method; no fallback.",
            )
        with EvidenceStore(settings.assistant.data_dir) as store:
            enrollment = service(store)
            if managed:
                enrollment.require_worker()
            stationary(reserve=True)
            no_tracking(store)
            return enrollment.create(
                session, body.request_key, robot.device.mode
            )

    @router.delete("/discarded")
    @serialized
    def purge(session=Depends(device_owner)):
        with EvidenceStore(settings.assistant.data_dir) as store:
            return service(store).purge_discarded(session)

    @router.get("/blobs/{sha}")
    def blob(sha: str, session=Depends(device_owner)):
        with EvidenceStore(settings.assistant.data_dir) as store:
            payload, media = EnrollmentService(store, settings).blob(sha)
            return Response(payload, media_type=media)

    @router.get("/{ident}")
    @serialized
    def detail(ident: str, session=Depends(device_owner)):
        with EvidenceStore(settings.assistant.data_dir) as store:
            svc = service(store)
            svc.expire()
            return svc.detail(ident, session)

    @router.post("/{ident}/captures", status_code=201)
    @serialized
    def capture(ident: str, body: CaptureRequest, session=Depends(device_owner)):
        stationary(reserve=True)
        if (body.frame_id is None) == (body.capture_id is None):
            raise AssistantError(
                "ENROLLMENT_SOURCE_INVALID",
                "Choose one displayed frame or recorded capture.",
            )
        if body.frame_id:
            with robot.lock:
                # Keep the original immutable JPEG. Selection never uses the
                # renderer's labels, positions or a substituted recent frame.
                frame, jpeg = robot.frame(body.frame_id, require_fresh=True)
                source = {
                    "kind": "camera_exact_jpeg",
                    "frame_id": frame.frame_id,
                    "captured_at": frame.captured_at,
                    "mode": robot.device.mode,
                    "source_age_at_pin_s": frame.age(),
                    "freshness_verified": frame.freshness_verified,
                    "received_monotonic": frame.received_monotonic,
                    "age_at_receipt_s": frame.age_at_receipt_s,
                    "capture_clock_uncertainty_s": frame.provenance.get(
                        "capture_clock_uncertainty_s"
                    ),
                    "provenance": frame.provenance,
                }
        else:
            recorded = recordings.detail(body.capture_id)
            if recorded["kind"] != "capture" or not recorded["samples"]:
                raise AssistantError(
                    "ENROLLMENT_SOURCE_INVALID", "Choose a saved single-frame capture."
                )
            sample = recorded["samples"][0]
            jpeg = recordings.image(body.capture_id, 0)
            source = {
                "kind": "recorded_capture",
                "parent_capture_id": body.capture_id,
                "frame_id": sample["frame_id"],
                "captured_at": sample["captured_at"],
                "mode": sample["mode"],
                "provenance": sample["provenance"],
                "recorded_source_age_s": sample.get("source_age_at_sample_s"),
                "capture_clock_uncertainty_s": sample["provenance"].get(
                    "capture_clock_uncertainty_s"
                ),
                "freshness_verified": sample["freshness_verified"],
            }
        with EvidenceStore(settings.assistant.data_dir) as store:
            no_tracking(store)
            return service(store).capture(
                ident, session, body.revision, jpeg, source
            )

    @router.put("/{ident}/selection", status_code=202)
    @serialized
    def selection(ident: str, body: SelectionRequest, session=Depends(device_owner)):
        stationary(reserve=True)
        with EvidenceStore(settings.assistant.data_dir) as store:
            no_tracking(store)
            return service(store).select(
                ident,
                session,
                body.revision,
                body.image_id,
                body.points,
                body.labels,
                body.box,
                body.method,
                body.parent.model_dump() if body.parent else None,
            )

    def edit_result(ident, body, session, operation):
        from teach_and_find.registration.mask_editing import MaskEditingService

        if not edit_admission.acquire(blocking=False):
            raise AssistantError(
                "ENROLLMENT_EDIT_BUSY",
                "Another mask edit is in progress; no edit was queued.",
            )
        try:
            stationary(reserve=True)
            with EvidenceStore(settings.assistant.data_dir) as store:
                no_tracking(store)
                return MaskEditingService(service(store)).apply(
                    ident,
                    session,
                    body.revision,
                    body.image_id,
                    body.parent.job_id,
                    body.parent.candidate,
                    operation,
                )
        finally:
            try:
                with admission:
                    refresh_exclusion()
            finally:
                edit_admission.release()

    @router.post("/{ident}/edits", status_code=201)
    def edit(ident: str, body: EditRequest, session=Depends(device_owner)):
        return edit_result(ident, body, session, body.operation.model_dump())

    @router.post("/{ident}/restore", status_code=201)
    def restore(ident: str, body: RestoreRequest, session=Depends(device_owner)):
        return edit_result(ident, body, session, None)

    @router.post("/{ident}/views", status_code=201)
    @serialized
    def approve(ident: str, body: ApprovalRequest, session=Depends(device_owner)):
        with EvidenceStore(settings.assistant.data_dir) as store:
            return service(store).approve(
                ident, session, body.revision, body.job_id, body.candidate
            )

    @router.post("/{ident}/reset")
    @serialized
    def reset(ident: str, body: RevisionRequest, session=Depends(device_owner)):
        with EvidenceStore(settings.assistant.data_dir) as store:
            return service(store).reset(
                ident, session, body.revision
            )

    @router.delete("/{ident}/views/{ordinal}")
    @serialized
    def remove_view(
        ident: str, ordinal: int, revision: int, session=Depends(device_owner)
    ):
        with EvidenceStore(settings.assistant.data_dir) as store:
            return service(store).remove_view(
                ident, session, revision, ordinal
            )

    @router.post("/{ident}/commit", status_code=201)
    @serialized
    def commit(ident: str, body: CommitRequest, session=Depends(device_owner)):
        with EvidenceStore(settings.assistant.data_dir) as store:
            return service(store).commit(
                ident,
                session,
                body.revision,
                body.name,
                body.request_key,
                body.same_object,
                body.object_id,
                body.gallery_revision,
            )

    @router.post("/{ident}/pause")
    @serialized
    def pause(ident: str, session=Depends(device_owner)):
        with EvidenceStore(settings.assistant.data_dir) as store:
            return service(store).pause(ident, session)

    @router.post("/{ident}/resume")
    @serialized
    def resume(ident: str, session=Depends(device_owner)):
        stationary(reserve=True)
        with EvidenceStore(settings.assistant.data_dir) as store:
            no_tracking(store)
            enrollment = service(store)
            if managed:
                enrollment.require_worker()
            return enrollment.resume(ident, session)

    @router.delete("/{ident}")
    @serialized
    def cancel(ident: str, session=Depends(device_owner)):
        with EvidenceStore(settings.assistant.data_dir) as store:
            return service(store).cancel(ident, session)

    return router
