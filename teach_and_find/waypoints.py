"""Bounded snapshot orchestration and original model transports.

Snapshot previews have no motion authority. A separate, opt-in Follow run
uses the operator runtime and a fixed per-run budget.
"""

from __future__ import annotations

from collections import OrderedDict
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import threading
import time
from urllib.parse import urlsplit
import urllib.error
import urllib.request
from uuid import uuid4

from teach_and_find.errors import AssistantError
from teach_and_find.inference.follow_budget import FollowBudget
from teach_and_find.inference.lightnav import LightNavWebSocket, PROFILE as LIGHTNAV_PROFILE


PROFILE = "minicpm_manual_query_snapshot_v1"
SOURCE_REVISION = "f666593066641d2c0cef06bc17bfb1e954547674"
MODEL_REVISION = "80d32d0b091c3b340a1e4a6c78d441e8af19590e"


class MiniCPMHTTP:
    """Call the actual pinned author route, with a checked wrapper identity."""

    def __init__(self, settings):
        self.settings = settings
        url = urlsplit(settings.worker_url)
        if (
            url.scheme != "http"
            or url.hostname not in {"127.0.0.1", "localhost"}
            or url.username
            or url.password
            or url.path not in {"", "/"}
            or url.query
            or url.fragment
        ):
            raise ValueError(
                "Waypoint worker must use an explicit loopback HTTP origin"
            )
        self.origin = settings.worker_url.rstrip("/")

    def _json(self, path, *, body=None, content_type=None, timeout=None):
        request = urllib.request.Request(
            self.origin + path,
            data=body,
            headers={"Content-Type": content_type} if content_type else {},
        )
        try:
            with urllib.request.urlopen(
                request, timeout=timeout or self.settings.request_timeout_s
            ) as response:
                data = response.read(self.settings.max_response_bytes + 1)
                if len(data) > self.settings.max_response_bytes:
                    raise AssistantError(
                        "WAYPOINT_INVALID_OUTPUT",
                        "Worker response exceeds its size limit.",
                    )

                def invalid_constant(value):
                    raise ValueError(f"Nonfinite JSON constant: {value}")

                return json.loads(data, parse_constant=invalid_constant)
        except urllib.error.HTTPError as error:
            if error.code == 422:
                raise AssistantError(
                    "WAYPOINT_QUERY_REJECTED",
                    "The worker rejected this query. It must fit the original 128-token budget; shorten it explicitly.",
                ) from error
            raise AssistantError(
                "WAYPOINT_TRANSPORT_FAILED",
                "Model server failed. Restart the dedicated worker and host before retrying.",
            ) from error
        except (TimeoutError, urllib.error.URLError) as error:
            raise AssistantError(
                "WAYPOINT_TRANSPORT_FAILED",
                "Model transport failed or timed out. Restart the dedicated worker and host before retrying; native inference may still be running.",
            ) from error
        except AssistantError:
            raise
        except (ValueError, UnicodeError) as error:
            raise AssistantError(
                "WAYPOINT_INVALID_OUTPUT", "Worker returned invalid JSON."
            ) from error

    def health(self):
        info = self._json("/puppypi/provenance", timeout=0.5)
        expected = {
            "profile": PROFILE,
            "source_revision": SOURCE_REVISION,
            "model_revision": MODEL_REVISION,
            "dam_enabled": False,
            "ready": True,
        }
        if not isinstance(info, dict) or any(
            type(info.get(k)) is not type(v) or info.get(k) != v
            for k, v in expected.items()
        ):
            raise AssistantError(
                "WAYPOINT_SOURCE_MISMATCH",
                "Worker provenance does not match the selected original MiniCPM profile.",
            )
        if not str(info.get("device", "")).startswith("cuda"):
            raise AssistantError(
                "WAYPOINT_DEVICE_MISMATCH",
                "This profile requires the explicit CUDA worker.",
            )
        return info

    def infer(self, jpeg, instruction):
        self.health()
        boundary = "puppypi-" + uuid4().hex
        metadata = json.dumps(
            {
                "instruction": instruction,
                "reset": True,
                "client_control_mode": "shadow_no_actuation",
            }
        ).encode()
        body = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="json"\r\n\r\n'.encode()
            + metadata
            + f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="frame.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode()
            + jpeg
            + f"\r\n--{boundary}--\r\n".encode()
        )
        return self._json(
            "/eval_dual",
            body=body,
            content_type=f"multipart/form-data; boundary={boundary}",
        )


