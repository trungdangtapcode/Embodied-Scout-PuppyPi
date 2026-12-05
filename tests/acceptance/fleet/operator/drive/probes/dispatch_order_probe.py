"""Test-only barrier and tap around the actual Gazebo relay command write."""

import json
from pathlib import Path
from threading import local
import time

from teach_and_find.sim import gazebo_device


PROBE = Path("/management/dispatch-probe")
STATE = local()
socket_api = gazebo_device.socket


class ObservedJson:
    def __getattr__(self, name):
        return getattr(json, name)

    def dumps(self, payload, *args, **kwargs):
        encoded = json.dumps(payload, *args, **kwargs)
        forward = payload.get("velocity_fields", {}).get("x")
        trigger = PROBE / "pause-next-motion"
        if payload.get("op") != "drive" or not forward or not trigger.exists():
            return encoded
        trigger.unlink()
        STATE.observing = True
        prepared = PROBE / "command-prepared.tmp"
        prepared.write_text(json.dumps({"forward_cm_s": forward, "prepared_unix_ns": time.time_ns()}))
        prepared.replace(PROBE / "command-prepared")
        deadline = time.monotonic() + 4
        while not (PROBE / "resume-dispatch").exists():
            if time.monotonic() >= deadline:
                (PROBE / "barrier-timed-out").touch()
                raise TimeoutError("Acceptance dispatch barrier timed out.")
            time.sleep(0.005)
        return encoded


class ObservedSocket:
    def __init__(self, socket):
        self.socket = socket

    def __getattr__(self, name):
        return getattr(self.socket, name)

    def sendall(self, data):
        self.socket.sendall(data)
        if data[:1] == b"C" and getattr(STATE, "observing", False):
            payload = json.loads(data[5:])
            record = {"sent_unix_ns": time.time_ns(), "operation": payload["op"],
                      "velocity": payload.get("velocity_fields")}
            with (PROBE / "packets.jsonl").open("a") as log:
                log.write(json.dumps(record) + "\n")


class ObservedSockets:
    def __getattr__(self, name):
        return getattr(socket_api, name)

    def create_connection(self, *args, **kwargs):
        return ObservedSocket(socket_api.create_connection(*args, **kwargs))


gazebo_device.json = ObservedJson()
gazebo_device.socket = ObservedSockets()
