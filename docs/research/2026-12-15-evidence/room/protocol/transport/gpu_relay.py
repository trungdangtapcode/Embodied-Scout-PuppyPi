"""Receive exactly sized binary camera messages. No motion endpoint."""
import sys,asyncio,json,struct,base64,hashlib
from websockets.asyncio.client import connect
def read():
    d=sys.stdin.buffer.read(8)
    if not d:return None
    h,n=struct.unpack('!II',d)
    assert 0<h<4096 and 0<=n<1024*1024
    header=json.loads(sys.stdin.buffer.read(h))
    b=sys.stdin.buffer.read(n)
    if n:
        assert len(b)==n and hashlib.sha256(b).hexdigest()==header.pop('sha')
        header['data']['image']=base64.b64encode(b).decode()
    assert header['action'] in ('login','reset','next')
    return json.dumps(header)
async def main():
    async with connect('ws://127.0.0.1:18565',open_timeout=8,close_timeout=.25,max_queue=6,proxy=None) as c:
        async def rec():
            while True:
                raw=await c.recv()
                print(raw,flush=True)
        async with asyncio.TaskGroup() as tg:
            resp=tg.create_task(rec())
            while (s:=await asyncio.to_thread(read)) is not None:
                await c.send(s)
            resp.cancel()
asyncio.run(main())
