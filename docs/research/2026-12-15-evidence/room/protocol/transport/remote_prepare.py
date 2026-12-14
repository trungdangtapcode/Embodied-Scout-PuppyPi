from pathlib import Path
import os,base64,json
r=Path(os.environ['RUN'])
d=[json.loads(v) for v in (r/'latency.jsonl').read_text().splitlines() if json.loads(v)['kind']=='sequence']
frames=[json.loads(s) for s in (r/'rgb2/frames.jsonl').read_text().splitlines()]
q=(r/'forward.txt').read_text().strip()
data={row['index']:base64.b64encode((r/'rgb2'/f"{row['index']:04}.jpg").read_bytes()).decode() for row in d}
(r/'remote-paced-input.json').write_text(json.dumps([d,frames,q,data]))
a=(r/'probes/paced.py').read_text()
a=a[:a.index('r=Path(')]+'import sys\nd,frames,q,jpgs=json.load(sys.stdin)\n'+a[a.index('data=[]'):]
a=a.replace("b=(r/'rgb2'/f'{i:04}.jpg').read_bytes()","b=base64.b64decode(jpgs[str(i)])").replace('127.0.0.1:18589','127.0.0.1:18565').replace("with (r/'paced.jsonl').open('x') as out:",'import contextlib\n    with contextlib.nullcontext(sys.stdout) as out:').replace("print(i,'done',flush=True)","print(i,'done',file=sys.stderr,flush=True)")
compile(a,'localpacetest','exec')
(r/'probes/remote_paced.py').write_text(a)
sh=(r/'probes/paired.sh').read_text().replace('probes/paired.py','probes/remote_paced.py').replace('paired-requests.json','remote-paced-input.json').replace('paired-results.jsonl','remote-paced.jsonl')
(r/'probes/remote_paced.sh').write_text(sh)
