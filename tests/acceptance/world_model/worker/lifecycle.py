"""Exercise the deployed session owner with real, CPU-only Compose lifetimes."""

import json
import os
from pathlib import Path
import secrets
from select import select
import shutil
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parents[3] / "deployment/scout/world_model/worker-session.sh"


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


def scenario(root, case):
    owner = f"scout-world-{time.strftime('%Y%m%d%H%M%S', time.gmtime())}-{secrets.token_hex(4)}"
    run = root / owner
    run.mkdir(mode=0o700)
    shutil.copy(HERE / "lifecycle.yaml", run / "compose.yaml")
    shutil.copy(SCRIPT, run)
    (run / "owner").write_text(owner + "\n")
    p = subprocess.Popen(
        ["bash", SCRIPT.name, owner], cwd=run, stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, text=True,
    )
    label = f"label=com.docker.compose.project={owner}"
    info = {"case": case, "owner": owner}
    try:
        print("wrong" if case == "wrong-owner" else owner, file=p.stdin, flush=True)
        if not select([p.stdout], [], [], 20)[0]:
            raise TimeoutError("Missing container identity")
        line = p.stdout.readline().strip()
        if case == "wrong-owner":
            if line or p.wait(3) != 2 or (run / "session.log").exists():
                raise RuntimeError("Started a project without its owner")
        else:
            cid, image, tag = line.split()
            details = json.loads(docker("inspect", cid))[0]
            if (details["Id"], details["Image"], tag) != (cid, image, owner) or \
                    details["Config"]["Labels"]["org.puppypi.owner"] != owner:
                raise RuntimeError("Wrong container")
            info["container"] = cid
            started = time.monotonic()
            if case == "eof":
                p.stdin.close()
            elif case == "hangup":
                p.send_signal(signal.SIGHUP)
            elif case == "worker-exit":
                docker("kill", cid)
                for _ in range(10):
                    if p.poll() is not None:
                        break
                    try:
                        print(owner, file=p.stdin, flush=True)
                    except BrokenPipeError:
                        break
                    time.sleep(0.2)
            # For 'silent', leave the writer open without pulses.
            status = p.wait(50 if case == "silent" else 20)
            info.update(status=status, elapsed_s=time.monotonic() - started)
            if case == "silent" and not 29 <= info["elapsed_s"] <= 45:
                raise RuntimeError("The silent session did not stop at its deadline")
            if (run / "stopped").read_text().strip() != owner:
                raise RuntimeError("Missing owner confirmation")
            info["exit_code"] = int((run / "exit-code").read_text())
            if case == "worker-exit" and (status == 0 or info["exit_code"] != 137):
                raise RuntimeError("Lost the unexpected container exit")
        if docker("ps", "-aq", "--filter", label) or docker("network", "ls", "-q", "--filter", label):
            raise RuntimeError("Leftover resources")
        info["removed"] = True
    finally:
        (run / "observed.json").write_text(json.dumps(info, indent=2) + "\n")
        if p.poll() is None:
            p.terminate()
            p.wait(20)
        if docker("ps", "-aq", "--filter", label):
            subprocess.run(["docker", "compose", "-p", owner, "down"], cwd=run, check=True)
    print(case, owner, round(info.get("elapsed_s", 0), 2), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    evidence = Path(sys.argv[1]).resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    for scenario_name in ("wrong-owner", "eof", "hangup", "worker-exit", "silent"):
        scenario(evidence, scenario_name)
