"""Bounded HTTP transport for the loopback ARTDECO worker."""

from __future__ import annotations

from contextlib import contextmanager
import http.client
import json
import select
from typing import Any, Optional
import threading
import time
from urllib.parse import urlsplit

from teach_and_find.errors import AssistantError


class _Connections:
    """Bound live sockets and callers waiting for a slot. Never replay requests."""

    def __init__(self, host: str, port: int, capacity: int, *, waiting: int = 0):
        self.host = host
        self.port = port
        self.admission = threading.BoundedSemaphore(capacity + waiting)
        self.available = threading.BoundedSemaphore(capacity)
        self.lock = threading.Lock()
        self.idle: list[tuple[float, http.client.HTTPConnection]] = []
        self.retire_after_s = 3.0
        self.closed = False

    @contextmanager
    def borrow(self, timeout: float):
        if not self.admission.acquire(blocking=False):
            raise AssistantError("WORLD_MODEL_REJECTED", "The GPU request limit was reached.")
        connection = None
        acquired = False
        try:
            start = time.monotonic()
            acquired = self.available.acquire(timeout=min(2.0, timeout / 2))
            if not acquired:
                raise AssistantError("WORLD_MODEL_REJECTED", "GPU read slots are busy. Refresh the view.")
            timeout -= time.monotonic() - start
            with self.lock:
                if self.closed:
                    raise AssistantError("WORLD_MODEL_UNAVAILABLE", "Mapping transport closed.")
                # Retire sockets well before the worker's idle timeout.
                while self.idle:
                    released, candidate = self.idle.pop()
                    # An idle HTTP/1.1 connection must have no unread data.
                    # Readability here usually means the tunnel sent FIN.
                    if (time.monotonic() - released < self.retire_after_s
                            and candidate.sock is not None
                            and not select.select([candidate.sock], [], [], 0)[0]):
                        connection = candidate
                        break
                    candidate.close()
            if connection is None:
                connection = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
            elif connection.sock is not None:
                connection.timeout = timeout
                connection.sock.settimeout(timeout)
            yield connection
            with self.lock:
                if not self.closed and connection.sock is not None:
                    self.idle.append((time.monotonic(), connection))
                    connection = None
        finally:
            if connection is not None:
                connection.close()
            if acquired:
                self.available.release()
            self.admission.release()

    def close(self) -> None:
        with self.lock:
            self.closed = True
            for _, connection in self.idle:
                connection.close()
            self.idle.clear()


class WorldWorkerClient:
    """Bounded loopback HTTP client for the ARTDECO Unified World GPU worker."""

    def __init__(self, settings):
        self.settings = settings
        url = urlsplit(settings.worker_url)
        if (
            url.scheme != "http"
            or url.hostname not in {"127.0.0.1", "localhost"}
            or url.port is None
            or url.username
            or url.password
            or url.path not in {"", "/"}
            or url.query
            or url.fragment
        ):
            raise ValueError("World model worker must use an explicit loopback HTTP origin")
        self.origin = settings.worker_url.rstrip("/")
        self.frames = _Connections(url.hostname, url.port, 1)
        # Old browser reads can finish after leaving the workspace or pressing
        # Pause. Neither those reads nor the render loop may occupy the action lane.
        self.actions = _Connections(url.hostname, url.port, 1)
        self.reads = _Connections(url.hostname, url.port, 3, waiting=4)

    def close(self) -> None:
        self.frames.close()
        self.actions.close()
        self.reads.close()

    def _send_raw(
        self,
        method: str,
        path: str,
        body: Optional[dict] = None,
        *,
        jpeg: Optional[bytes] = None,
        timeout: Optional[float] = None,
        timing: Optional[dict] = None,
    ) -> tuple[bytes, dict[str, str]]:
        if jpeg is not None:
            metadata = json.dumps(body, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
            headers = {"Content-Type": "image/jpeg", "X-Frame-Metadata": metadata}
            payload = jpeg
        else:
            payload = json.dumps(body).encode("utf-8") if body is not None else None
            headers = {"Content-Type": "application/json"} if payload is not None else {}
        if path.endswith(("/frame", "/frame.jpg")):
            lane = self.frames
        elif method.upper() == "GET" or path == "/maps/render_view":
            lane = self.reads
        else:
            lane = self.actions
        try:
            with lane.borrow(timeout or self.settings.request_timeout_s) as conn:
                reused = conn.sock is not None
                before = time.monotonic()
                conn.request(method.upper(), path, body=payload, headers=headers)
                written = time.monotonic()
                with conn.getresponse() as resp:
                    headers_at = time.monotonic()
                    if not 200 <= resp.status < 300:
                        try:
                            detail = str(json.loads(resp.read(4096)).get("detail") or f"HTTP {resp.status}")
                        except (AttributeError, ValueError):
                            detail = f"HTTP {resp.status}"
                        if resp.status in {400, 404, 409, 422}:
                            raise AssistantError("WORLD_MODEL_REJECTED", detail)
                        raise AssistantError("WORLD_MODEL_TRANSPORT_FAILED", f"GPU worker error: {detail}")
                    expected = resp.length
                    raw = resp.read(self.settings.max_response_bytes + 1)
                    if len(raw) > self.settings.max_response_bytes or (expected is not None and len(raw) != expected):
                        raise AssistantError("WORLD_MODEL_INVALID_OUTPUT", "Invalid worker response length.")
                    if timing is not None:
                        timing.update(
                            connection_reused=reused,
                            request_write_ms=round(1000 * (written - before), 1),
                            wait_headers_ms=round(1000 * (headers_at - written), 1),
                            read_body_ms=round(1000 * (time.monotonic() - headers_at), 1),
                        )
                    return raw, {k.lower(): v for k, v in resp.getheaders()}
        except (OSError, http.client.HTTPException) as err:
            raise AssistantError(
                "WORLD_MODEL_UNAVAILABLE",
                "ARTDECO GPU worker unavailable or timed out.",
            ) from err

    def request_json(
        self,
        method: str,
        path: str,
        body: Optional[dict] = None,
        *,
        timeout: Optional[float] = None,
        jpeg: Optional[bytes] = None,
    ) -> dict[str, Any]:
        timing = {} if jpeg is not None else None
        raw, _headers = self._send_raw(method, path, body, timeout=timeout, jpeg=jpeg, timing=timing)
        try:
            def _bad_const(val: str):
                raise ValueError(f"Nonfinite JSON constant: {val}")

            result = json.loads(raw, parse_constant=_bad_const)
            if not isinstance(result, dict):
                raise ValueError("Expected a worker response object.")
            if path == "/health" and result.get("ready"):
                # Only the new worker advertises a long HTTP keep-alive.
                idle = result.get("http_keep_alive_s")
                for lane in (self.frames, self.actions, self.reads):
                    lane.retire_after_s = 45.0 if type(idle) is int and idle >= 60 else 3.0
            if timing is not None:
                result["transport_timing"] = timing
            return result
        except (ValueError, UnicodeError) as err:
            raise AssistantError("WORLD_MODEL_INVALID_OUTPUT", "Worker returned invalid JSON.") from err

    def request_bytes(
        self,
        method: str,
        path: str,
        *,
        timeout: Optional[float] = None,
    ) -> tuple[bytes, dict[str, str]]:
        return self._send_raw(method, path, None, timeout=timeout)
