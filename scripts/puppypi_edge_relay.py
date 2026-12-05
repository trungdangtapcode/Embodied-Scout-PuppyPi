#!/usr/bin/env python3
"""Single-file ROS 2 TCP relay using the installed vendor Python dependencies.

Copy ONLY this single file into Hiwonder's preinstalled ROS 2 container on
PuppyPi's Raspberry Pi and run:
    python3 puppypi_edge_relay.py --port 18765

For offline loopback testing on a workstation without ROS 2:
    python3 scripts/puppypi_edge_relay.py --mock --port 18765
"""

from __future__ import annotations

import argparse
from enum import Enum
import json
import os
import socket
import struct
import threading
import time
from typing import Any, Callable
from uuid import uuid4

import cv2
import numpy as np


class CommissioningBurstExpired(ValueError):
    """The physical commissioning time limit was reached."""


def _recv_exact(conn: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("Socket closed by peer.")
        buf.extend(chunk)
    return bytes(buf)


class CommandPeer(Enum):
    """An applied command can explicitly relinquish disconnect ownership."""

    RELEASED = "released"


class EdgeRelayServer:
    """Length-prefixed TCP server streaming JPEG frames & forwarding ROS commands."""

    def __init__(
        self,
        get_frame_fn: Callable[[], np.ndarray | None],
        apply_cmd_fn: Callable[[dict[str, Any]], CommandPeer | None],
        halt_fn: Callable[[], None],
        host: str = "0.0.0.0",
        port: int = 18765,
        jpeg_quality: int = 85,
        watchdog_timeout_s: float = 0.30,
        get_frame_bundle_fn: Callable[[], tuple[np.ndarray | None, dict]] | None = None,
        max_clients: int = 8,
        client_timeout_s: float = 2.0,
        keep_idle_connections: bool = False,
        retire_expired_motion: bool = False,
        robot_id: str | None = None,
    ) -> None:
        self.get_frame_fn = get_frame_fn
        self.apply_cmd_fn = apply_cmd_fn
        self.halt_fn = halt_fn
        self.host = host
        self.port = port
        self.jpeg_quality = jpeg_quality
        self.watchdog_timeout_s = watchdog_timeout_s
        self.get_frame_bundle_fn = get_frame_bundle_fn
        if max_clients < 1 or client_timeout_s <= 0:
            raise ValueError("Positive relay capacity and I/O deadline are required.")
        self.max_clients = max_clients
        self.trace_admission = os.environ.get("PUPPYPI_SDK_RPC_TRACE") == "1"
        self.client_timeout_s = client_timeout_s
        self.keep_idle_connections = keep_idle_connections
        self.retire_expired_motion = retire_expired_motion
        self.session_id = str(uuid4())
        self.robot_id = robot_id
        self._clients: set[socket.socket] = set()
        self._threads: list[threading.Thread] = []

        self._stop_evt = threading.Event()
        self._last_cmd_ts = 0.0
        self._moving = False
        self._lock = threading.Lock()
        self._command_lock = threading.Lock()
        self._command_owner: socket.socket | None = None
        self._expired_command_peers: set[socket.socket] = set()
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((self.host, self.port))
        self.bound_port: int = int(self._sock.getsockname()[1])

    def start(self) -> None:
        self._sock.listen(2)
        self._sock.settimeout(0.25)
        for target in (self._watchdog_loop, self._accept_loop):
            thread = threading.Thread(target=target, daemon=True)
            self._threads.append(thread)
            thread.start()

    def stop(self) -> None:
        self._stop_evt.set()
        with self._command_lock:
            self.halt_fn()
        try:
            self._sock.close()
        except OSError:
            pass
        with self._lock:
            clients = list(self._clients)
        for conn in clients:
            try:
                conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            conn.close()
        for thread in self._threads:
            if thread is not threading.current_thread():
                thread.join(timeout=1.0)

    def _watchdog_loop(self) -> None:
        while not self._stop_evt.is_set():
            time.sleep(0.05)
            with self._command_lock:
                self._expire_motion()

    def _expire_motion(self) -> None:
        """Called under the command lock, before the next publication as well as on ticks."""
        if not self._moving or time.monotonic() - self._last_cmd_ts <= self.watchdog_timeout_s:
            return
        self._moving = False
        self.halt_fn()
        if self.retire_expired_motion and self._command_owner is not None:
            peer = self._command_owner
            self._expired_command_peers.add(peer)
            self._command_owner = None
            try:
                peer.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def _accept_loop(self) -> None:
        while not self._stop_evt.is_set():
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            conn.settimeout(self.client_timeout_s)
            with self._lock:
                if len(self._clients) >= self.max_clients:
                    if self.trace_admission:
                        print(json.dumps({"event": "relay_client_rejected", "reason": "client_limit",
                                          "wall_unix_ns": time.time_ns(), "max_clients": self.max_clients}), flush=True)
                    conn.close()
                    continue
                self._clients.add(conn)
                self._threads = [thread for thread in self._threads if thread.is_alive()]
            thread = threading.Thread(target=self._handle_client, args=(conn,), daemon=True)
            self._threads.append(thread)
            thread.start()

    def _handle_client(self, conn: socket.socket) -> None:
        commands_seen = False
        with conn:
            while not self._stop_evt.is_set():
                try:
                    try:
                        op = _recv_exact(conn, 1)
                    except socket.timeout:
                        if self.keep_idle_connections:
                            # Only an entirely idle opcode wait may persist.
                            # Partial requests retain the I/O deadline, and the
                            # independent movement watchdog is never renewed.
                            continue
                        raise
                    if op == b"I" and self.robot_id is not None:
                        body = json.dumps({
                            "schema_version": 1, "robot_id": self.robot_id,
                            "session_id": self.session_id,
                        }).encode()
                        conn.sendall(struct.pack("!I", len(body)) + body)
                    elif op == b"M":
                        if self.get_frame_bundle_fn is None:
                            frame, metadata = self.get_frame_fn(), {"freshness_verified": False, "age_s": None, "sequence": None}
                        else:
                            frame, metadata = self.get_frame_bundle_fn()
                        metadata = {**metadata, "schema_version": 2, "camera_id": "robot_rgb", "session_id": self.session_id}
                        body = json.dumps(metadata, allow_nan=False).encode()
                        payload = b""
                        if frame is not None:
                            ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), self.jpeg_quality])
                            payload = encoded.tobytes() if ok else b""
                        conn.sendall(struct.pack("!I", len(body)) + body + struct.pack("!I", len(payload)) + payload)
                    elif op == b"F":
                        frame = self.get_frame_fn()
                        if frame is None:
                            conn.sendall(struct.pack("!I", 0))
                        else:
                            ok, enc = cv2.imencode(
                                ".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), self.jpeg_quality]
                            )
                            data = enc.tobytes() if ok else b""
                            conn.sendall(struct.pack("!I", len(data)) + data)
                    elif op == b"C":
                        commands_seen = True
                        (length,) = struct.unpack("!I", _recv_exact(conn, 4))
                        if length > 16384:
                            raise ValueError("Oversized command.")
                        payload = json.loads(_recv_exact(conn, length).decode("utf-8"))
                        limited = False
                        ownership = None
                        with self._command_lock:
                            if self._stop_evt.is_set():
                                raise ConnectionError("Relay is stopping.")
                            if self.retire_expired_motion:
                                self._expire_motion()
                                if conn in self._expired_command_peers:
                                    raise ConnectionError("Relay watchdog retired the command connection.")
                            try:
                                ownership = self.apply_cmd_fn(payload)
                            except CommissioningBurstExpired:
                                # Return the limit receipt only after publishing zero.
                                # Retire this peer so its held input cannot resume.
                                self.halt_fn()
                                limited = True
                            vel = payload.get("velocity_fields", {})
                            nonzero = not limited and any(float(vel.get(k, 0.0)) != 0 for k in ("x", "y", "yaw_rate"))
                            with self._lock:
                                self._last_cmd_ts = time.monotonic()
                                self._moving = nonzero
                                self._command_owner = (
                                    None if limited or ownership is CommandPeer.RELEASED else conn
                                )
                        conn.sendall(b"B" if limited else b"O")
                        if limited:
                            print(json.dumps({"event": "commissioning_burst_ended", "monotonic": time.monotonic()}), flush=True)
                            break
                    else:
                        raise ValueError("Unsupported protocol operation.")
                except (ConnectionError, OSError, ValueError, TypeError, KeyError):
                    if commands_seen:
                        with self._command_lock:
                            if self._command_owner is conn:
                                self._command_owner = None
                                self.halt_fn()
                    break
        with self._command_lock:
            self._expired_command_peers.discard(conn)
        with self._lock:
            self._clients.discard(conn)


