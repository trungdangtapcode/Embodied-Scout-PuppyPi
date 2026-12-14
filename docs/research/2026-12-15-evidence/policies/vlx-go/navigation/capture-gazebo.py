from http.cookiejar import CookieJar
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener
from PIL import Image

out = Path(__file__).resolve().parent
root = out.parents[1]
base = "http://127.0.0.1:18677"
env = dict(os.environ, CUDA_VISIBLE_DEVICES="-1", PUPPYPI_WAYPOINT_ENABLED="0",
           PUPPYPI_TRACKING_ENABLED="0", PUPPYPI_MEMORY_ENABLED="0",
           PUPPYPI_ENROLLMENT_ENABLED="0", PUPPYPI_VISION_ENABLED="0")
args = [".venv-dev/bin/python","scripts/gazebo_session.py","run",
        "--backend","hiwonder_sdk_qemu_v1","--sdk-profile","joystick-autogait",
        "--scene","furnished_room_v1","--app-port","18677","--relay-port","18678",
        "--render-threads","2","--data-dir",str(out/"scout-evidence")]
client = build_opener(HTTPCookieProcessor(CookieJar()))
with (out/"gazebo-host.log").open("w") as log:
    host = subprocess.Popen(args, cwd=root, env=env, stdout=log, stderr=log)
    try:
        deadline = time.monotonic()+80
        while time.monotonic()<deadline and host.poll() is None:
            try:
                with client.open(base+"/api/health",timeout=1) as response:
                    assert json.load(response)["status"]=="ok"
                break
            except URLError:
                time.sleep(.3)
        else:
            raise RuntimeError("Native Gazebo app failed preflight")
        text = (out/"gazebo-host.log").read_text()
        paths = [line.removeprefix("Session artifacts: ") for line in text.splitlines() if line.startswith("Session artifacts: ")]
        session = Path(paths[0])
        credentials = session/"pairing-code.txt"
        token = credentials.read_text().strip()
        with client.open(Request(base+"/api/session",data=json.dumps({"token":token}).encode(),
                                 headers={"Content-Type":"application/json"}),timeout=5) as response:
            assert json.load(response)["paired"]
        for _ in range(45):
            with client.open(base+"/api/state",timeout=5) as response:
                state=json.load(response)
            if state["camera"].get("frame_id"):
                break
            time.sleep(.2)
        assert state["mode"]=="simulation" and not state["control"]["armed"]
        camera = state["camera"]
        with client.open(base+"/api/frame.jpg?"+urlencode({"id":camera["frame_id"]}),timeout=5) as response:
            jpeg = response.read()
            assert response.headers["X-Frame-Id"]==camera["frame_id"]
            timestamp=response.headers["X-Captured-At"]
        with Image.open(io.BytesIO(jpeg)) as image:
            size=list(image.size)
            image.verify()
        (out/"gazebo-live.jpg").write_bytes(jpeg)
        (out/"gazebo-live.json").write_text(json.dumps({"frame_id":camera["frame_id"],"captured_at":timestamp,
            "sha256":hashlib.sha256(jpeg).hexdigest(),"size":size,"simulation":state["simulation"],
            "camera_metadata":camera,"session_artifacts":str(session.relative_to(root))},indent=2)+"\n")
        print("Gazebo RGB capture verified", camera["frame_id"], size, flush=True)
    finally:
        if host.poll() is None:
            host.terminate()
        host.wait(timeout=24)
