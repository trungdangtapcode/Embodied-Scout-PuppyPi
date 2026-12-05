"""Bounded framing for one outstanding original SDK request."""

import socket
import struct
import time


MAX_BODY_BYTES = 32768
HEADER = struct.Struct("!I")


class FrameTimeout(TimeoutError):
    def __init__(self, stage):
        super().__init__(stage)
        self.stage = stage


def read_frame(sock, deadline=None, on_header=None):
    """Read header and body in one socket call when already buffered."""
    data = bytearray()
    size = None
    while True:
        try:
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise socket.timeout()
                sock.settimeout(remaining)
            budget = HEADER.size + MAX_BODY_BYTES if size is None else HEADER.size + size
            chunk = sock.recv(budget - len(data))
        except socket.timeout as error:
            raise FrameTimeout("header" if size is None else "body") from error
        if not chunk:
            raise ConnectionError("Original SDK socket closed")
        data.extend(chunk)
        if size is None and len(data) >= HEADER.size:
            size, = HEADER.unpack_from(data)
            if not 0 < size <= MAX_BODY_BYTES:
                raise ValueError("Invalid SDK frame length")
            if on_header is not None:
                on_header()
        if size is not None:
            total = HEADER.size + size
            if len(data) > total:
                raise ValueError("Pipelined SDK frames are unsupported")
            if len(data) == total:
                return data[HEADER.size:]
