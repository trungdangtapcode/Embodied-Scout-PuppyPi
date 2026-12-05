"""Pass through real Gazebo RGB; perturb only one retained source's clock."""

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
from socketserver import BaseRequestHandler, ThreadingTCPServer
import struct
import subprocess
import sys
from threading import Thread
import time

from teach_and_find.edge_client import _recv_exact


def read_packet(connection, limit):
    size, = struct.unpack("!I", _recv_exact(connection, 4))
    if not 0 < size <= limit:
        raise ValueError("Unexpected packet size from the owned Gazebo relay")
    return _recv_exact(connection, size)


class ClockRelay(ThreadingTCPServer):
    daemon_threads = True

    def __init__(self, artifacts, upstream):
        self.artifacts = artifacts
        self.upstream = upstream
        self.last = None
        self.phase_path = artifacts / "camera-source-phase.txt"
        self.phase_path.write_text("live\n")
        super().__init__(("127.0.0.1", 0), CameraRequests)

    def response(self, connection):
        phase = self.phase_path.read_text().strip()
        if phase == "live" or self.last is None:
            connection.sendall(b"M")
            metadata = json.loads(read_packet(connection, 16384))
            pixels = read_packet(connection, 8 * 1024 * 1024)
            self.last = metadata, pixels, time.monotonic()
            return metadata, pixels
        original, pixels, received = self.last
        metadata = {**original, "age_s": original["age_s"] + time.monotonic() - received}
        if phase in {"conflict", "conflict-once"}:
            metadata["capture_unix_ns"] += 1_000_000
            if phase == "conflict-once":
                self.phase_path.write_text("live\n")
        elif phase != "repeat":
            raise ValueError(f"Unexpected source-clock phase {phase!r}")
        with (self.artifacts / "camera-source-relay.jsonl").open("a") as log:
            log.write(json.dumps({
                "phase": phase,
                "frame_id": f"{metadata['session_id']}:{metadata['sequence']}",
                "capture_unix_ns": metadata["capture_unix_ns"],
                "sim_stamp_ns": metadata["sim_stamp_ns"],
                "jpeg_sha256": hashlib.sha256(pixels).hexdigest(),
                "age_s": metadata["age_s"],
            }) + "\n")
        return metadata, pixels


class CameraRequests(BaseRequestHandler):
    def handle(self):
        try:
            with socket.create_connection(("127.0.0.1", self.server.upstream), timeout=2) as connection:
                while self.request.recv(1) == b"M":
                    metadata, pixels = self.server.response(connection)
                    data = json.dumps(metadata).encode()
                    self.request.sendall(struct.pack("!I", len(data)) + data +
                                         struct.pack("!I", len(pixels)) + pixels)
        except (OSError, ValueError, RuntimeError):
            # Reconnects can close the downstream socket between frames.
            # The browser report records any resulting camera failure.
            return


def stop(process):
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)
        raise RuntimeError("Owned camera charter process required SIGKILL") from None


def main(artifacts, upstream, port, *, vision_window):
    pairing = artifacts / "clock-pairing.txt"
    token = secrets.token_urlsafe(24)
    pairing.write_text(token + "\n")
    pairing.chmod(0o600)
    data_dir = str(artifacts / "clock-store")
    env = {**os.environ, "PUPPYPI_OPERATOR_TOKEN": token, "TEACH_FIND_DATA_DIR": data_dir,
           "PUPPYPI_VISION_ENABLED": "1" if vision_window else "0", "CUDA_VISIBLE_DEVICES": "-1"}
    with ClockRelay(artifacts, upstream) as relay, ExitStack() as owned:
        Thread(target=relay.serve_forever, daemon=True).start()
        owned.callback(relay.shutdown)
        host_log = owned.enter_context((artifacts / "clock-console.log").open("w"))
        host = subprocess.Popen(
            [sys.executable, "-m", "teach_and_find.mobile", "--robot", "relay", "--relay-host", "127.0.0.1",
             "--relay-port", str(relay.server_address[1]), "--port", str(port),
             "--data-dir", data_dir], env=env, stdout=host_log, stderr=subprocess.STDOUT,
        )
        owned.callback(stop, host)
        command = ["node", "tests/acceptance/tracking/source-clock.mjs", str(artifacts), str(port), str(pairing)]
        if vision_window:
            vision_log = owned.enter_context((artifacts / "vision-worker.log").open("w"))
            vision = subprocess.Popen(
                [".venv-vision/bin/python", "-m", "teach_and_find.inference.vision.worker"],
                env=env, stdout=vision_log, stderr=subprocess.STDOUT,
            )
            owned.callback(stop, vision)
            command.append("vision-window")
        result = subprocess.run(command, timeout=180 if vision_window else 60, check=False)
        return result.returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("upstream", type=int)
    parser.add_argument("port", type=int)
    parser.add_argument("--vision-window", action="store_true")
    args = parser.parse_args()
    raise SystemExit(main(args.artifacts, args.upstream, args.port, vision_window=args.vision_window))
