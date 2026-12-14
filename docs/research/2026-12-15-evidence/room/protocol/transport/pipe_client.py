from pathlib import Path
import sys,base64,os,asyncio,json,hashlib,struct
class Pipe:
    async def __aenter__(self):
        owner='scout-room-sqjstbg1'
        p=base64.b64encode((Path(os.environ['RUN'])/'probes/gpu_relay.py').read_bytes()).decode()
        cmd=f"""set -e
test "$(docker ps --filter label=org.puppypi.owner={owner} --format '{{{{.Names}}}}')" = '{owner}'
exec docker exec -i {owner} timeout 30s python -u -c "$(echo {p}|base64 -d)" """
        self.sub=await asyncio.create_subprocess_exec('ssh','-T','-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','ConnectTimeout=7','-p','2224','haivt@127.0.0.1',cmd,stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE)
        return self
    async def send(self,raw):
        h=json.loads(raw)
        b=base64.b64decode(h['data'].pop('image',''))
        if b:h['sha']=hashlib.sha256(b).hexdigest()
        header=json.dumps(h).encode()
        self.sub.stdin.write(struct.pack('!II',len(header),len(b))+header+b)
        await self.sub.stdin.drain()
    async def recv(self):
        s=await self.sub.stdout.readline()
        if not s:raise ConnectionError('input stopped')
        return s
    async def __aexit__(self,*_):
        self.sub.stdin.close()
        try:
            await asyncio.wait_for(self.sub.wait(),6)
        except asyncio.TimeoutError:
            self.sub.terminate()
            await self.sub.wait()
        if self.sub.returncode:raise RuntimeError(f'SSH relay exited {self.sub.returncode}')
