"""Private Unix HTTP boundary shared by Scout, Admin and the host supervisor."""

from contextlib import contextmanager
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import socket
import stat
import sys
from threading import Thread

import uvicorn


@contextmanager
def socket_address(path: Path):
    # Linux's sun_path is 108 bytes including the terminating NUL.
    if sys.platform != "linux" or len(os.fsencode(path)) < 108:
        yield str(path)
        return
    # Resolve the same directory through its descriptor during bind or connect.
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        yield f"/proc/self/fd/{directory}/{path.name}"
    finally:
        os.close(directory)


class UnixHTTP(HTTPConnection):
    def __init__(self, path: Path, timeout: float):
        super().__init__("localhost", timeout=timeout)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        with socket_address(self.path) as address:
            self.sock.connect(address)


def local_request(path: Path, method: str, endpoint: str, *, timeout: float = 3.0):
    conn = UnixHTTP(path, timeout)
    try:
        conn.request(method, endpoint)
        reply = conn.getresponse()
        body = reply.read(1024 * 1024 + 1)
        if len(body) > 1024 * 1024:
            raise ValueError("Local HTTP response exceeds 1 MiB")
        return reply.status, json.loads(body)
    finally:
        conn.close()


@contextmanager
def private_listener(app, path: Path):
    # The deployment directory is owner-only and controlled by the launcher.
    if stat.S_IMODE(path.parent.stat().st_mode) & 0o077:
        raise PermissionError(f"Private management directory must not be accessible to other users: {path.parent}")
    if path.is_socket():
        path.unlink()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        with socket_address(path) as address:
            listener.bind(address)
        path.chmod(0o600)
        listener.listen(16)
        # The private listener shares the operator process and its logging configuration.
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_config=None,
                                               timeout_graceful_shutdown=3))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, name=path.stem)
        thread.start()
        try:
            yield
        finally:
            server.should_exit = True
            thread.join()
            path.unlink(missing_ok=True)
