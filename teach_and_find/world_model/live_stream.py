"""Single-producer live mapping. No command connection or replay queue."""

from __future__ import annotations

from base64 import b64encode
from collections import Counter, deque
import hashlib
import math
import threading
import time

from teach_and_find.errors import AssistantError
from teach_and_find.world_model.camera_input import CameraInput
from teach_and_find.world_model.preprocessing import assess_frame_quality


def camera_body(view: CameraInput, session: dict, *, binary=False) -> dict:
    body = ({"sha256": hashlib.sha256(view.jpeg).hexdigest()} if binary else
            {"jpeg_b64": b64encode(view.jpeg).decode("ascii")})
    if session.get("session_id"):
        body.update(expected_session_id=session["session_id"], source=view.source())
    elif view.physical:
        raise AssistantError("WORLD_MODEL_INVALID_OUTPUT", "Missing GPU mapping session identity.")
    return body


def _outcome(response: dict, view: CameraInput, session: dict) -> str:
    if session.get("session_id") and response.get("session_id") != session["session_id"]:
        raise AssistantError("WORLD_MODEL_INVALID_OUTPUT", "GPU replied for a different mapping session.")
    if response.get("skipped") in ("PAUSED", "MOTION_BLUR", "TOO_DARK"):
        return response["skipped"]
    if response.get("lost") is True:
        return "LOST"
    if response.get("merged") is False:
        return "BUFFERED"
    if (response.get("merged") is not True and
            (response.get("lost") is not False or not isinstance(response.get("frame_id"), int))):
        raise AssistantError("WORLD_MODEL_INVALID_OUTPUT", "Missing GPU frame result.")
    if view.physical and response.get("last_integrated_source") != view.source():
        raise AssistantError("WORLD_MODEL_INVALID_OUTPUT", "GPU did not confirm the submitted camera source.")
    if view.physical:
        pose = response.get("pose") or {}
        if not isinstance(pose, dict) or any(
            type(pose.get(k)) not in (int, float) or not math.isfinite(pose[k])
            for k in ("x", "y", "z", "yaw_deg", "pitch_deg")
        ):
            raise AssistantError("WORLD_MODEL_INVALID_OUTPUT", "Missing or invalid camera pose.")
    return "INTEGRATED"


