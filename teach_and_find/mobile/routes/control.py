"""Operator live status, motion commands, camera frames and control diagnostics."""

import asyncio
from contextlib import nullcontext
import json
import logging
import time
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, Response, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from teach_and_find.errors import SearchOwnerSessionEnded
from teach_and_find.library import utc_now
from teach_and_find.mobile.media.camera_frames import ConcurrentFrameReads
from teach_and_find.mobile.requests import ArmRequest, ControlObservation, DriveReleaseRequest, DriveRequest
from teach_and_find.mobile.routes.live_status import LiveStatusWindow
from teach_and_find.mobile.sessions import same_origin
from teach_and_find.storage import AssistantError, EvidenceStore, owner_key


def control_router(cfg, robot, sessions, authorized, cancel_search, telemetry, *, prefix="/api", scope=None):
    router = APIRouter(prefix=prefix)
    reads = ConcurrentFrameReads()

    @router.get("/state")
    def state(session=Depends(authorized)):
        return robot.status()

    @router.get("/frame.jpg")
    def frame(
        id: str | None = None, after: str | None = None, session=Depends(authorized),
        x_frame_read: str | None = Header(None, pattern="^[0-9a-f]{32}$"),
        x_frame_peer: str | None = Header(None, pattern="^[0-9a-f]{32}$"),
    ):
        sample, payload = robot.frame(id)
        if id is None and after == sample.frame_id:
            return Response(status_code=204, headers={"Cache-Control": "no-store"})
        if id is None and x_frame_read and reads.overlaps(session, x_frame_read, x_frame_peer, sample.frame_id):
            return Response(status_code=204, headers={"Cache-Control": "no-store", "X-Frame-Skip": "concurrent"})
        return Response(
            payload,
            media_type="image/jpeg",
            headers={
                "Cache-Control": "no-store",
                "X-Frame-Id": sample.frame_id,
                "X-Captured-At": sample.captured_at,
                "X-Host-Sent-Unix-Ms": str(time.time() * 1000),
                "X-Host-Sent-Monotonic-Ms": str(time.monotonic() * 1000),
            },
        )

    @router.post("/stop")
    def stop(stationary_only: bool = False, session=Depends(authorized)):
        if stationary_only:
            robot.stop_if_disarmed()
        else:
            robot.stop()
        cancel_search("operator_stop")
        return {"requested": "stop", "physical_result": "unverified"}

    @router.post("/control/recover", status_code=202)
    def recover_control(session=Depends(authorized)):
        result = robot.request_control_recovery()
        cancel_search("transport_recovery")
        return result

    @router.get("/control-diagnostics")
    def control_diagnostics(session=Depends(authorized)):
        with robot.lock:
            sample = robot.latest
            return {**robot.control_trace.export(), "runtime_snapshot": {
                "mode": robot.device.mode, "armed": robot.gate.owner is not None,
                "reason": robot.gate.reason,
                "stop_acknowledged": robot.motion_stopped.is_set() and robot.last_ack_at is not None,
                "last_ack_at": robot.last_ack_at, "measured_motion": robot.motion_observation(),
                "camera": {"frame_id": sample.frame_id, "captured_at": sample.captured_at,
                           "age_s": sample.age(), "encoding": sample.provenance.get("operator_encoding"),
                           "session_id": sample.provenance.get("session_id")} if sample else None,
                "events": list(robot.events)[:20],
            }}

    @router.post("/control-observations", status_code=202)
    def control_observation(body: ControlObservation, session=Depends(authorized)):
        # Client values are untrusted diagnostic reports, never authority,
        # timestamps for freshness, commands, or measured robot movement.
        with robot.lock:
            robot.control_trace.report(body.model_dump())
        if telemetry:
            value = body.model_dump(exclude={"user_agent"})
            telemetry.offer("client", value, value.get("painted_frame_id"))
        return {"accepted": True, "meaning": "client_reported_diagnostics_only"}

    def require_session(session):
        if not sessions.valid(session):
            raise AssistantError("OPERATOR_SESSION_EXPIRED", "Pair again before controlling the robot.")

    def arm(session, owner, parsed, search_id, authority):
        with authority() as selection:
            generation = None
            delegated_by = None
            with EvidenceStore(cfg.assistant.data_dir) as store:
                if search_id:
                    task = store.db.execute(
                        "SELECT status,payload_json,owner FROM searches WHERE id=?",
                        (search_id,),
                    ).fetchone()
                    if task is None or task["status"] != "running":
                        raise AssistantError(
                            "SEARCH_NOT_RUNNING",
                            "Search authority requires a running task.",
                        )
                    generation = json.loads(task["payload_json"]).get(
                        "motion_generation"
                    )
                    if not generation:
                        raise AssistantError(
                            "SEARCH_AUTHORITY_MISSING",
                            "Search has no current runtime motion authority.",
                        )
                    delegated_by = next(
                        (candidate for candidate in sessions.active_ids()
                         if owner_key(candidate) == task["owner"]),
                        None,
                    )
                active = store.db.execute(
                    "SELECT id FROM searches WHERE status IN ('queued','running')"
                ).fetchone()
                if (
                    active
                    and search_id != active[0]
                ):
                    raise AssistantError(
                        "SEARCH_BUSY",
                        "Stop the station search before manual takeover.",
                    )
            with robot.lock:
                require_session(session)
                delegation_deadline = sessions.active_deadline(delegated_by)
                if search_id and delegation_deadline is None:
                    raise SearchOwnerSessionEnded()
                result = robot.arm(
                    owner, parsed.challenge, parsed.frame_id, generation,
                    session=session, delegated_by=delegated_by,
                    delegation_deadline=delegation_deadline,
                )
                if selection is not None:
                    selection.last_motion = (scope.robot_id, robot.last_motion_grant)
                return result

    @router.websocket("/live")
    async def live(socket: WebSocket):
        session = socket.cookies.get("puppypi_session")
        if not sessions.valid(session) or not same_origin(socket.headers):
            await socket.close(code=1008)
            return
        owner = str(uuid4())
        binding = await run_in_threadpool(scope.binding, session) if scope is not None else None

        def authority():
            return scope.authority(session, binding) if scope is not None else nullcontext()

        def scoped_status():
            allowed = scope.allowed(session, binding)
            status = robot.status(owner, issue_challenge=allowed)
            if not allowed:
                status["control"]["ready"] = False
            return status

        def invoke(operation, *args):
            with authority(), robot.lock:
                require_session(session)
                return operation(*args)

        async def execute(operation, *args):
            if scope is None:
                return invoke(operation, *args)
            return await run_in_threadpool(invoke, operation, *args)

        def stop_motion(require_owner: bool):
            if require_owner:
                return robot.stop_owned(owner)
            robot.stop()
            return True

        await socket.accept()
        window = LiveStatusWindow(cfg.mobile.control_tick_s)
        try:
            while sessions.valid(session):
                delay = window.delay(time.monotonic())
                if not delay:
                    status = (await run_in_threadpool(scoped_status) if scope is not None
                              else robot.status(owner))
                    await socket.send_json(window.snapshot(status, time.monotonic()))
                    delay = cfg.mobile.control_tick_s
                try:
                    message = await asyncio.wait_for(socket.receive_json(), timeout=delay)
                except asyncio.TimeoutError:
                    continue
                try:
                    if not isinstance(message, dict):
                        raise AssistantError(
                            "INVALID_MESSAGE", "Expected a control object."
                        )
                    if message.get("type") == "status_seen" and message.keys() == {"type", "status_seq"}:
                        window.accept(message["status_seq"], time.monotonic())
                        continue
                    # A command may need an immediate status. A delivery
                    # receipt alone must never cause a send/echo loop.
                    window.due = 0.0
                    if message.get("type") == "arm":
                        parsed = ArmRequest.model_validate(message)
                        result = await run_in_threadpool(
                            arm, session, owner, parsed, socket.query_params.get("search_id"), authority
                        )
                        await socket.send_json({"type": "armed", **result})
                    elif message.get("type") == "search_disarm":
                        if not socket.query_params.get("search_id"):
                            raise AssistantError(
                                "SEARCH_AUTHORITY_MISSING",
                                "Segment disarm is reserved for search control.",
                            )
                        acknowledged = await execute(robot.disarm_search_segment, owner)
                        if not await asyncio.to_thread(acknowledged.wait, 1.0):
                            raise AssistantError(
                                "SEARCH_STOP_UNACKNOWLEDGED",
                                "Zero-motion command was not acknowledged.",
                            )
                        await socket.send_json(
                            {"type": "search_disarmed", "acknowledged_at": utc_now()}
                        )
                    elif message.get("type") == "drive":
                        parsed = DriveRequest.model_validate(message)
                        await execute(robot.drive, owner, parsed.model_dump())
                    elif message.get("type") == "release":
                        release = DriveReleaseRequest.model_validate(message)
                        await execute(robot.release, owner, release.model_dump())
                    elif message.get("type") in ("disarm", "stop"):
                        # Preserve the existing single-robot STOP on the ordered socket.
                        if await execute(stop_motion, scope is not None or message["type"] == "disarm"):
                            await run_in_threadpool(cancel_search, "operator_stop")
                    else:
                        raise AssistantError(
                            "INVALID_MESSAGE", "Unsupported operator action."
                        )
                except (AssistantError, ValidationError) as error:
                    if getattr(error, "code", None) == "OPERATOR_SESSION_EXPIRED":
                        break
                    action = message.get("type") if isinstance(message, dict) else None
                    if action not in ("arm", "drive", "release", "search_disarm", "disarm", "stop"):
                        action = None
                    with robot.lock:
                        control_reason = robot.gate.reason
                    if isinstance(message, dict) and action != "drive":
                        with robot.lock:
                            robot.control_trace.reject(owner, {}, getattr(error, "code", "INVALID_MESSAGE"), str(error))
                    logging.getLogger(__name__).warning(
                        "control_rejected action=%s code=%s",
                        action or "invalid",
                        getattr(error, "code", "INVALID_MESSAGE"),
                    )
                    robot.disconnect(owner)
                    await socket.send_json(
                        {
                            "type": "error",
                            "action": action,
                            "code": getattr(error, "code", "INVALID_MESSAGE"),
                            "control_reason": control_reason,
                            "message": str(error)
                            if isinstance(error, AssistantError)
                            else "Invalid control message; controls disarmed.",
                        }
                    )
            await socket.close(code=1008)
        except (WebSocketDisconnect, RuntimeError, OSError, ValueError):
            pass
        finally:
            robot.disconnect(owner)

    return router
