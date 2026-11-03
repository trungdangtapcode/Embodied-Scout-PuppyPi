"""Run both original upstream filexfer entry points with in-process signaling."""
import asyncio,hashlib,importlib.util,io,json
from pathlib import Path
from aiortc import RTCPeerConnection,RTCConfiguration
from aiortc.contrib.signaling import BYE
r=Path('runs/webrtc-research-2026-11-03')
s=importlib.util.spec_from_file_location('original_filexfer','.upstream/aiortc-1.15.0/examples/datachannel-filexfer/filexfer.py')
u=importlib.util.module_from_spec(s);s.loader.exec_module(u)
class Signal:
 def __init__(self):self.q=asyncio.Queue(maxsize=2);self.peer=None
 async def connect(self):pass
 async def receive(self):return await self.q.get()
 async def send(self,message):
  await self.peer.q.put(message)
  if message is BYE:await self.q.put(BYE)
async def main():
 a,b=Signal(),Signal();a.peer=b;b.peer=a
 left=RTCPeerConnection(RTCConfiguration(iceServers=[]));right=RTCPeerConnection(RTCConfiguration(iceServers=[]))
 payload=(r/'upstream-testsrc.mp4').read_bytes();output=io.BytesIO()
 try:
  await asyncio.wait_for(asyncio.gather(u.run_offer(left,a,io.BytesIO(payload)),u.run_answer(right,b,output)),20)
  digest=lambda x:hashlib.sha256(x).hexdigest()
  result={'scope':'original reliable ordered aiortc filexfer example; same-host components, not proposed live datagram scheduler','bytes':len(payload),'input_sha256':digest(payload),'output_sha256':digest(output.getvalue()),'equal':payload==output.getvalue()}
  (r/'filexfer-probe.json').write_text(json.dumps(result,indent=2)+'\n');assert result['equal']
 finally:await asyncio.gather(left.close(),right.close())
asyncio.run(main())