def _run_ros2_mode(host: str, port: int, image_topic: str) -> None:
    import rclpy
    from cv_bridge import CvBridge
    from puppy_control_msgs.msg import Gait, Pose, Velocity
    from rclpy.node import Node
    from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
    from sensor_msgs.msg import Image

    rclpy.init()
    node = Node("puppypi_edge_relay")
    bridge = CvBridge()
    lock = threading.Lock()
    latest: list[np.ndarray | None] = [None]
    frame_state: dict[str, Any] = {"sequence": 0, "received_monotonic": 0.0, "source_age_s": None}

    qos = QoSProfile(reliability=ReliabilityPolicy.BEST_EFFORT, history=HistoryPolicy.KEEP_LAST, depth=1)
    vel_pub = node.create_publisher(Velocity, "/puppy_control/velocity", 10)
    vel_move_pub = node.create_publisher(Velocity, "/puppy_control/velocity_move", 10)
    pose_pub = node.create_publisher(Pose, "/puppy_control/pose", 10)
    gait_pub = node.create_publisher(Gait, "/puppy_control/gait", 10)

    def on_img(msg: Any) -> None:
        img = np.asarray(bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8"), dtype=np.uint8)
        with lock:
            latest[0] = img
            stamp_ns = msg.header.stamp.sec * 1_000_000_000 + msg.header.stamp.nanosec
            source_age = (node.get_clock().now().nanoseconds - stamp_ns) / 1e9
            frame_state.update(sequence=frame_state["sequence"] + 1, received_monotonic=time.monotonic(),
                               source_age_s=source_age if stamp_ns > 0 and 0 <= source_age < 86400 else None)

    node.create_subscription(Image, image_topic, on_img, qos)

    def get_frame() -> np.ndarray | None:
        with lock:
            return None if latest[0] is None else latest[0].copy()

    def get_frame_bundle() -> tuple[np.ndarray | None, dict]:
        with lock:
            age = frame_state["source_age_s"]
            return (None if latest[0] is None else latest[0].copy(),
                    {"sequence": frame_state["sequence"], "freshness_verified": age is not None,
                     "age_s": None if age is None else age + time.monotonic() - frame_state["received_monotonic"],
                     "timestamp_basis": "ros_header_age_and_relay_monotonic"})

    def apply_cmd(p: dict[str, Any]) -> None:
        v = Velocity(**p["velocity_fields"])
        (vel_move_pub if p["velocity_topic"].endswith("velocity_move") else vel_pub).publish(v)
        pose_pub.publish(Pose(**p["pose_fields"]))
        if p.get("gait_fields"):
            gait_pub.publish(Gait(**p["gait_fields"]))

    def halt() -> None:
        vel_pub.publish(Velocity(x=0.0, y=0.0, yaw_rate=0.0))
        vel_move_pub.publish(Velocity(x=0.0, y=0.0, yaw_rate=0.0))

    srv = EdgeRelayServer(get_frame, apply_cmd, halt, host=host, port=port,
                          get_frame_bundle_fn=get_frame_bundle)
    srv.start()
    node.get_logger().info(f"Edge relay listening on {host}:{srv.bound_port}")
    try:
        rclpy.spin(node)
    finally:
        halt()
        srv.stop()
        rclpy.shutdown()


def main() -> None:
    ap = argparse.ArgumentParser(description="PuppyPi Standard ROS 2 Edge Relay")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=18765)
    ap.add_argument("--image-topic", default="/image_raw")
    ap.add_argument("--mock", action="store_true", help="Run synthetic camera mock without ROS 2")
    args = ap.parse_args()

    if args.mock:
        dummy = np.full((480, 640, 3), 180, dtype=np.uint8)
        srv = EdgeRelayServer(lambda: dummy, lambda p: None, lambda: None, host=args.host, port=args.port)
        srv.start()
        print(f"Mock PuppyPi relay listening on {args.host}:{srv.bound_port} (Ctrl+C to stop)")
        try:
            while True:
                time.sleep(1.0)
        except KeyboardInterrupt:
            srv.stop()
    else:
        _run_ros2_mode(args.host, args.port, args.image_topic)


if __name__ == "__main__":
    main()
