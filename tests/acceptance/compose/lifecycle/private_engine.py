"""Own a disposable rootless Docker Engine and its image import."""

import json
import os
from pathlib import Path
import signal
import subprocess
import time


def identity(docker):
    output = subprocess.check_output([*docker, "info", "--format", "{{json .}}"], stderr=subprocess.DEVNULL, timeout=3)
    info = json.loads(output)
    return {"id": info["ID"], "root": info["DockerRootDir"], "live_restore": info["LiveRestoreEnabled"]}


class PrivateEngine:
    def __init__(self, directory, artifacts):
        self.directory = directory
        self.artifacts = artifacts
        self.socket = f"unix://{directory}/run/docker.sock"
        self.env = {**os.environ, "XDG_RUNTIME_DIR": str(directory / "run"), "DOCKER_HOST": self.socket}
        self.env.pop("DOCKER_CONTEXT", None)
        self.env.pop("DOCKERD_ROOTLESS_ROOTLESSKIT_STATE_DIR", None)
        self.env.pop("_DOCKERD_ROOTLESS_CHILD", None)
        self.cli = ["docker", "--host", self.socket]
        self.process = None
        (directory / "run").mkdir(mode=0o700)
        (directory / "daemon.json").write_text("{}\n")

    def start(self, phase):
        if self.process is not None:
            raise RuntimeError("The private Docker Engine is already owned by this run.")
        with (self.artifacts / f"engine-{phase}.log").open("wb") as log:
            self.process = subprocess.Popen(
                ["dockerd-rootless.sh", "--config-file", str(self.directory / "daemon.json"),
                 "--host", self.socket, "--data-root", str(self.directory / "data"),
                 "--exec-root", str(self.directory / "exec"), "--pidfile", str(self.directory / "run/engine.pid")],
                env=self.env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True,
            )
        deadline = time.monotonic() + 30
        while self.process.poll() is None and time.monotonic() < deadline:
            try:
                actual = identity(self.cli)
            except (OSError, subprocess.SubprocessError):
                time.sleep(0.25)
                continue
            if actual["root"] != str(self.directory / "data"):
                raise RuntimeError("The Docker socket did not reach the private data root.")
            return actual
        raise RuntimeError(f"The private Docker Engine did not become ready during {phase}.")

    def stop(self):
        if self.process is None:
            return
        if self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=40)
        self.process = None

    def crash(self):
        if self.process is None or self.process.poll() is not None:
            raise RuntimeError("The private Docker Engine is not running.")
        pid = int((self.directory / "run" / "engine.pid").read_text())
        descriptor = os.pidfd_open(pid)
        try:
            proc = Path(f"/proc/{pid}")
            arguments = (proc / "cmdline").read_bytes().split(b"\0")
            if ((proc / "exe").resolve(strict=True).name != "dockerd"
                    or os.fsencode(self.directory / "data") not in arguments
                    or os.fsencode(self.socket) not in arguments):
                raise RuntimeError("The PID file does not identify this run's private dockerd.")
            signal.pidfd_send_signal(descriptor, signal.SIGKILL)
        finally:
            os.close(descriptor)
        exit_code = self.process.wait(timeout=40)
        self.process = None
        return {"signal": "SIGKILL", "dockerd_pid": pid, "rootless_launcher_exit": exit_code}

    def confirm_down(self):
        with (self.artifacts / "engine-unavailable.log").open("wb") as log:
            query = subprocess.run([*self.cli, "info"], stdout=log, stderr=log, timeout=5, check=False)
        if query.returncode == 0:
            raise RuntimeError("The private Docker API is still serving after shutdown.")
        return query.returncode


def load_images(engine, *images):
    save = subprocess.Popen(["docker", "image", "save", *images], stdout=subprocess.PIPE)
    try:
        with (engine.artifacts / "image-load.log").open("wb") as log:
            subprocess.run(
                [*engine.cli, "image", "load"], stdin=save.stdout, stdout=log, stderr=log, timeout=360, check=True,
            )
        if save.wait(timeout=10):
            raise RuntimeError("The original Docker Engine failed to export the requested images.")
    finally:
        save.stdout.close()
        if save.poll() is None:
            save.terminate()
            save.wait()