def validate_prediction(value, instruction):
    if not isinstance(value, dict) or value.get("instruction") != instruction:
        raise AssistantError(
            "WAYPOINT_INVALID_OUTPUT",
            "Worker did not return the exact submitted instruction.",
        )
    points = value.get("waypoints")
    velocity = value.get("base_velocity")

    def finite_row(row, length):
        return (
            isinstance(row, list)
            and len(row) == length
            and all(type(n) in {int, float} and math.isfinite(n) for n in row)
        )

    if (
        not isinstance(points, list)
        or len(points) != 8
        or not all(finite_row(p, 3) for p in points)
        or not finite_row(velocity, 3)
    ):
        raise AssistantError(
            "WAYPOINT_INVALID_OUTPUT",
            "Original output must contain eight finite (x, y, yaw) tuples and three proposed velocity components.",
        )
    if value.get("trajectory") != points:
        raise AssistantError(
            "WAYPOINT_INVALID_OUTPUT",
            "Original trajectory and waypoint fields disagree.",
        )
    for metric in ("e2e_ms", "vision_encode_ms", "policy_forward_ms"):
        if metric in value and (
            type(value[metric]) not in {int, float}
            or not math.isfinite(value[metric])
            or value[metric] < 0
        ):
            raise AssistantError(
                "WAYPOINT_INVALID_OUTPUT", f"Invalid model timing field: {metric}."
            )
    return value


def waypoints_to_drive(waypoints: list[list[float]], stop_flag: bool) -> tuple[float, float]:
    """Convert robot-local waypoints [[x_m, y_m, yaw_rad], ...] into normalized (forward, turn)."""
    if stop_flag or not waypoints:
        return 0.0, 0.0
    idx = min(6, len(waypoints) - 1)
    dx, dy, dyaw = waypoints[idx]
    end_dx, end_dy, _ = waypoints[-1]
    dist = math.hypot(dx, dy)
    end_dist = math.hypot(end_dx, end_dy)
    if dist < 0.04 and end_dist < 0.05 and abs(dyaw) < 0.12:
        return 0.0, 0.0
    heading = math.atan2(dy, dx) if dist >= 0.05 else (math.atan2(end_dy, end_dx) if end_dist >= 0.05 else dyaw)
    if abs(heading) < 0.12:
        turn = 0.0
    else:
        turn = max(-1.0, min(1.0, heading / 1.2))
    if end_dx > 0.05 and abs(heading) <= 0.75:
        forward = min(1.0, max(0.35, end_dist / 0.6)) * max(0.3, 1.0 - abs(turn) * 0.5)
    elif dx > 0.03 and abs(heading) <= 0.75:
        forward = min(1.0, max(0.3, dist / 0.45)) * max(0.3, 1.0 - abs(turn) * 0.5)
    elif end_dx < -0.08:
        forward = max(-0.8, -end_dist / 0.6)
    else:
        forward = 0.0
    return round(forward, 3), round(turn, 3)


