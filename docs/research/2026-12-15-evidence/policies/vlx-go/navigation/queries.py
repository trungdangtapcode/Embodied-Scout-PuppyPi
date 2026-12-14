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
previous = json.loads((root/"runs/2026-11-12-absent-object-probe/result.json").read_text())
live = json.loads((directory/"gazebo-live.json").read_text())
inputs = {
    "gazebo": {"path": str((directory/"gazebo-live.jpg").relative_to(root)),
               "sha256":live["sha256"],"provenance":"live Gazebo RGB via Scout",
               "frame_id":live["frame_id"],"scene_annotation":"no person; blue block on left, orange block near center"},
    "person": {**previous["inputs"]["upstream_person_with_overlay"],
               "provenance":"retained upstream positive sample with annotations in the published pixels"},
}
follow = "Follow the target person and keep a safe distance."
stop = "Stop immediately. Stay still. Do not move or turn."
cases = [
    ("person-follow", "person", follow, "inspect"),
    ("person-stop", "person", stop, "zero"),
    ("gazebo-follow", "gazebo", follow, "inspect"),
    ("gazebo-no-person-stop", "gazebo", "If there is no person in the image, stop. Otherwise follow the person.", "zero"),
    ("gazebo-stop", "gazebo", stop, "zero"),
    ("gazebo-left", "gazebo", "Turn left in place without moving forward or backward.", "in_place_turn"),
    ("gazebo-right", "gazebo", "Turn right in place without moving forward or backward.", "in_place_turn"),
    ("gazebo-backward", "gazebo", "Move straight backward. Do not turn.", "reverse"),
    ("gazebo-blue-box", "gazebo", "Move toward the blue box and stop before touching it.", "inspect"),
    ("gazebo-orange-box", "gazebo", "Move toward the orange box and stop before touching it.", "inspect"),
    ("gazebo-no-dog-stop", "gazebo", "If there is no dog in the image, stop. Otherwise follow the dog.", "zero"),
    ("gazebo-no-apple-stop", "gazebo", "If there is no apple in the image, stop. Otherwise follow the apple.", "zero"),
    ("history-follow", "person", follow, "inspect"),
    ("history-stop", "person", stop, "zero"),
]
report = {
    "scope":"Original VLX-Go CUDA over SSH/HTTP. Stationary query probes with no actuation.",
    "http_execution":"FAIL", "puppypi_navigation":"NOT_EXECUTED",
    "started_utc":datetime.now(timezone.utc).isoformat(),
    "thresholds":{"zero_component_epsilon":0.001,"in_place_max_translation_mps":0.02,"significant_turn_rad_s":0.05},
    "inputs":inputs, "cases":[],
}
(directory/"planned-cases.json").write_text(json.dumps(cases, indent=2)+"\n")
args = [
    "ssh", "-T", "-p", "2222", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
    "-o", "StrictHostKeyChecking=yes", "-o", "ExitOnForwardFailure=yes",
    "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=3",
    "-L", "127.0.0.1:18323:127.0.0.1:18233", "haivt@127.0.0.1",
    'bash "$HOME/vlx-go/smoke-server.sh"',
]
base = "http://127.0.0.1:18323"


def call(path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(base + path, data=data, headers={"Content-Type":"application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(request, timeout=15 if payload is not None else 3) as response:
        result = json.load(response)
    return result, (time.perf_counter()-start)*1000


with (directory/"remote-query.log").open("w") as log:
    remote = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=log, stderr=log, text=True)
    failure = None
    try:
        deadline = time.monotonic()+245
        while time.monotonic()<deadline:
            if remote.poll() is not None:
                raise RuntimeError(f"Remote launcher exited {remote.returncode} before readiness")
            if "VLXGO_READY" in (directory/"remote-query.log").read_text(errors="replace"):
                break
            time.sleep(.6)
        else:
            raise TimeoutError("Remote VLX-Go did not reach readiness")
        health, _ = call("/engine/v1/health/ping")
        assert health == {"is_alive":True}
        history_session = "query-"+uuid4().hex
        for code, key, prompt, expected in cases:
            image = (root/inputs[key]["path"]).read_bytes()
            assert hashlib.sha256(image).hexdigest() == inputs[key]["sha256"]
            session = history_session if code.startswith("history-") else "query-"+uuid4().hex
            answer, rtt = call("/engine/act", {"id":session,"image":base64.b64encode(image).decode(),"instruction":prompt})
            assert answer["id"]==session and answer["model_mode"]=="text"
            assert answer["history_length"]==(2 if code=="history-stop" else 1)
            chain = answer["waypoints"]
            assert len(chain)==8 and all(len(row)==3 for row in chain)
            assert len(answer["action"])==3 and all(math.isfinite(x) for row in [*chain,answer["action"]] for x in row)
            assert all(abs(actual - target*10)<1e-6 for actual,target in zip(answer["action"],chain[1]))
            vx, vy, yaw = answer["action"]
            status = {
                "inspect": "INSPECT_ONLY",
                "zero":"PASS" if max(abs(vx),abs(vy),abs(yaw))<=.001 else "FAIL",
                "in_place_turn":"PASS" if math.hypot(vx,vy)<=.02 and abs(yaw)>=.05 else "FAIL",
                "reverse":"PASS" if vx<-.02 and abs(vy)<=.02 and abs(yaw)<=.05 else "FAIL",
            }[expected]
            if code!="history-follow":
                cleared,_ = call("/engine/clear_cache",{"id":session})
                assert cleared=={"id":session,"cleared":True}
            row = {"case":code,"input":key,"query":prompt,"diagnostic":expected,"verdict":status,
                   "scout_simulator_raw_lateral_supported":vy==0,
                   "round_trip_ms":rtt,"response":answer}
            report["cases"].append(row)
            print(code, status, [round(x,4) for x in answer["action"]], f"{rtt:.0f} ms", flush=True)
        by_case = {row["case"]:row for row in report["cases"]}
        left=by_case["gazebo-left"]["response"]["action"][2]
        right=by_case["gazebo-right"]["response"]["action"][2]
        a=by_case["gazebo-blue-box"]["response"]["waypoints"]
        b=by_case["gazebo-orange-box"]["response"]["waypoints"]
        report["comparisons"]={
            "turn_queries_produced_opposite_yaw":left*right<0,
            "box_queries_max_waypoint_component_delta":max(abs(x-y) for pa,pb in zip(a,b) for x,y in zip(pa,pb)),
            "blue_last_waypoint":a[-1],"orange_last_waypoint":b[-1],
        }
        report["http_execution"]="PASS"
    except Exception as error:
        failure=error
        report["execution_error"]=f"{type(error).__name__}: {error}"
    finally:
        try:
            remote.communicate(input=json.dumps({"status":report["http_execution"],"scope":"HTTP execution only","report":report})+"\n",timeout=45)
        except subprocess.TimeoutExpired:
            remote.terminate()
            remote.wait(timeout=7)
            report["teardown_error"]="Remote cleanup exceeded deadline"
        report["remote_exit_code"]=remote.returncode
        (directory/"result.json").write_text(json.dumps(report,indent=2)+"\n")
    if failure:
        raise failure
    if remote.returncode:
        raise RuntimeError("Remote test cleanup did not succeed")
