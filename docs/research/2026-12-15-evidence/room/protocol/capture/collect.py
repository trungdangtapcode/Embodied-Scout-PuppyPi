import pathlib,base64,subprocess,json,hashlib,os,sys
r=pathlib.Path(os.environ['RUN'])
s=pathlib.Path(sys.argv[1]);p=r/sys.argv[2];p.mkdir()
m=json.loads((s/'manifest.json').read_bytes())
name=m['container_name'];assert name=='puppypi-gazebo-'+s.name
assert m['profile']['app_port']==18093 and m['profile']['camera_hz']==10
(p/'source.txt').write_text(s.name+' '+name+' /puppypi/rgb/image_raw\n')
cmd=['docker','exec','-i',name,'bash','-c','source /opt/ros/noetic/setup.bash && exec python3 -u -c "$1"','read-rgb',(r/'probes/capture.py').read_text()]
with subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True) as proc, (p/'frames.jsonl').open('w') as out:
    t=[]
    for line in proc.stdout:
        if not line.strip().startswith('{'): print('ROS',line[:180]);continue
        f=json.loads(line); data=base64.b64decode(f.pop('image'))
        assert hashlib.sha256(data).hexdigest()==f['sha']
        (p/f"{f['i']:04d}.jpg").write_bytes(data)
        t.append(f['stamp']);print(json.dumps(f),file=out,flush=True)
    assert proc.wait()==0
    dt=[(b-a)/1e6 for a,b in zip(t,t[1:])]
    print(len(t),len(set(t)),min(dt),sorted(dt)[len(dt)//2],max(dt),sum(95<=v<=105 for v in dt))