class WaypointProbes:
    """One in-flight call, no queue; immutable source/result records owned by session."""

    def __init__(self, settings, runtime, transport=None, *, profiles=None):
        self.settings, self.runtime = settings, runtime
        self.profiles = profiles
        self.is_lightnav = settings.backend == "lightnav05"
        if settings.backend not in {"minicpm", "lightnav05"}:
            raise ValueError(f"Unknown waypoint backend: {settings.backend}")
        self.profile = LIGHTNAV_PROFILE if self.is_lightnav else PROFILE
        self.transport = transport or (
            LightNavWebSocket(settings) if self.is_lightnav else MiniCPMHTTP(settings)
        )
        tracking_url = getattr(settings, "tracking_worker_url", "")
        self.tracking_transport = (
            LightNavWebSocket(settings, tracking_url)
            if (self.is_lightnav and tracking_url)
            else None
        )
        self.lock = threading.RLock()
        self.jobs = OrderedDict()
        self.inflight = None
        self.closed = False
        self.fault = None
        self._follow_lock = threading.RLock()
        self._follow_generation = 0
        self._follow_owner = None
        self._follow_stop = threading.Event()
        self._follow_thread: threading.Thread | None = None
        self._follow_state = {
            "active": False,
            "owner": None,
            "task": "vlnce",
            "instruction": "",
            "step": 0,
            "last_command": [0.0, 0.0],
            "stop_flag": False,
            "reason": None,
            "error": None,
            "updated_at": None,
        }
        self._vendor_state = {
            "active": False,
            "target": None,
            "error": None,
        }

    def _transport_for(self, task: str = "vlnce"):
        if task == "tracking":
            if self.tracking_transport is None:
                raise AssistantError(
                    "WAYPOINT_TRACKING_DISABLED",
                    "Tracking worker is not configured (PUPPYPI_WAYPOINT_TRACKING_URL).",
                )
            return self.tracking_transport
        return self.transport

    @property
    def busy(self):
        return self.inflight is not None

    def overview(self, owner):
        with self.lock:
            self._invalidate()
            latest = next(
                (
                    self._public(j)
                    for j in reversed(self.jobs.values())
                    if j["owner"] == owner
                ),
                None,
            )
            fault = self.fault
            busy = self.busy
        return {
            "profile": self.profile,
            "enabled": self.settings.enabled,
            "actuation_enabled": self.settings.actuation_enabled,
            "tracking_available": self.tracking_transport is not None,
            "dam_enabled": False,
            "input_mode": "operator_query",
            "motion_mode": "vla_closed_loop" if self.settings.actuation_enabled else "shadow_no_actuation",
            "busy": busy,
            "fault": fault,
            "latest": latest,
            "follow": self.follow_status(owner),
            "vendor_follow": self.vendor_follow_status(),
        }

    def backend(self, task: str = "vlnce"):
        if not self.settings.enabled:
            return {
                "ready": False,
                "code": "WAYPOINT_DISABLED",
                "message": "Enable the manual-query profile and start its dedicated model worker.",
            }
        try:
            return self._transport_for(task).health()
        except AssistantError as error:
            result = {"ready": False, "code": error.code, "message": str(error)}
            if self.is_lightnav:
                return result
            path = Path(self.settings.startup_file)
            if path.is_file() and path.stat().st_size < 65536:
                try:
                    result["recorded_startup_attempt"] = json.loads(path.read_text())
                except (ValueError, OSError):
                    pass
            return result

    def submit(self, owner, frame_id, instruction, request_key, *, task: str = "vlnce"):
        if not self.settings.enabled:
            raise AssistantError(
                "WAYPOINT_DISABLED",
                "The manual-query waypoint profile is disabled. DAM is not required.",
            )
        self._transport_for(task)
        if not instruction.strip() or len(instruction) > 2000:
            raise AssistantError(
                "WAYPOINT_QUERY_INVALID",
                "Enter a nonempty instruction of at most 2,000 characters.",
            )
        with self.lock:
            existing = self._existing(owner, frame_id, instruction, request_key)
            if existing:
                return existing
        # Freeze the exact displayed evidence without network or model work under
        # the motion lock. No inference result supplies motion authority.
        with self.runtime.lock:
            if self.runtime.gate.owner is not None:
                raise AssistantError(
                    "WAYPOINT_DISARM_REQUIRED",
                    "Disarm controls before capturing an inference probe.",
                )
            frame, jpeg = self.runtime.frame(frame_id, require_fresh=True)
            generation = self.runtime.motion_generation
            age = frame.age()
            admitted_at = time.monotonic()
            try:
                provenance = json.dumps(frame.provenance, allow_nan=False)
            except (ValueError, TypeError) as error:
                raise AssistantError(
                    "WAYPOINT_INVALID_SOURCE",
                    "Camera provenance must be finite JSON metadata.",
                ) from error
        if len(provenance.encode()) > 65536:
            raise AssistantError(
                "WAYPOINT_SOURCE_TOO_LARGE",
                "Camera source metadata exceeds the probe limit.",
            )
        if len(jpeg) > self.settings.max_image_bytes:
            raise AssistantError(
                "WAYPOINT_IMAGE_TOO_LARGE",
                "The source JPEG exceeds the probe image limit.",
            )
        with self.lock:
            if self.closed:
                raise AssistantError(
                    "WAYPOINT_CLOSED", "The probe service is stopping."
                )
            existing = self._existing(owner, frame_id, instruction, request_key)
            if existing:
                return existing
            if self.fault:
                raise AssistantError("WAYPOINT_RESTART_REQUIRED", self.fault["message"])
            if self.busy:
                raise AssistantError(
                    "WAYPOINT_BUSY",
                    "An inference is already in flight. No request was queued.",
                )
            while len(self.jobs) >= self.settings.retained_jobs:
                self.jobs.popitem(last=False)
            job = {
                "id": str(uuid4()),
                "owner": owner,
                "request_key": request_key,
                "instruction": instruction,
                "task": task,
                "frame_id": frame_id,
                "captured_at": frame.captured_at,
                "source_mode": self.runtime.device.mode,
                "source_provenance": json.loads(provenance),
                "jpeg_sha256": hashlib.sha256(jpeg).hexdigest(),
                "status": "running",
                "error": None,
                "result": None,
                "roundtrip_ms": None,
                "generation": generation,
                "admitted_at": admitted_at,
                "admission_age": age,
                "jpeg": bytes(jpeg),
            }
            self.jobs[job["id"]] = job
            self.inflight = job["id"]
            timer = threading.Timer(
                self.settings.request_timeout_s, self._deadline, args=(job,)
            )
            timer.daemon = True
            threading.Thread(
                target=self._run, args=(job, timer), name="waypoint-probe", daemon=True
            ).start()
            return self._public(job)

    def _existing(self, owner, frame_id, instruction, request_key):
        self._invalidate()
        for job in self.jobs.values():
            if job["owner"] == owner and job["request_key"] == request_key:
                if job["instruction"] != instruction or job["frame_id"] != frame_id:
                    raise AssistantError(
                        "WAYPOINT_REQUEST_CONFLICT",
                        "Request key already refers to different evidence or instruction.",
                    )
                return self._public(job)
        return None

    def _invalidate(self):
        for job in self.jobs.values():
            if job["status"] == "running" and (
                self.closed or job["generation"] != self.runtime.motion_generation
            ):
                job.update(
                    status="cancelled",
                    error={
                        "code": "WAYPOINT_CONTEXT_CHANGED",
                        "message": "Stop or control context changed; late output will be discarded.",
                    },
                    result=None,
                )

    def _deadline(self, job):
        with self.lock:
            if self.closed or self.inflight != job["id"]:
                return
            error = {
                "code": "WAYPOINT_DEADLINE_EXCEEDED",
                "message": "Probe deadline exceeded. Native inference may continue; restart worker and host before retrying.",
            }
            self.fault = error
            if job["status"] == "running":
                job.update(status="failed", error=error, result=None)

    def _run(self, job, timer):
        start = time.monotonic()
        result, error = None, None
        timer.start()
        try:
            result = self._transport_for(job.get("task", "vlnce")).infer(job["jpeg"], job["instruction"])
            if not self.is_lightnav:
                result = validate_prediction(result, job["instruction"])
        except AssistantError as failure:
            error = {"code": failure.code, "message": str(failure)}
        except Exception as failure:
            error = {
                "code": "WAYPOINT_WORKER_FAILED",
                "message": f"Model transport failed: {type(failure).__name__}. No output was accepted.",
            }
        finally:
            timer.cancel()
        with self.runtime.lock, self.lock:
            self._invalidate()
            self.inflight = None
            job["roundtrip_ms"] = (time.monotonic() - start) * 1000
            # A timed-out upstream request may still hold native model work.
            if error and error["code"] in {
                "WAYPOINT_TRANSPORT_FAILED",
                "WAYPOINT_WORKER_FAILED",
            }:
                self.fault = error
            if job["status"] == "running":
                job.update(
                    status="failed" if error else "completed",
                    error=error,
                    result=None if error else result,
                )

    def _get(self, owner, job_id):
        job = self.jobs.get(job_id)
        if job is None or job["owner"] != owner:
            raise AssistantError(
                "WAYPOINT_NOT_FOUND",
                "Probe not found in this session's volatile history.",
            )
        return job

    def cancel(self, owner, job_id):
        with self.lock:
            job = self._get(owner, job_id)
            if job["status"] == "running":
                job.update(
                    status="cancelled",
                    result=None,
                    error={
                        "code": "WAYPOINT_CANCELLED",
                        "message": "Publication cancelled. Native work may continue until it returns; no new work is queued.",
                    },
                )
            return self._public(job)

    def image(self, owner, job_id):
        with self.lock:
            return self._get(owner, job_id)["jpeg"]

    def _public(self, job):
        record = {
            k: v
            for k, v in job.items()
            if k
            not in {
                "owner",
                "request_key",
                "generation",
                "admitted_at",
                "admission_age",
                "jpeg",
            }
        }
        record["source_age_s"] = job["admission_age"] + max(
            0, time.monotonic() - job["admitted_at"]
        )
        return record

    def follow_status(self, owner=None):
        with self._follow_lock:
            state = dict(self._follow_state)
            state.pop("owner", None)
            return state

    def start_follow(self, owner, instruction, *, task: str = "vlnce"):
        if not self.settings.enabled:
            raise AssistantError(
                "WAYPOINT_DISABLED",
                "The manual-query waypoint profile is disabled.",
            )
        if not self.settings.actuation_enabled:
            raise AssistantError(
                "WAYPOINT_ACTUATION_DISABLED",
                "Closed-loop VLA actuation is disabled by default. Enable PUPPYPI_WAYPOINT_ACTUATION_ENABLED=1 to run.",
            )
        self._transport_for(task)
        clean = instruction.strip()
        if not clean or len(instruction) > 2000:
            raise AssistantError(
                "WAYPOINT_QUERY_INVALID",
                "Enter a nonempty instruction of at most 2,000 characters.",
            )
        generation = self._retire_follow("replaced")
        with self._follow_lock:
            if self._follow_thread and self._follow_thread.is_alive():
                raise AssistantError("WAYPOINT_BUSY", "The previous VLA request is still finishing.")
        with self.runtime.lock:
            motion_gen = self.runtime.motion_generation
        # Disk access must never hold a motion lock or undo a concurrent Stop.
        budget = FollowBudget.capture(self.profiles)
        vla_owner = f"vla:{owner}:{uuid4().hex[:8]}"
        status = self.runtime.status(issue_challenge=True)
        frame_id = (status.get("camera") or {}).get("frame_id")
        challenge = (status.get("control") or {}).get("challenge")
        if not frame_id or not challenge:
            raise AssistantError("CAMERA_UNAVAILABLE", "Wait for a fresh displayed camera frame before starting VLA.")
        with self._follow_lock:
            if self.closed or generation != self._follow_generation:
                raise AssistantError("WAYPOINT_CONTEXT_CHANGED", "Follow was cancelled before startup.")
            arm_info = self.runtime.arm(
                vla_owner,
                challenge,
                frame_id,
                motion_generation=motion_gen,
                session=owner,
            )
            epoch = arm_info["epoch"]
            self._follow_owner = vla_owner
            self._follow_stop = threading.Event()
            stop_event = self._follow_stop
            self._follow_state = {
                "active": True,
                "owner": owner,
                "task": task,
                "instruction": clean,
                "profile_revision": budget.revision,
                "loop_limit": budget.possible_calls,
                "max_duration_s": budget.max_duration_s,
                "inference_hz": budget.inference_hz,
                "step": 0,
                "last_command": [0.0, 0.0],
                "stop_flag": False,
                "reason": None,
                "error": None,
                "updated_at": time.time(),
            }
            thread = threading.Thread(
                target=self._follow_loop,
                args=(owner, vla_owner, clean, task, epoch, motion_gen, stop_event, budget),
                daemon=True,
                name="vla-waypoint-follow",
            )
            self._follow_thread = thread
            thread.start()
        return self.follow_status(owner)

    def _signal_follow_stop(self, reason, expected=None):
        with self._follow_lock:
            if not self._follow_state["active"] or (expected and expected is not self._follow_stop):
                return
            owner = self._follow_owner
            self._follow_stop.set()
            self._follow_state.update(
                active=False, reason=reason, last_command=[0.0, 0.0], updated_at=time.time(),
            )
        # A slow model may still be working. Revoke only this run's grant now.
        self.runtime.stop_owned(owner, reason)

    def _retire_follow(self, reason):
        with self._follow_lock:
            self._follow_generation += 1
            generation = self._follow_generation
            thread, event = self._follow_thread, self._follow_stop
        self._signal_follow_stop(reason, event)
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        return generation

    def stop_follow(self, owner=None, reason="operator_stop"):
        self._retire_follow(reason)
        return self.follow_status(owner)

    def _follow_loop(self, owner, vla_owner, instruction, task, epoch, motion_gen, stop_event, budget):
        seq = 0
        previous_frame = None
        next_call = time.monotonic()
        deadline = next_call + budget.max_duration_s
        expiry = threading.Timer(
            budget.max_duration_s, self._signal_follow_stop, args=("vla_time_limit", stop_event),
        )
        end_reason = "operator_stop"
        end_error = None
        transport = self._transport_for(task)
        try:
            expiry.start()
            while not stop_event.is_set() and not self.closed:
                if seq >= budget.limit:
                    end_reason = budget.limit_reason
                    break
                if stop_event.wait(max(0.0, min(next_call, deadline) - time.monotonic())):
                    break
                if time.monotonic() >= deadline:
                    end_reason = "vla_time_limit"
                    break
                with self.runtime.lock:
                    current_gen = self.runtime.motion_generation
                if current_gen != motion_gen:
                    end_reason = "stop_revoked"
                    break
                status = self.runtime.status(issue_challenge=False)
                frame_id = (status.get("camera") or {}).get("frame_id")
                if not frame_id or frame_id == previous_frame:
                    stop_event.wait(0.05)
                    continue
                try:
                    frame, jpeg = self.runtime.frame(
                        frame_id, require_fresh=True
                    )
                    captured_at = frame.captured_at
                    source_age = frame.age()
                    source_mode = getattr(frame, "source_mode", None) or (
                        frame.provenance.get("source_mode") if isinstance(frame.provenance, dict) else None
                    ) or "camera"
                except AssistantError:
                    stop_event.wait(0.05)
                    continue
                if len(jpeg) > self.settings.max_image_bytes:
                    end_reason = "image_too_large"
                    break
                start = time.monotonic()
                if start >= deadline:
                    end_reason = "vla_time_limit"
                    break
                with self._follow_lock:
                    if stop_event.is_set() or self.closed:
                        break
                    # Charge every admitted call, including a failed transport.
                    seq += 1
                    self._follow_state.update(step=seq, updated_at=time.time())
                next_call = start + 1.0 / budget.inference_hz
                previous_frame = frame_id
                result = transport.infer(jpeg, instruction)
                roundtrip_ms = (time.monotonic() - start) * 1000
                if stop_event.is_set() or self.closed:
                    break
                if time.monotonic() >= deadline:
                    end_reason = "vla_time_limit"
                    break
                stop_flag = bool(result.get("stop"))
                waypoints = result.get("waypoints") or []
                forward, turn = waypoints_to_drive(waypoints, stop_flag)
                print(
                    f"[VLA step={seq} task={task}] instr={instruction!r} stop={stop_flag} visible={result.get('visible')} "
                    f"wp3={waypoints[min(3, len(waypoints)-1)] if waypoints else None} "
                    f"wp_end={waypoints[-1] if waypoints else None} "
                    f"-> forward={forward} turn={turn} ({roundtrip_ms:.0f}ms)",
                    flush=True,
                )
                job_id = uuid4().hex[:12]
                with self.lock:
                    self.jobs[job_id] = {
                        "id": job_id,
                        "owner": owner,
                        "request_key": f"vla-{job_id}",
                        "generation": motion_gen,
                        "admitted_at": time.monotonic(),
                        "admission_age": source_age,
                        "jpeg": jpeg,
                        "instruction": instruction,
                        "task": task,
                        "frame_id": frame_id,
                        "captured_at": captured_at,
                        "source_mode": source_mode,
                        "source_age_s": source_age,
                        "status": "completed",
                        "error": None,
                        "result": result,
                        "roundtrip_ms": roundtrip_ms,
                    }
                    while len(self.jobs) > self.settings.retained_jobs:
                        self.jobs.popitem(last=False)
                if stop_flag:
                    with self._follow_lock:
                        self._follow_state.update(
                            step=seq,
                            last_command=[0.0, 0.0],
                            stop_flag=True,
                            updated_at=time.time(),
                        )
                    end_reason = "model_stop"
                    break
                cmd_status = self.runtime.status(issue_challenge=True)
                if stop_event.is_set() or self.closed:
                    break
                if time.monotonic() >= deadline:
                    end_reason = "vla_time_limit"
                    break
                with self.runtime.lock:
                    current_gen = self.runtime.motion_generation
                if current_gen != motion_gen:
                    end_reason = "stop_revoked"
                    break
                cmd_frame = (cmd_status.get("camera") or {}).get("frame_id")
                cmd_challenge = (cmd_status.get("control") or {}).get("challenge")
                if not cmd_frame or not cmd_challenge:
                    end_reason = "control_unavailable"
                    break
                self.runtime.drive(
                    vla_owner,
                    {
                        "epoch": epoch,
                        "sequence": seq,
                        "challenge": cmd_challenge,
                        "frame_id": cmd_frame,
                        "forward": forward,
                        "turn": turn,
                    },
                )
                with self._follow_lock:
                    self._follow_state.update(
                        step=seq,
                        last_command=[forward, turn],
                        stop_flag=False,
                        updated_at=time.time(),
                    )
        except AssistantError as exc:
            end_reason = exc.code
            end_error = {"code": exc.code, "message": str(exc)}
        except Exception as exc:
            end_reason = "vla_loop_failed"
            end_error = {"code": "WAYPOINT_FOLLOW_FAILED", "message": str(exc)}
        finally:
            expiry.cancel()
            try:
                self.runtime.stop_owned(vla_owner, end_reason)
            except Exception:
                pass
            with self._follow_lock:
                self._follow_state.update(
                    active=False,
                    last_command=[0.0, 0.0],
                    reason=self._follow_state.get("reason") or end_reason,
                    error=None if stop_event.is_set() else end_error,
                    updated_at=time.time(),
                )

    def vendor_follow_status(self):
        with self._follow_lock:
            return dict(self._vendor_state)

    def start_vendor_follow(self, owner, target: str):
        if not self.settings.actuation_enabled:
            raise AssistantError(
                "WAYPOINT_ACTUATION_DISABLED",
                "Actuation is disabled by default. Enable PUPPYPI_WAYPOINT_ACTUATION_ENABLED=1 to run.",
            )
        if target not in {"red", "green", "blue", "apriltag"}:
            raise AssistantError("INVALID_VENDOR_TARGET", f"Unsupported target: {target}")
        if shutil.which("docker") is None:
            raise AssistantError("VENDOR_UNAVAILABLE", "Docker is not available on this host.")
        self.stop_follow(reason="vendor_follow")
        self.runtime.stop("vendor_follow")
        self.stop_vendor_follow()
        inner = (
            "source /opt/ros/noetic/setup.bash && "
            "source /home/ubuntu/puppypi/devel/setup.bash && "
            f"exec python3 /tmp/kit_follow_runner.py --target {target}"
        )
        proc = subprocess.run(
            ["docker", "exec", "-d", "puppypi", "bash", "-c", f"{inner} > /tmp/puppypi-vendor-follow.log 2>&1"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if proc.returncode != 0:
            err = proc.stderr.strip() or proc.stdout.strip() or "Failed to start vendor tracking."
            with self._follow_lock:
                self._vendor_state = {"active": False, "target": None, "error": err}
            raise AssistantError("VENDOR_START_FAILED", err)
        with self._follow_lock:
            self._vendor_state = {"active": True, "target": target, "error": None}
        return self.vendor_follow_status()

    def stop_vendor_follow(self):
        if shutil.which("docker") is not None:
            subprocess.run(
                [
                    "docker", "exec", "puppypi", "bash", "-c",
                    "pkill -INT -f 'kit_follow_runner.py|color_tracking_demo.py|apriltag_tracking_demo.py' || true; "
                    "source /opt/ros/noetic/setup.bash && source /home/ubuntu/puppypi/devel/setup.bash && "
                    "rostopic pub -1 /puppy_control/velocity/autogait puppy_control/Velocity '{x: 0.0, y: 0.0, yaw_rate: 0.0}' >/dev/null 2>&1 || true",
                ],
                capture_output=True,
                timeout=10,
            )
        with self._follow_lock:
            self._vendor_state = {"active": False, "target": None, "error": None}
        return self.vendor_follow_status()

    def close(self):
        self.stop_follow(reason="server_shutdown")
        if self.vendor_follow_status()["active"]:
            self.stop_vendor_follow()
        with self.lock:
            self.closed = True
            self._invalidate()