class LiveMapStream:
    """Lifecycle callers serialize start/stop. The producer owns the camera cursor."""

    def __init__(self, robot, client, hz: float):
        if not math.isfinite(hz) or hz <= 0:
            raise ValueError("Invalid world model stream frequency.")
        self.robot = robot
        self.client = client
        self.default_hz = hz
        self.lock = threading.Lock()
        self.thread = None
        self.cancel = threading.Event()
        self.reset()

    def reset(self):
        with self.lock:
            self.state = "idle"
            self.hz = self.default_hz
            self.profile_revision = None
            self.agent = None
            self.session_id = None
            self.error = None
            self.last_seen = None
            self.last_stamp = None
            self.prev_gray = None
            self.source = None
            self.counts = Counter()
            self.recent = deque(maxlen=64)
            self.active_seconds = 0.0
            self.active_since = None

    def receipts(self) -> list[dict]:
        with self.lock:
            return list(self.recent)

    def status(self) -> dict:
        with self.lock:
            c = self.counts
            last = self.recent[-1] if self.recent else {}
            elapsed = self.active_seconds
            if self.active_since is not None:
                elapsed += time.monotonic() - self.active_since
            return {
                "streaming_agent_id": self.agent, "stream_state": self.state,
                "stream_hz": self.hz, "profile_revision": self.profile_revision,
                "submitted_frames": c["submitted"], "integrated_frames": c["INTEGRATED"],
                "active_seconds": elapsed,
                "integrated_fps": c["INTEGRATED"] / elapsed if elapsed > 0 else None,
                "duplicate_skips": c["duplicate"], "static_skips": c["static"],
                "blur_skips": c["MOTION_BLUR"], "dark_skips": c["TOO_DARK"],
                "lost_frames": c["LOST"], "buffered_frames": c["BUFFERED"],
                "missed_ticks": c["missed"], "last_error": self.error,
                "last_frame_id": last.get("frame_id"), "last_step_ms": last.get("step_ms"),
                "last_result": last.get("outcome"), "source": self.source,
            }

    def stop(self, *, paused=False):
        with self.lock:
            self.cancel.set()
            thread = self.thread
            self.state = "stopping"
        if thread is not None:
            thread.join(timeout=3.0)
            if thread.is_alive():
                raise AssistantError("WORLD_MODEL_REJECTED", "Waiting for the previous GPU request to finish.")
        with self.lock:
            self.state = "paused" if paused else "idle"

    def start(self, aid: str, health: dict, session: dict, view: CameraInput, *, profile=None):
        if self.thread is not None and self.thread.is_alive():
            raise AssistantError("WORLD_MODEL_REJECTED", "Previous mapping stream is still running.")
        if self.agent != aid or self.session_id != session.get("session_id"):
            self.reset()
            previous = session.get("last_source") or {}
            self.last_seen = previous.get("frame_id")
            self.last_stamp = int(previous.get("ros_stamp_ns") or 0)
        self._check_source(view, session.get("last_source"))
        with self.lock:
            self.hz = profile.settings.mapping.stream_hz if profile else self.default_hz
            self.period = 1.0 / self.hz
            self.profile_revision = profile.revision if profile else None
            self.agent = aid
            self.session_id = session.get("session_id")
            self.cancel = threading.Event()
            self.state = "streaming"
            self.error = None
            self.thread = threading.Thread(
                target=self._run, args=(aid, health, session, self.cancel),
                name="world-model-stream", daemon=True,
            )
            self.thread.start()

    def _check_source(self, view: CameraInput, previous: dict | None):
        current = view.source()
        if previous and any(previous.get(key) != value for key, value in current.items()
                            if key not in ("frame_id", "ros_stamp_ns")):
            raise AssistantError("CAMERA_SESSION_CHANGED", "Camera changed. Start a new session and align it.")
        if view.physical and self.last_stamp and view.sample.frame_id != self.last_seen:
            if int(current["ros_stamp_ns"]) <= self.last_stamp:
                raise AssistantError("STALE_FRAME", "ROS acquisition time did not advance.")

    def _step(self, aid, health, session, cancel):
        view = CameraInput.read(self.robot)
        view.check_map(health)
        self._check_source(view, self.source)
        sample = view.sample
        if sample.frame_id == self.last_seen:
            with self.lock:
                self.counts["duplicate"] += 1
            return
        source = view.source()
        self.last_seen = sample.frame_id
        self.last_stamp = int(source.get("ros_stamp_ns") or 0)
        quality, gray = assess_frame_quality(
            view.rgb, prev_gray=self.prev_gray, min_sharpness=0.0, min_luma=0.0,
            min_motion_delta=0.45 if self.counts["INTEGRATED"] >= 2 else 0.0,
        )
        if quality.reason == "STATIC_FRAME":
            with self.lock:
                self.counts["static"] += 1
            return

        transport = health.get("frame_transport", "json-v1")
        if transport not in ("jpeg-v1", "json-v1"):
            raise AssistantError("WORLD_MODEL_INVALID_OUTPUT", "Unknown camera upload protocol.")
        binary = transport == "jpeg-v1"
        payload = camera_body(view, session, binary=binary)
        payload["timestamp"] = view.timestamp
        started = time.monotonic()
        with self.lock:
            if cancel.is_set():
                return
            self.counts["submitted"] += 1
            self.source = source
        if binary:
            response = self.client.request_json(
                "POST", f"/sessions/{aid}/frame.jpg", payload, jpeg=view.jpeg, timeout=15.0,
            )
            if response.get("jpeg_sha256") != payload["sha256"]:
                raise AssistantError("WORLD_MODEL_INVALID_OUTPUT", "GPU did not confirm the exact camera JPEG.")
        else:
            response = self.client.request_json("POST", f"/sessions/{aid}/frame",
                                                {**payload, "is_test": False}, timeout=15.0)
        outcome = _outcome(response, view, session)
        if outcome == "INTEGRATED":
            self.prev_gray = gray
        receipt = {
            "frame_id": sample.frame_id, "ros_stamp_ns": source["ros_stamp_ns"],
            "capture_unix_ns": str(sample.provenance["capture_unix_ns"])
            if sample.provenance.get("capture_unix_ns") is not None else None,
            "captured_at": sample.captured_at, "session_id": session.get("session_id"),
            "worker_frame_id": response.get("frame_id"), "outcome": outcome,
            "transport": transport, "jpeg_bytes": len(view.jpeg), "jpeg_sha256": response.get("jpeg_sha256"),
            "worker_ms": response.get("worker_ms"),
            "transport_timing": response.get("transport_timing") if binary else None,
            "step_ms": round((time.monotonic() - started) * 1000, 1),
            "age_at_submit_ms": round(sample.age(started) * 1000, 1),
            "age_at_result_ms": round(sample.age() * 1000, 1),
            "is_keyframe": response.get("is_keyframe"), "relocalized": response.get("relocalized"),
            "pose": response.get("pose") if outcome == "INTEGRATED" else None,
            "sharpness": round(quality.sharpness, 2), "luma": round(quality.luma, 2),
        }
        with self.lock:
            self.recent.append(receipt)
            self.counts[outcome] += 1
            if outcome == "PAUSED" and not cancel.is_set():
                self.state = "paused"
                cancel.set()

    def _run(self, aid, health, session, cancel):
        next_tick = time.monotonic()
        # Match the lifetime of this session's receipt counts. Include time
        # spent waiting for RGB, the remote GPU, and outstanding work on stop.
        with self.lock:
            self.active_since = next_tick
        try:
            while not cancel.is_set():
                self._step(aid, health, session, cancel)
                next_tick += self.period
                now = time.monotonic()
                if now > next_tick:
                    missed = math.ceil((now - next_tick) / self.period)
                    next_tick += missed * self.period
                    with self.lock:
                        self.counts["missed"] += missed
                cancel.wait(max(0.0, next_tick - now))
        except Exception as err:
            with self.lock:
                self.error = f"{getattr(err, 'code', type(err).__name__)}: {err}"
                if not cancel.is_set():
                    self.state = "error"
        finally:
            with self.lock:
                self.active_seconds += time.monotonic() - self.active_since
                self.active_since = None
                if self.state == "stopping":
                    self.state = "idle"
