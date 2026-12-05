"""Framed SDK socket tests without a worker or hardware."""

import json
import socket
import threading
import time

import pytest

from robot_runtime.puppypi_sim.sdk_wire import FrameTimeout, HEADER, MAX_BODY_BYTES, read_frame
from robot_runtime.puppypi_sim.vendor_sdk import SdkRpcTimeout, VendorSdkBackend


class Reader:
    def __init__(self, chunks):
        self.chunks = iter(chunks)
        self.calls = 0

    def recv(self, length):
        self.calls += 1
        chunk = next(self.chunks)
        assert len(chunk) <= length
        return chunk


def test_available_frame_uses_one_read_and_fragmented_frame_is_preserved():
    body = b'{"op":"sample"}'
    full = HEADER.pack(len(body)) + body
    ready = Reader([full])
    assert read_frame(ready) == body
    assert ready.calls == 1
    assert read_frame(Reader([full[:2], full[2:7], full[7:]])) == body


def test_rejects_oversized_frames_and_unexpected_pipelining():
    with pytest.raises(ValueError, match="length"):
        read_frame(Reader([HEADER.pack(MAX_BODY_BYTES + 1)]))
    with pytest.raises(ValueError, match="Pipelined"):
        read_frame(Reader([HEADER.pack(1) + b"a" + HEADER.pack(1) + b"b"]))


def test_short_body_cannot_extend_absolute_deadline():
    receiver, sender = socket.socketpair()
    with receiver, sender:
        sender.sendall(HEADER.pack(10) + b"x")
        with pytest.raises(FrameTimeout) as error:
            read_frame(receiver, time.monotonic() + .03)
    assert error.value.stage == "body"


def test_late_send_completion_is_reported_before_waiting_for_a_reply(capsys):
    class DelayedReturnSocket(socket.socket):
        def sendall(self, data):
            super().sendall(data)
            time.sleep(.06)

    bridge, guest = socket.socketpair()
    with DelayedReturnSocket(fileno=bridge.detach()) as delayed, guest:
        backend = VendorSdkBackend.__new__(VendorSdkBackend)
        backend.io = threading.Lock()
        backend.trace_rpc = True
        backend.config = {"vendor_sdk_io_timeout_s": .05}
        backend.sock = delayed
        with pytest.raises(SdkRpcTimeout) as error:
            backend.rpc({"op": "sample"})
        request = json.loads(read_frame(guest, time.monotonic() + .05))

    trace = json.loads(capsys.readouterr().out)
    assert error.value.stage == trace["stage"] == "request_send_late"
    assert request["op"] == "sample"
    assert request["deadline_monotonic"] == error.value.deadline_monotonic
    assert trace["marks"]["send_completed"]["monotonic"] >= request["deadline_monotonic"]
    assert "receive_started" not in trace["marks"]
