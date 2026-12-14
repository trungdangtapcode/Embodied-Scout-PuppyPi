"""Contract tests at the ROS camera, live job and HTTP boundaries.

These induce synchronization failures without GPUs. The independent hosted
ROS and Gazebo evidence is recorded by tests/acceptance/world_model/.
"""

from base64 import b64decode
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from teach_and_find.camera import CameraFrame
from teach_and_find.config import WorldModelSettings
from teach_and_find.errors import AssistantError
from teach_and_find.world_model.camera_input import CameraInput
from teach_and_find.world_model.live_stream import LiveMapStream, _outcome, camera_body
from teach_and_find.world_model.worker_client import WorldWorkerClient


def camera():
    pixels = np.random.default_rng(42).integers(0, 256, (72, 96, 3), dtype=np.uint8)
    ok, jpeg = cv2.imencode(".jpg", pixels)
    assert ok
    provenance = {
        "ros_version": 1, "ros_frame_id": "lens", "camera_id": "head", "session_id": "kit-1",
        "ros_stamp_ns": "999012345678", "image_topic": "/usb_cam/image_raw",
        "intrinsics": {
            "width": 96, "height": 72, "K": [78., 0., 46., 0., 77., 35., 0., 0., 1.],
            "D": [-0.15, 0.07, 0.001, 0.002, 0.03], "source": "ros1_camera_info",
            "frame_id": "lens", "stamp_ns": "999012345678", "topic": "/usb_cam/camera_info",
            "distortion_model": "plumb_bob",
        },
    }
    sample = CameraFrame(pixels, "kit-1:1", "2026-12-13T01:00:00Z", time.monotonic(), 0, True, provenance)
    robot = SimpleNamespace(frame=lambda *, require_fresh: (sample, jpeg.tobytes()))
    return robot, CameraInput.read(robot)


def test_raw_camera_requires_matched_acquisition_and_the_complete_lens_model():
    robot, view = camera()
    session = {"session_id": "mapping"}
    assert view.timestamp == pytest.approx(999.012345678, abs=1e-9)
    assert b64decode(camera_body(view, session)["jpeg_b64"]) == robot.frame(require_fresh=True)[1]
    assert view.physical and view.calibration.values[-1] == 0.03
    raw = view.calibration.payload()
    raw["calibration"].pop()
    with pytest.raises(AssistantError, match="calibration differs"):
        view.check_map({"raw_intrinsics": raw})
    view.sample.provenance["intrinsics"]["stamp_ns"] = "999012345677"
    with pytest.raises(AssistantError, match="CameraInfo"):
        CameraInput.read(robot)


def test_receipt_cannot_claim_a_position_for_another_capture_or_nonfinite_pose():
    _, view = camera()
    session = {"session_id": "mapping"}
    response = dict(session, frame_id=5, lost=False, last_integrated_source=view.source())
    with pytest.raises(AssistantError, match="camera pose"):
        _outcome(response, view, session)
    response["pose"] = dict(x=0, y=0, z=0, yaw_deg=0, pitch_deg=float("inf"))
    with pytest.raises(AssistantError, match="camera pose"):
        _outcome(response, view, session)
    response["last_integrated_source"]["frame_id"] = "different"
    with pytest.raises(AssistantError, match="submitted camera source"):
        _outcome(response, view, session)
    with pytest.raises(AssistantError, match="different mapping session"):
        _outcome(response, view, {"session_id": "new"})


