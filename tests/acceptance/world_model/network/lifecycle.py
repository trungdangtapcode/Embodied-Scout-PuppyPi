"""Interrupt an isolated interactive field launcher after its web page is live."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request


ROOT = Path(__file__).resolve().parents[4]
PORTS = {18086, 18087, 18769}


def listeners():
    output = subprocess.check_output(["ss", "-H", "-ltn"], text=True)
    return PORTS & {int(line.split()[3].rsplit(":", 1)[1]) for line in output.splitlines()}


def containers():
    return set(subprocess.check_output(["docker", "ps", "-aq", "--no-trunc"], text=True).split())


def wait_for_host(make, path):
    deadline = time.monotonic() + 110
    while time.monotonic() < deadline:
        if make.poll() is not None:
            raise RuntimeError(f"Launcher exited early, see {path}")
        if "Manual session." in path.read_text():
            break
        time.sleep(0.25)
    else:
        raise TimeoutError("Missing manual session")
    children = Path(f"/proc/{make.pid}/task/{make.pid}/children").read_text().split()
    (pid,) = map(int, children)
    argv = Path(f"/proc/{pid}/cmdline").read_bytes().decode().strip("\0").split("\0")
    if not argv[-6].endswith("world_model/run.sh") or argv[-4:] != [
        "--drive-only", "low-fps", "interactive", "--serve",
    ]:
        raise RuntimeError("Unexpected launcher")
    directory = (ROOT / argv[-5]).resolve()
    if directory.parent != ROOT / "runs" or not directory.name.startswith("gazebo-field-"):
        raise RuntimeError("Unexpected session path")
    return pid, directory / "gazebo/interactive"


def scenario(evidence, victim):
    if listeners():
        raise RuntimeError("Other test listeners present")
    log = evidence / f"{victim}.log"
    result = {"victim": victim, "complete": False}
    with log.open("x") as stream:
        make = subprocess.Popen(
            ["make", "gazebo-field", "FIELD_PROFILE=low-fps", "FIELD_WORKER=--drive-only"],
            cwd=ROOT, start_new_session=True, stdout=stream, stderr=subprocess.STDOUT,
        )
    try:
        pid, trial = wait_for_host(make, log)
        link = trial / "operator-link"
        identities = {row.split()[0] for row in (trial / "identities").read_text().splitlines()}
        identities.add((link / "container.id").read_text().strip())
        result.update(trial=str(trial), make=make.pid, runner=pid, containers=sorted(identities))
        if len(identities) != 3 or not identities <= containers() or listeners() != PORTS:
            raise RuntimeError("Incomplete startup")
        with urllib.request.urlopen("http://127.0.0.1:18087/", timeout=10) as response:
            result["http_status"] = response.status
            if response.status != 200 or b"PuppyPi" not in response.read():
                raise RuntimeError("Missing Scout application")
        start = time.monotonic()
        if victim == "make":
            make.kill()
        else:
            if make.poll() is not None or os.getpgid(pid) != make.pid:
                raise RuntimeError("Lost trial ownership")
            os.kill(pid, signal.SIGKILL)
        while time.monotonic() - start < 25:
            if make.poll() is not None and not listeners() and not identities & containers():
                break
            time.sleep(0.25)
        else:
            raise TimeoutError("Interactive launcher leaked resources")
        counters = json.loads((link / "final.json").read_text())
        if not any(row["kind"] == "netem" and row["packets"] > 0 for row in counters):
            raise RuntimeError("Missing traffic on the test link")
        result.update(elapsed_s=round(time.monotonic() - start, 3), complete=True)
    finally:
        (evidence / f"{victim}.json").write_text(json.dumps(result, indent=2) + "\n")
        if not result["complete"]:
            try:
                os.killpg(make.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            make.wait(timeout=30)
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    output = Path(sys.argv[1])
    output.mkdir(mode=0o700)
    for name in ("make", "runner"):
        scenario(output, name)
