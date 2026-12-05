"""Report readiness from the simulator's bounded, read-only relay request."""

import json
import socket
import struct
import sys

from puppypi_edge_relay import _recv_exact


def read_packet(relay, limit, label):
    size, = struct.unpack("!I", _recv_exact(relay, 4))
    if not 0 < size <= limit:
        raise ValueError(f"Invalid relay {label} size: {size} bytes.")
    return _recv_exact(relay, size)


def check(profile):
    with socket.create_connection(("127.0.0.1", profile["relay_port"]), timeout=1) as relay:
        relay.sendall(b"M")
        frame = json.loads(read_packet(relay, 16384, "metadata"))
        jpeg = read_packet(relay, 8 * 1024 * 1024, "JPEG")
    if not (jpeg.startswith(b"\xff\xd8") and jpeg.endswith(b"\xff\xd9")):
        raise ValueError("Relay did not return a complete JPEG.")
    age = frame["age_s"]
    if not frame["freshness_verified"] or age is None or not 0 <= age <= 1:
        raise ValueError(f"Relay JPEG freshness check failed (age: {age!r} seconds).")

    simulation = frame["simulation"]
    if simulation["backend"] != profile["backend"]:
        raise ValueError(f"Unexpected simulator backend: {simulation['backend']!r}.")
    if simulation["fault"] is not None:
        recovery = simulation["recovery"]
        suffix = f" Recovery failed: {recovery['error']}." if recovery["error"] else ""
        backend = simulation["backend_status"] or {}
        timeout = backend.get("last_rpc_timeout")
        if timeout:
            suffix += (f" SDK RPC {timeout['stage']}: {1000 * timeout['elapsed_s']:.1f} ms"
                       f" (limit {1000 * timeout['limit_s']:.1f} ms).")
        clock = backend.get("last_clock_fault")
        if clock:
            direction = "below minimum" if clock["ratio"] < clock["minimum_ratio"] else "above maximum"
            suffix += (f" Simulation/wall clock ratio {clock['ratio']:.6f} ({direction})"
                       f" (accepted {clock['minimum_ratio']:g} to {clock['maximum_ratio']:g});"
                       f" sim {clock['sim_elapsed_s']:.3f} s, wall {clock['wall_elapsed_s']:.3f} s.")
        raise ValueError(f"Simulator controller fault: {simulation['fault']}.{suffix}")
    if not simulation["ready"]:
        issue = simulation["readiness"]
        if issue["reason"] == "camera_frame_expired":
            raise ValueError(f"Camera frame exceeded the Drive age limit "
                             f"(age {issue['age_s']:.6g} seconds, limit {issue['limit_s']:.6g} seconds).")
        if issue["reason"] == "controller_initializing":
            raise ValueError("Simulator controller is waiting for its initial joint targets.")
        raise ValueError(f"Simulator Drive is waiting for readiness: {issue['reason']}.")


def main():
    try:
        with open(sys.argv[1], encoding="utf-8") as source:
            check(json.load(source))
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Gazebo readiness failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
