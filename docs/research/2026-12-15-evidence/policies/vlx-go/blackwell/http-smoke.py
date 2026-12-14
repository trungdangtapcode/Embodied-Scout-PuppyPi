from datetime import datetime, timezone
import base64
import hashlib
import json
import math
from pathlib import Path
import subprocess
import time
import urllib.request
from uuid import uuid4

directory = Path(__file__).resolve().parent
root = directory.parents[1]
old = json.loads((root/"runs/2026-11-12-absent-object-probe/result.json").read_text())
query = "Follow the target person and keep a safe distance."
args = [
    "ssh", "-T", "-p", "2222", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
    "-o", "StrictHostKeyChecking=yes", "-o", "ExitOnForwardFailure=yes",
    "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=3",
    "-L", "127.0.0.1:18323:127.0.0.1:18233", "haivt@127.0.0.1",
    'bash "$HOME/vlx-go/smoke-server.sh"',
]
base = "http://127.0.0.1:18323"
report = {"status": "FAIL", "started_utc": datetime.now(timezone.utc).isoformat(), "engine":"original_vlxgo_cuda_sdpa", "cases": []}


def call(path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(base + path, data=data, headers={"Content-Type":"application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(request, timeout=30 if payload is not None else 3) as response:
        answer = json.load(response)
    return answer, (time.perf_counter()-start)*1000


with (directory/"remote-smoke.log").open("w") as log:
    remote = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=log, stderr=log, text=True)
    failure = None
    try:
        deadline = time.monotonic() + 245
        while time.monotonic() < deadline:
            if remote.poll() is not None:
                raise RuntimeError(f"Remote launcher exited {remote.returncode} before readiness")
            if "VLXGO_READY" in (directory/"remote-smoke.log").read_text(errors="replace"):
                break
            time.sleep(1)
        else:
            raise TimeoutError("Remote Docker worker did not reach readiness")
        health, _ = call("/engine/v1/health/ping")
        assert health == {"is_alive": True}
        report["health"] = health
        for key in ("upstream_person_with_overlay","gazebo_room"):
            source = old["inputs"][key]
            picture = (root/source["path"]).read_bytes()
            assert hashlib.sha256(picture).hexdigest() == source["sha256"]
            session = f"smoke-{uuid4().hex}"
            result, rtt = call("/engine/act", {"id":session,"image":base64.b64encode(picture).decode(),"instruction":query})
            assert result["id"] == session and result["model_mode"] == "text" and result["history_length"] == 1
            assert len(result["waypoints"]) == 8 and all(len(pair)==3 for pair in result["waypoints"])
            assert len(result["action"]) == 3 and all(math.isfinite(v) for point in [*result["waypoints"],result["action"]] for v in point)
            cleared, _ = call("/engine/clear_cache", {"id":session})
            assert cleared == {"id":session, "cleared":True}
            report["cases"].append({"case":key, "source":source, "instruction":query, "ssh_http_round_trip_ms":rtt, "response":result, "cache_clear":cleared})
        report["status"] = "PASS"
    except Exception as error:
        failure = error
        report["error"] = f"{type(error).__name__}: {error}"
    finally:
        try:
            remote.communicate(input=json.dumps(report)+"\n",timeout=38)
        except subprocess.TimeoutExpired:
            remote.terminate()
            remote.wait(timeout=6)
            report["status"] = "FAIL"
            report["teardown_error"] = "Remote launcher did not finish on time"
        report["remote_exit_code"] = remote.returncode
        if remote.returncode:
            report["status"] = "FAIL"
        (directory/"http-smoke.json").write_text(json.dumps(report,indent=2)+"\n")
    if failure:
        raise failure
    if report["status"] != "PASS":
        raise RuntimeError("The remote smoke run or teardown failed")
print("PASS: two original VLX-Go CUDA inference calls over a real SSH-forwarded HTTP connection.")
