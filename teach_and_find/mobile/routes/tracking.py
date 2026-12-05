"""Operator HTTP interfaces for model-backed target tracking."""

from fastapi import APIRouter, Depends, Response

from teach_and_find.mobile.requests import TrackingAnchorRequest, TrackingPromptRequest, TrackingStartRequest
from teach_and_find.storage import AssistantError, EvidenceStore
from teach_and_find.tracking.evidence import mask_bytes
from teach_and_find.tracking.service import TrackingService


def tracking_router(cfg, robot, authorized, managed=None, *, prefix="/api"):
    router = APIRouter(prefix=prefix)

    def ownership():
        return managed.info() if managed else None

    @router.get("/tracking")
    def tracking_overview(session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return TrackingService(
                store, cfg, ownership(), limit_live_storage_wait=False
            ).overview(robot.device.mode)

    @router.post("/tracking/anchors", status_code=202)
    def tracking_anchor(body: TrackingAnchorRequest, session=Depends(authorized)):
        worker = ownership()
        with robot.lock:
            if robot.enrollment_active.is_set():
                raise AssistantError("ENROLLMENT_BUSY", "Pause object registration before selecting a tracking target.")
            if robot.gate.owner is not None:
                raise AssistantError(
                    "TRACKING_STATIONARY_ONLY",
                    "Disarm motion before selecting a target.",
                )
            frame, _ = robot.frame(body.frame_id, require_fresh=True)
            with EvidenceStore(cfg.assistant.data_dir) as store:
                pinned = TrackingService(store, cfg, worker).pin(
                    frame, robot.device.mode, session, body.request_key
                )
            if managed and robot.tracking_feed and pinned["status"] == "selecting":
                robot.tracking_feed.watch(pinned["id"])
            return pinned

    @router.get("/tracking/sessions/{sid}")
    def tracking_session(sid: str, after: int = -1, renew_lease: bool = True, session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return TrackingService(
                store, cfg, ownership(), limit_live_storage_wait=False
            ).poll_session(sid, robot.device.mode, session, after, renew_lease=renew_lease)

    @router.post("/tracking/sessions/{sid}/prompts", status_code=202)
    def tracking_prompt(
        sid: str, body: TrackingPromptRequest, session=Depends(authorized)
    ):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return TrackingService(store, cfg, ownership()).prompt(
                sid,
                robot.device.mode,
                session,
                body.revision,
                body.points,
                body.labels,
                body.box,
            )

    @router.post("/tracking/sessions/{sid}/start", status_code=202)
    def tracking_start(
        sid: str, body: TrackingStartRequest, session=Depends(authorized)
    ):
        worker = ownership()
        with robot.lock:
            if robot.gate.owner is not None:
                raise AssistantError(
                    "TRACKING_STATIONARY_ONLY", "Disarm motion before tracking."
                )
            if not robot.connected:
                raise AssistantError(
                    "TRACKING_CAMERA_UNAVAILABLE", "The tracking camera is disconnected."
                )
            current, _ = robot.frame(require_fresh=True)
            with EvidenceStore(cfg.assistant.data_dir) as store:
                return TrackingService(store, cfg, worker).start(
                    sid,
                    robot.device.mode,
                    session,
                    body.revision,
                    body.candidate,
                    current_provenance=current.provenance,
                )

    @router.post("/tracking/sessions/{sid}/stop")
    def tracking_stop(sid: str, session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return TrackingService(store, cfg).stop(sid, robot.device.mode, session)

    @router.get("/tracking/masks/{digest}")
    def tracking_mask(digest: str, session=Depends(authorized)):
        with EvidenceStore(cfg.assistant.data_dir) as store:
            return Response(mask_bytes(store, digest), media_type="image/png")

    return router
