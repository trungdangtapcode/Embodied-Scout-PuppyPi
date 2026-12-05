"""Observe hosted launcher processes without restarting or altering them."""

from contextlib import suppress
import os
from pathlib import Path
import signal
import subprocess
import time


ROOT = Path(__file__).resolve().parents[2]


def docker_list(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=10).splitlines()


def listeners(ports):
    port_filter = "( " + " or ".join(f"sport = :{port}" for port in ports) + " )"
    return subprocess.check_output(["ss", "-ltnH", port_filter], text=True, timeout=5).splitlines()


def belongs_to(deployment, process_directory):
    marker = os.fsencode(f"TEACH_FIND_DATA_DIR={deployment / 'store'}")
    return marker in (process_directory / "environ").read_bytes().split(b"\0")


def owned_processes(deployment, worker_module):
    processes = []
    for directory in Path("/proc").iterdir():
        if not directory.name.isdecimal():
            continue
        try:
            if not belongs_to(deployment, directory):
                continue
            cmdline = (directory / "cmdline").read_bytes().split(b"\0")
            processes.append({"pid": int(directory.name), "name": (directory / "comm").read_text().strip(),
                              "worker": os.fsencode(worker_module) in cmdline})
        except (PermissionError, FileNotFoundError, ProcessLookupError):
            continue
    return processes


def stop_owned_processes(deployment, processes):
    for process in processes:
        pid = process["pid"]
        with suppress(ProcessLookupError, FileNotFoundError):
            descriptor = os.pidfd_open(pid)
            try:
                if belongs_to(deployment, Path("/proc") / str(pid)):
                    signal.pidfd_send_signal(descriptor, signal.SIGTERM)
            finally:
                os.close(descriptor)


def wait_until(check, process, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and process.poll() is None:
        if result := check():
            return result
        time.sleep(0.025)
    raise RuntimeError("The test process did not reach the required phase while running.")


def artifacts(log):
    for line in log.read_text().splitlines():
        if line.startswith("Run artifacts: "):
            return Path(line.removeprefix("Run artifacts: "))
    return None


def matrix_directory(log):
    for line in log.read_text().splitlines():
        if line.startswith("Matrix artifacts: "):
            return Path(line.removeprefix("Matrix artifacts: "))
    return None
