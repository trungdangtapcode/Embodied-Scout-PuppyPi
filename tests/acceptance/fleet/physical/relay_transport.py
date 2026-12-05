"""Exercise the Fleet relay protocol through two real OpenSSH forwards."""

import argparse
from contextlib import ExitStack
from dataclasses import replace
import getpass
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import time

import numpy as np

from scripts.puppypi_edge_relay import EdgeRelayServer
from teach_and_find.config import Settings
from teach_and_find.mission import PuppyActionCommand
from teach_and_find.mobile.devices import RelayRobot


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def start(stack, command, log):
    descriptor = stack.enter_context(log.open("w"))
    process = subprocess.Popen(
        command, stdin=subprocess.DEVNULL, stdout=descriptor, stderr=descriptor
    )
    stack.callback(stop, process)
    return process


def stop(process):
    if process.poll() is None:
        process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def wait_until(condition):
    deadline = time.monotonic() + 6
    while not condition():
        if time.monotonic() >= deadline:
            raise TimeoutError("Owned SSH transport did not reach its expected state.")
        time.sleep(0.05)


def reachable(port):
    with socket.socket() as probe:
        probe.settimeout(0.2)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def key(path):
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(path)], check=True
    )
    return path.with_suffix(".pub").read_text()


def start_ssh_server(stack, directory, output):
    port = free_port()
    peer_key = key(directory / "host_key")
    (directory / "authorized").write_text(key(directory / "client_key"))
    (directory / "known").write_text(f"[127.0.0.1]:{port} {peer_key}")
    config = directory / "sshd.conf"
    config.write_text(
        "\n".join(
            [
                f"Port {port}",
                "ListenAddress 127.0.0.1",
                f"PidFile {directory / 'sshd.pid'}",
                f"HostKey {directory / 'host_key'}",
                f"AuthorizedKeysFile {directory / 'authorized'}",
                "StrictModes no",
                "PasswordAuthentication no",
                "KbdInteractiveAuthentication no",
                "UsePAM no",
                "AllowTcpForwarding local",
            ]
        )
        + "\n"
    )
    start(stack, ["/usr/sbin/sshd", "-D", "-e", "-f", str(config)], output / "sshd.log")
    wait_until(lambda: reachable(port))
    return [
        "ssh",
        "-F",
        "none",
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "StreamLocalBindMask=0177",
        "-o",
        f"UserKnownHostsFile={directory / 'known'}",
        "-i",
        str(directory / "client_key"),
        "-p",
        str(port),
    ]


def forward(stack, ssh, directory, output, name, port):
    master = directory / f"{name}.master"
    listen = directory / "relay-sockets" / f"{name}.sock"
    target = f"{getpass.getuser()}@127.0.0.1"
    client = ssh + ["-S", str(master)]
    process = start(stack, client + ["-M", "-N", target], output / f"{name}.log")
    wait_until(master.exists)
    subprocess.run(
        client
        + [
            "-O",
            "forward",
            "-o",
            "ExitOnForwardFailure=yes",
            "-L",
            f"{listen}:127.0.0.1:{port}",
            target,
        ],
        check=True,
        timeout=5,
    )
    return process, listen


def container_frame(image, socket_dir):
    script = """
from dataclasses import replace
import json
from teach_and_find.config import Settings
from teach_and_find.edge_client import RemotePuppyPiClient
settings = Settings()
settings = replace(settings, edge_relay=replace(
    settings.edge_relay, expected_robot_id="kit-a", unix_socket="/relay/camera.sock"))
client = RemotePuppyPiClient(settings)
try:
    sample = client.get_frame_sample()
    print(json.dumps({"frame_id": sample.frame_id, "kit_id": sample.provenance["robot_id"]}))
finally:
    client.close(stop_motion=False)
"""
    return json.loads(
        subprocess.check_output(
            [
                "docker",
                "run",
                "--rm",
                "--pull",
                "never",
                "--network",
                "none",
                "--mount",
                f"type=bind,src={socket_dir},dst=/relay,readonly",
                image,
                "python",
                "-c",
                script,
            ],
            timeout=20,
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--container-image",
        help="Existing Scout image for a read-only socket mount probe",
    )
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    with (
        tempfile.TemporaryDirectory(prefix="scout-ssh-") as temporary,
        ExitStack() as stack,
    ):
        directory = Path(temporary)
        (directory / "relay-sockets").mkdir(mode=0o700)
        ssh = start_ssh_server(stack, directory, output)
        pixels = np.zeros((72, 96, 3), dtype=np.uint8)
        receipts = []
        relay = EdgeRelayServer(
            lambda: pixels,
            receipts.append,
            lambda: None,
            host="127.0.0.1",
            port=0,
            get_frame_bundle_fn=lambda: (
                pixels,
                {"sequence": 1, "age_s": 0.01, "freshness_verified": True},
            ),
            keep_idle_connections=True,
            robot_id="kit-a",
        )
        relay.start()
        stack.callback(relay.stop)
        camera_process, camera = forward(
            stack, ssh, directory, output, "camera", relay.bound_port
        )
        command_process, command = forward(
            stack, ssh, directory, output, "command", relay.bound_port
        )
        cfg = Settings()
        cfg = replace(
            cfg,
            mobile=replace(cfg.mobile, allow_physical_motion=True),
            edge_relay=replace(
                cfg.edge_relay,
                unix_socket=str(camera),
                command_unix_socket=str(command),
                expected_robot_id="kit-b",
            ),
        )
        wrong = RelayRobot(cfg)
        stack.callback(wrong.close)
        try:
            wrong.prepare_control()
        except ValueError as error:
            assert "identity does not match" in str(error)
        else:
            raise AssertionError("Mismatched kit was accepted")
        assert not receipts

        device = RelayRobot(
            replace(cfg, edge_relay=replace(cfg.edge_relay, expected_robot_id="kit-a"))
        )
        stack.callback(device.close)
        initial = device.read_frame()
        device.prepare_control()
        assert initial.provenance["robot_id"] == "kit-a"
        assert initial.provenance["session_id"] == device.commands.relay_session
        stop(command_process)
        try:
            device.send_command(PuppyActionCommand.clamped(cfg.motion))
        except OSError:
            assert device.control_fault is not None
        else:
            raise AssertionError(
                "Interrupted command transport returned an acknowledgement"
            )
        remaining = device.read_frame()
        assert camera_process.poll() is None
        assert remaining.frame_id == initial.frame_id
        assert len(receipts) == 1 and receipts[0]["velocity_fields"]["x"] == 0
        mounted = None
        if args.container_image:
            mounted = container_frame(args.container_image, camera.parent)
            assert mounted == {"frame_id": initial.frame_id, "kit_id": "kit-a"}
        result = {
            "scope": "OpenSSH and project relay software only; no ROS or physical robot",
            "ssh_master_pids": [camera_process.pid, command_process.pid],
            "kit_id": remaining.provenance["robot_id"],
            "frame_id": remaining.frame_id,
            "other_kit_rejected_before_any_command": True,
            "zero_receipts": len(receipts),
            "camera_read_after_command_lost": True,
            "read_only_container_socket": mounted,
        }
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
