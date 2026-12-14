"""Actual SDK service vs separately recorded original conversion outputs."""
import json
from pathlib import Path
import socket
import struct
import sys
import time
sys.path.insert(0, "scripts")
from vendor_sdk_runtime import start_guest, stop_guest

run = Path('runs/2026-11-13-official-alignment/paired-service').resolve()
run.mkdir(parents=True, exist_ok=True)
name = start_guest(run, 'stand-slow')
result = {'scope': 'Actual unchanged SDK and original source conversion; virtual I/O only', 'native_x86_port': False}

def exact(s, n):
    b=b''
    while len(b)<n:
        d=s.recv(n-len(b))
        if not d:raise ConnectionError('SDK worker closed')
        b+=d
    return b

def rpc(s, data):
    b=json.dumps({'version':3,**data}).encode();s.sendall(struct.pack('!I',len(b))+b)
    return json.loads(exact(s,struct.unpack('!I',exact(s,4))[0]))['value']

try:
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
        s.settimeout(.15);s.connect(str(run/'vendor-sdk.sock'))
        result['metadata']=rpc(s,{'op':'metadata'})
        source=json.loads(Path('runs/vendor-sdk/20261112-174025-cae2533e/controller-output.json').read_text())
        names=list(result['metadata']['initial']['positions'])
        errors=[];count=0;all_exact=True
        for case in source['cases']:
            for sample in case['samples'][::4]:
                output=rpc(s,{'op':'verify_conversion','coords_cm':sample['coords_cm']})['positions']
                for n,expected in zip(names,sample['original_joint_targets_rad']):
                    delta=abs(output[n]-expected);errors.append(delta);all_exact=all_exact and delta==0
                count+=1
        result.update(paired_inputs=count,paired_joint_values=len(errors),max_absolute_error=max(errors),all_exact=all_exact)
        assert max(errors)<=1e-12
        before=rpc(s,{'op':'halt'})
        try:
            rpc(s,{'op':'sample','deadline_monotonic':time.monotonic()-1,'active':True,
                   'command':{'source_id':'deliberately-expired-test','x_cm_s':2.,'yaw_rad_s':0.}})
            raise RuntimeError('Expired command unexpectedly accepted')
        except ConnectionError:pass
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
        s.settimeout(.15);s.connect(str(run/'vendor-sdk.sock'))
        after=rpc(s,{'op':'halt'})
        result['expired_command_count_before']=before['command_count'];result['expired_command_count_after']=after['command_count']
        assert before['command_count']==after['command_count']==0
    result['pass']=True
finally:
    stop_guest(name,run)
    Path('runs/2026-11-13-official-alignment/paired-worker-result.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='metadata'},indent=2))
