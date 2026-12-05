"""Keep an isolated acceptance worker alive long enough to finish teardown."""

from contextlib import suppress
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
from uuid import uuid4


ARTIFACT_VARIABLE = {
    "compose": "SCOUT_ACCEPTANCE_ARTIFACTS",
    "fleet": "SCOUT_FLEET_ARTIFACTS",
    "tracking": "SCOUT_TRACKING_ARTIFACTS",
    "search-admin": "SCOUT_CALIBRATED_ARTIFACTS",
    "vision-admin": "SCOUT_CALIBRATED_ARTIFACTS",
}


def exit_status(returncode):
    return returncode if returncode >= 0 else 128 - returncode


def run_owner(read_fd, artifacts, kind, script, *arguments):
    # The shell owns the test resources. Its processes inherit neither end
    # of the public launcher's lifetime pipe.
    interrupted = True
    status = 130
    with os.fdopen(read_fd, "rb") as lifetime:
        poller = select.poll()
        poller.register(lifetime, select.POLLIN)
        if not poller.poll(0):
            with subprocess.Popen(
                ["bash", script, "--owned-worker", *arguments],
                env={**os.environ, ARTIFACT_VARIABLE[kind]: str(artifacts)},
                start_new_session=True,
            ) as worker:
                interrupted = False
                while worker.poll() is None:
                    if poller.poll(100):
                        interrupted = True
                        with suppress(ProcessLookupError):
                            os.killpg(worker.pid, signal.SIGINT)
                        break
                status = exit_status(worker.wait())
    receipt = artifacts / "owner-exit.json"
    pending = receipt.with_suffix(".tmp")
    pending.write_text(json.dumps({"worker_exit_code": status, "interrupted": interrupted}) + "\n")
    pending.replace(receipt)
    return status


def run_launcher(kind, script, *arguments):
    first_signal = None

    def stop(signum, _frame):
        nonlocal first_signal
        if first_signal is None:
            first_signal = signum

    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, stop)
    runs = Path.cwd() / "runs"
    runs.mkdir(exist_ok=True)
    artifacts = runs / f"acceptance-{kind}-{uuid4().hex[:12]}"
    artifacts.mkdir(mode=0o700)
    print(f"Run artifacts: {artifacts}", flush=True)

    read_fd, write_fd = os.pipe()
    try:
        try:
            owner = subprocess.Popen(
                [sys.executable, __file__, "--owner", str(read_fd), str(artifacts), kind, script, *arguments],
                pass_fds=(read_fd,),
                start_new_session=True,
                stdin=subprocess.DEVNULL,
            )
        finally:
            os.close(read_fd)
        while first_signal is None:
            try:
                return exit_status(owner.wait(timeout=0.1))
            except subprocess.TimeoutExpired:
                continue
    finally:
        os.close(write_fd)
    owner.wait()
    return 128 + first_signal


if __name__ == "__main__":
    if sys.argv[1] == "--owner":
        _, _, fd, directory, kind, script, *arguments = sys.argv
        raise SystemExit(run_owner(int(fd), Path(directory), kind, script, *arguments))
    raise SystemExit(run_launcher(*sys.argv[1:]))
