import hashlib, json, subprocess, os, time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

root=Path.cwd()
run=Path(__file__).resolve().parent
base="http://127.0.0.1:18677"
env={**os.environ,"CUDA_VISIBLE_DEVICES":"-1","PUPPYPI_WAYPOINT_ENABLED":"0",
     "PUPPYPI_TRACKING_ENABLED":"0","PUPPYPI_MEMORY_ENABLED":"0",
     "PUPPYPI_ENROLLMENT_ENABLED":"0","PUPPYPI_VISION_ENABLED":"0"}
args=[".venv-dev/bin/python","scripts/gazebo_session.py","run",
      "--backend","hiwonder_sdk_qemu_v1","--sdk-profile","joystick-autogait","--scene","furnished_room_v1",
      "--app-port","18677","--relay-port","18678","--render-threads","2","--data-dir",str(run/"scout-evidence")]
with (run/"gazebo-host.log").open("w") as log:
    host=subprocess.Popen(args,cwd=root,env=env,stdout=log,stderr=log)
    try:
        deadline=time.monotonic()+75
        while host.poll() is None and time.monotonic()<deadline:
            try:
                with urlopen(base+"/api/health",timeout=1) as reply:
                    if json.load(reply)["status"]=="ok":
                        break
            except (URLError,TimeoutError):
                pass
            time.sleep(0.3)
        else:
            raise RuntimeError("Native Scout Gazebo session did not reach readiness")
        session=next(Path(s.removeprefix("Session artifacts: ")) for s in (run/"gazebo-host.log").read_text().splitlines() if s.startswith("Session artifacts: "))
        manifest=json.loads((session/"manifest.json").read_text())
        name=manifest["container_name"]
        with (run/"collect_ros.py").open("rb") as script, (run/"ros-capture.log").open("w") as data:
            subprocess.run(["docker","exec","-i",name,"bash","-c","source /opt/ros/noetic/setup.bash && exec python3 -"],
                           stdin=script,stdout=data,stderr=data,check=True,timeout=43)
        import base64
        records=[json.loads(s.split(" ",1)[1]) for s in (run/"ros-capture.log").read_text().splitlines() if s.startswith("SCOUT_FRAME ")]
        records=records[-64:]
        assert len(records)==64 and [r["index"] for r in records]==list(range(64))
        output=run/"gazebo-frames"
        output.mkdir()
        for index,item in enumerate(records):
            data=base64.b64decode(item.pop("image"),validate=True)
            path=output/f"{index:04d}.png"
            path.write_bytes(data)
            item["sha256"]=hashlib.sha256(data).hexdigest()
        result={"source":"Gazebo ROS Image, disarmed Scout native session",
                "topic":"/puppypi/rgb/image_raw","frames":records,
                "session":str(session.relative_to(root)),"container":name}
        (run/"gazebo-capture.json").write_text(json.dumps(result,indent=2)+"\n")
        print("Captured",len(records),"native frames and 6.3 seconds of Gazebo time",flush=True)
    finally:
        if host.poll() is None: host.terminate()
        host.wait(timeout=30)