@pytest.fixture
def peer():
    started, finish = threading.Event(), threading.Event()
    requests = []

    class Connection(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def do_POST(self):
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            metadata = json.loads(self.headers["X-Frame-Metadata"])
            requests.append((self.path, raw, metadata))
            started.set()
            if not finish.wait(timeout=12):
                return
            # Close without a response after receiving the complete body.
            self.close_connection = True

        def do_GET(self):
            if self.path == "/health":
                payload = b'{"ready":true,"http_keep_alive_s":60}'
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            self.send_response(204)
            self.end_headers()

    host = ThreadingHTTPServer(("127.0.0.1", 0), Connection)
    thread = threading.Thread(target=host.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
    client = WorldWorkerClient(WorldModelSettings(worker_url=f"http://127.0.0.1:{host.server_port}"))
    thread.start()
    try:
        yield client, started, finish, requests
    finally:
        finish.set()
        client.close()
        host.shutdown()
        host.server_close()
        thread.join(timeout=2)


def test_worker_reuses_only_advertised_live_sockets_and_retires_idle_peers(peer):
    client, *_ = peer
    connections = client.reads

    def after_idle(seconds):
        last = connections.idle[-1][1]
        connections.idle[-1] = (time.monotonic() - seconds, last)
        client.request_bytes("GET", "/sessions/kit/depth.jpg", timeout=1)
        return connections.idle[-1][1]

    client.request_bytes("GET", "/sessions/kit/depth.jpg", timeout=1)
    old = connections.idle[-1][1]
    first = after_idle(4)
    assert first is not old and old.sock is None
    client.request_json("GET", "/health")
    assert after_idle(15) is first
    second = after_idle(46)
    assert second is not first and first.sock is None
    # An idle proxy can close its end sooner than the advertised timeout.
    second.sock.shutdown(2)
    assert after_idle(.01) is not second
    assert second.sock is None


def test_cancellation_owns_late_worker_and_an_unconfirmed_post_never_replays(peer):
    client, started, finish, requests = peer
    robot, view = camera()
    stream = LiveMapStream(robot, client, hz=20)
    assert stream.status()["active_seconds"] == 0
    assert stream.status()["integrated_fps"] is None
    session = {"session_id": "map-session"}
    health = {"raw_intrinsics": view.calibration.payload(), "frame_transport": "jpeg-v1"}
    stream.start("kit", health, session, view)
    try:
        assert started.wait(timeout=2)
        assert client.request_bytes("GET", "/sessions/kit/depth.jpg", timeout=1)[0] == b""
        with pytest.raises(AssistantError, match="request limit"):
            client.request_json("POST", "/sessions/kit/frame", {})
        with pytest.raises(AssistantError, match="Waiting for the previous GPU request"):
            stream.stop()
        assert stream.status()["stream_state"] == "stopping"
        with pytest.raises(AssistantError, match="still running"):
            stream.start("kit", health, {"session_id": "new"}, view)
    finally:
        finish.set()
        stream.thread.join(timeout=2)
    assert not stream.thread.is_alive()
    assert stream.status()["last_error"].startswith("WORLD_MODEL_UNAVAILABLE")
    elapsed = stream.status()["active_seconds"]
    assert elapsed >= 3
    assert stream.status()["integrated_fps"] == 0
    assert not stream.receipts()
    # The same exposure is still the camera's latest on explicit restart.
    stream.start("kit", health, session, view)
    try:
        deadline = time.monotonic() + 1
        while stream.status()["duplicate_skips"] < 2 and time.monotonic() < deadline:
            time.sleep(.01)
        assert stream.status()["duplicate_skips"] >= 2
    finally:
        stream.stop()
    assert len(requests) == 1
    path, raw, metadata = requests[0]
    assert path == "/sessions/kit/frame.jpg" and raw == view.jpeg
    assert metadata["source"] == view.source()
    assert metadata["expected_session_id"] == session["session_id"]
    assert stream.status()["integrated_frames"] == 0
    assert stream.status()["active_seconds"] > elapsed
    later = replace(view, sample=replace(view.sample, frame_id="kit-1:2"))
    with pytest.raises(AssistantError, match="did not advance"):
        stream.start("kit", health, session, later)
    stream.reset()
    assert stream.status()["active_seconds"] == 0
    assert stream.status()["integrated_fps"] is None
