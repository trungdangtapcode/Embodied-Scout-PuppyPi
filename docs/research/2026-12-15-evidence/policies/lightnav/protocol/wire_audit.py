"""Exercise the original LightNav WebSocket service with retained real frames."""
import asyncio
from base64 import b64decode, b64encode
import hashlib
import json
from pathlib import Path
import sys

import websockets

ROOT = Path("/input")
QUERIES = (
    ("room", "forward", "Move straight forward. Do not turn."),
    ("room", "right", "Turn right in place without moving forward or backward."),
    ("room", "stop", "Stop immediately. Stay still. Do not move or turn."),
    ("room", "reverse", "Move straight backward. Do not turn."),
    ("room", "clearance", "The table ahead is too close. Back away slowly while keeping it directly in front of you."),
    ("person", "clearance", "The person in the green hoodie is too close. Back away from them without turning."),
)

def send_bytes(data):
    return b64encode(data).decode("ascii")

async def call(socket, action, data):
    await socket.send(json.dumps({"action": action, "data": data}))
    raw = await asyncio.wait_for(socket.recv(), 45)
    message = json.loads(raw)
    assert message["action"] == action and message["data"]["rc"] == 0, message
    return message

def get_sources():
    from io import BytesIO
    from PIL import Image
    from lightnav.cli._frames import _load_video

    room = []
    receipt = json.loads((ROOT / "context-inputs.json").read_text())
    for frame in receipt["gazebo"]["frames"]:
        data = (ROOT / "gazebo-frames" / frame["file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == frame["sha256"]
        room.append(send_bytes(data))

    video_path = ROOT / receipt["person_video"]["filename"]
    assert hashlib.sha256(video_path.read_bytes()).hexdigest() == receipt["person_video"]["sha256"]
    person = []
    for frame in _load_video(str(video_path), 10)[:64]:
        buffer = BytesIO()
        Image.fromarray(frame).save(buffer, format="PNG")
        person.append(send_bytes(buffer.getvalue()))
    assert len(person) == len(room) == 64
    return {"person": person, "room": room}

async def run(task):
    sources = get_sources()
    async with websockets.connect("ws://127.0.0.1:8050", max_size=2**26) as socket:
        login = await call(socket, "login", {"clientId": "scout-lightnav-wire-audit"})
        assert login["data"]["task"] == task
        print("WIRE_LOGIN", json.dumps(login), flush=True)
        for source, case, text in QUERIES:
            for count in (1, 64):
                reset = await call(socket, "reset", {"camera": "pinhole"})
                history = sources[source][-count:]
                for seq, encoded in enumerate(history, 1):
                    result = await call(socket, "next", {
                        "seq": seq, "image": encoded, "instruction": text if seq == count else ""
                    })
                    data = result["data"]
                    assert data["seq"] == seq
                    if seq < count:
                        assert "actions" not in data
                assert data["actions"]["step"] == count
                print("WIRE_CASE", json.dumps({
                    "task": task, "source": source, "case": case, "query": text, "frame_count": count,
                    "frame_sha256": hashlib.sha256(b64decode(history[-1])).hexdigest(),
                    "response": result,
                }), flush=True)

if __name__ == "__main__":
    asyncio.run(run(sys.argv[1]))
