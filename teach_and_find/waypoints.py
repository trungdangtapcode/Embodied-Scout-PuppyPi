"""Bounded snapshot orchestration and original model transports.

This module never imports Torch, captions a target or sends robot commands.
"""

from __future__ import annotations

from collections import OrderedDict
import hashlib
import json
import math
from pathlib import Path
import threading
import time
from urllib.parse import urlsplit
import urllib.error
import urllib.request
from uuid import uuid4

from teach_and_find.errors import AssistantError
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


class WaypointProbes:
    """One in-flight call, no queue; immutable source/result records owned by session."""

    def __init__(self, settings, runtime, transport=None):
        self.settings, self.runtime = settings, runtime
        self.is_lightnav = settings.backend == "lightnav05"
        if settings.backend not in {"minicpm", "lightnav05"}:
            raise ValueError(f"Unknown waypoint backend: {settings.backend}")
        self.profile = LIGHTNAV_PROFILE if self.is_lightnav else PROFILE
        self.transport = transport or (
            LightNavWebSocket(settings) if self.is_lightnav else MiniCPMHTTP(settings)
        )
        self.lock = threading.RLock()
        self.jobs = OrderedDict()
        self.inflight = None
        self.closed = False
        self.fault = None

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
            "dam_enabled": False,
            "input_mode": "operator_query",
            "motion_mode": "shadow_no_actuation",
            "busy": busy,
            "fault": fault,
            "latest": latest,
        }

    def backend(self):
        if not self.settings.enabled:
            return {
                "ready": False,
                "code": "WAYPOINT_DISABLED",
                "message": "Enable the manual-query profile and start its dedicated model worker.",
            }
        try:
            return self.transport.health()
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

    def submit(self, owner, frame_id, instruction, request_key):
        if not self.settings.enabled:
            raise AssistantError(
                "WAYPOINT_DISABLED",
                "The manual-query waypoint profile is disabled. DAM is not required.",
            )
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
            result = self.transport.infer(job["jpeg"], job["instruction"])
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

    def close(self):
        with self.lock:
            self.closed = True
            self._invalidate()
