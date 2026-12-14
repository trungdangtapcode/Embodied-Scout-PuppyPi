from pathlib import Path
from zipfile import ZIP_DEFLATED,ZipFile
from hashlib import sha256
import json,os,re
root=Path(os.environ['RUN'])
report=Path('docs/research/2026-12-15-room-signal')
selected={f.name:f for f in report.iterdir() if f.suffix in {'.png','.md','.json'}}
for k in ('charter.md','adapters.sha256','source.txt','instruction.txt','forward.txt'):
    selected['test/'+k]=root/k
for parent in ['trial1','trial3','forward','manual','trial2']:
    for f in (root/parent).rglob('*'):
        rel=str(f.relative_to(root))
        if f.is_file() and (f.parent.name=='inputs' or f.name in ('result.json','state.jsonl','poses.jsonl','commands.log','09-paused-receipts.json','profile.json','control-profile.json','follow.jsonl')):
            selected['test/'+rel]=f
digests=[]
bundle=root/'room-signal.zip'
with ZipFile(bundle,'w',compression=ZIP_DEFLATED,compresslevel=6) as z:
    for name,path in sorted(selected.items()):
        data=path.read_bytes()
        if path.suffix not in ('.png','.jpg'):
            assert not re.search(rb'(?i)(operator_token|pairing_code|cookie|bearer |api_key|authorization|password|epoch|challenge|secret|private_key|/home/|/local/)',data),name
        z.writestr(name,data)
        digests.append(sha256(data).hexdigest()+'  '+name)
    z.writestr('SHA256SUMS','\n'.join(digests)+'\n')
with ZipFile(bundle) as z:
    assert z.testzip() is None
    audit=json.loads(z.read('evidence.json'))
    for name, info in audit['screenshots'].items(): assert sha256(z.read(name)).hexdigest()==info['sha256']
    for name, run in audit['runs'].items():
        folder='test/'+run['artifacts']+'/'
        assert sha256(z.read(folder+'state.jsonl')).hexdigest()==run['state_log_sha256']
        if name=='manual':continue
        assert sha256(z.read(folder+'09-paused-receipts.json')).hexdigest()==run['receipts_sha256']
        assert sha256(z.read(folder+'commands.log')).hexdigest()==run['command_log_sha256']
        for n,job_id in enumerate(run['waypoint_job_ids'],1):
            data=json.loads(z.read(folder+f'inputs/{n:02}.json'))
            assert data['id']==job_id and sha256(z.read(folder+f'inputs/{n:02}.jpg')).hexdigest()==data['sha256']
    print(len(z.namelist()),'entries checked',bundle.stat().st_size,'bytes',len(audit['screenshots']),'screenshots',sum(n.endswith('.jpg') for n in z.namelist()),'inference frames')
