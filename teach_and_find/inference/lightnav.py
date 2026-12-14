"""Snapshot client for the original LightNav-0.5 WebSocket service."""

from base64 import b64encode
import json
import math
import time
from urllib.parse import urlsplit

from teach_and_find.errors import AssistantError


PROFILE = "lightnav05_manual_query_snapshot_v1"
HORIZON = 10
WAYPOINT_DT_S = 0.1


class LightNavWebSocket:
    """Reset an isolated upstream episode, then submit the exact captured JPEG."""

    def __init__(self, settings, worker_url=None):
        self.settings = settings
        self.worker_url = worker_url or settings.worker_url
        url = urlsplit(self.worker_url)
        if (
            url.scheme != "ws"
            or url.hostname not in {"127.0.0.1", "localhost"}
            or url.port is None
            or url.username is not None
            or url.password is not None
            or url.path not in {"", "/"}
            or url.query
            or url.fragment
        ):
            raise ValueError("LightNav must use an explicit loopback WebSocket origin")

    def health(self):
        login = self._exchange(max(3.0, min(5.0, self.settings.request_timeout_s)))
        return {
            "ready": True,
            "profile": PROFILE,
            "model": "LightNav-0.5",
            "task": login["task"],
            "horizon": login["horizon"],
            "waypoint_dt_s": login["waypoint_dt_s"],
        }

    def infer(self, jpeg, instruction):
        reply = self._exchange(self.settings.request_timeout_s, jpeg, instruction)
        actions = reply.get("actions")
        points = actions.get("actions") if isinstance(actions, dict) else None
        stop, visible = reply.get("stop"), reply.get("visible")
        latency = reply.get("latency_ms")
        raw_text = reply.get("raw_text")
        if (
            reply.get("seq") != 1
            or reply.get("waypoint_dt_s") != WAYPOINT_DT_S
            or not isinstance(points, list)
            or len(points) != HORIZON
            or type(actions.get("step")) is not int
            or actions["step"] != 1
            or not all(isinstance(p, list) and len(p) == 3 and all(_finite(v) for v in p) for p in points)
            or type(stop) is not bool
            or (visible is not None and type(visible) is not bool)
            or (stop and any(any(point) for point in points))
            or not _finite(latency)
            or latency < 0
            or not isinstance(raw_text, str)
            or not raw_text
        ):
            raise AssistantError("WAYPOINT_INVALID_OUTPUT", "Invalid LightNav snapshot response.")
        return {
            "instruction": instruction,
            "waypoints": points,
            "waypoint_dt_s": reply["waypoint_dt_s"],
            "stop": stop,
            "visible": visible,
            "raw_text": raw_text,
            "pointing": reply.get("pointing"),
            "server_latency_ms": latency,
        }

    def _exchange(self, timeout, jpeg=None, instruction=None):
        from websockets.exceptions import WebSocketException
        from websockets.sync.client import connect

        deadline = time.monotonic() + timeout
        try:
            with connect(
                self.worker_url,
                open_timeout=timeout,
                close_timeout=0.25,
                max_size=self.settings.max_response_bytes,
                proxy=None,
            ) as connection:
                login = _request(connection, "login", {"clientId": "scout-waypoints"}, deadline)
                if (
                    login.get("task") not in {"vlnce", "tracking"}
                    or login.get("horizon") != HORIZON
                    or login.get("waypoint_dt_s") != WAYPOINT_DT_S
                ):
                    raise AssistantError(
                        "WAYPOINT_SOURCE_MISMATCH",
                        "LightNav must report vlnce or tracking, ten waypoints, and a 0.1 s interval.",
                    )
                if jpeg is None:
                    return login
                _request(connection, "reset", {"camera": "pinhole"}, deadline)
                return _request(
                    connection,
                    "next",
                    {"seq": 1, "image": b64encode(jpeg).decode("ascii"), "instruction": instruction},
                    deadline,
                )
        except (OSError, WebSocketException) as error:
            raise AssistantError(
                "WAYPOINT_TRANSPORT_FAILED", f"LightNav WebSocket transport failed ({type(error).__name__})."
            ) from error


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Nonfinite number in LightNav response")
    return number


def _request(connection, action, data, deadline):
    connection.send(json.dumps({"action": action, "data": data}))
    raw = connection.recv(timeout=max(0.0, deadline - time.monotonic()))
    try:
        response = json.loads(raw, parse_float=_finite_float, parse_constant=_finite_float)
    except (ValueError, UnicodeError) as error:
        raise AssistantError("WAYPOINT_INVALID_OUTPUT", "Invalid LightNav response JSON.") from error
    result = response.get("data") if isinstance(response, dict) else None
    if (
        not isinstance(result, dict)
        or response.get("action") != action
        or type(result.get("rc")) is not int
    ):
        raise AssistantError("WAYPOINT_INVALID_OUTPUT", "Unexpected LightNav response envelope.")
    if result["rc"] != 0:
        code = "WAYPOINT_QUERY_REJECTED" if result["rc"] == 400 else "WAYPOINT_WORKER_FAILED"
        raise AssistantError(code, f"LightNav rejected the {action} request (rc={result['rc']}).")
    return result
