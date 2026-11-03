import asyncio,json
from pathlib import Path
from aiortc import VideoStreamTrack
from aiortc.contrib.media import MediaRelay
async def run(buffered):
 source=VideoStreamTrack();relay=MediaRelay();proxy=relay.subscribe(source,buffered=buffered)
 first=await proxy.recv();await asyncio.sleep(2)
 queued=proxy._queue.qsize() if proxy._queue is not None else None
 next_frame=await proxy.recv()
 result={'buffered':buffered,'first_pts':first.pts,'next_pts_after_consumer_stall':next_frame.pts,'queued_frames':queued,'scope':'original upstream synthetic green VideoStreamTrack; queue behavior only'}
 proxy.stop();source.stop();await asyncio.sleep(.1);return result
async def main():
 rows=[await run(True),await run(False)]
 Path('runs/webrtc-research-2026-11-03/relay-probe.json').write_text(json.dumps(rows,indent=2)+'\n')
asyncio.run(main())
