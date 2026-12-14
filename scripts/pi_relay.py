"""Deploy the ROS 1 relay into the selected existing PuppyPi container.

Uses ordinary interactive SSH authentication and the existing vendor container.
WonderPi Normal calls the original standing service when motion is enabled.
"""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shlex
import socket
import subprocess
import tarfile


ROOT = Path(__file__).resolve().parents[1]
REMOTE_DIR = "/home/pi/docker/src/scout-edge"
CONTAINER_DIR = "/home/ubuntu/share/src/scout-edge"
FILES = ("puppypi_edge_relay.py", "puppypi_ros1_relay.py")


def manager(action, allow_motion, wonderpi_normal=False, continuous_drive=False, robot_id=None,
            *, container_dir=None, port=18765):
    # Executed by the selected container's Python; no host ROS dependencies.
    return f'''
import json,os,signal,subprocess,time
from pathlib import Path
directory=Path({container_dir or CONTAINER_DIR!r})
script=str(directory/'puppypi_ros1_relay.py')
record_path=directory/'process.json'
record=json.loads(record_path.read_text()) if record_path.is_file() else {{}}
def ticks(pid):
    try:
        text=Path('/proc/%s/stat'%pid).read_text()
        fields=text[text.rfind(')')+2:].split()
        return None if fields[0]=='Z' else fields[19]
    except FileNotFoundError:return None
def alive():
    pid=record.get('pid')
    if not pid or ticks(pid)!=record.get('start_ticks'):return False
    return script.encode() in Path('/proc/%s/cmdline'%pid).read_bytes().split(b'\\0')
action={action!r}
if action=='status':
    print(json.dumps({{'alive':alive(),'process':record}}))
elif action=='stop':
    if alive():
        os.kill(record['pid'],signal.SIGINT)
        deadline=time.monotonic()+5
        while alive() and time.monotonic()<deadline:time.sleep(.1)
        if alive():raise RuntimeError('Relay did not stop; inspect without killing unrelated processes')
    print(json.dumps({{'alive':alive(),'process':record}}))
elif action=='start':
    if alive():raise RuntimeError('Owned relay already running; stop explicitly before redeploying')
    directory.mkdir(parents=True,exist_ok=True)
    command='source /home/ubuntu/puppypi/devel/setup.bash; exec python3 -u '+script
    command+=' --host 127.0.0.1 --port {int(port)}'
    if {robot_id!r}:command+=' --robot-id '+{robot_id!r}
    command+=' --continuous-drive' if {continuous_drive!r} else ' --max-burst-s 1'
    if {wonderpi_normal!r}:command+=' --wonderpi-normal'
    if {allow_motion!r}:command+=' --allow-motion'
    with (directory/'relay.log').open('ab',buffering=0) as log:
        process=subprocess.Popen(['/bin/bash','--noprofile','--norc','-c',command],stdout=log,stderr=log,start_new_session=True)
    record={{'pid':process.pid,'start_ticks':ticks(process.pid),'allow_motion':{allow_motion!r},
             'wonderpi_normal':{wonderpi_normal!r},'continuous_drive':{continuous_drive!r},
             'robot_id':{robot_id!r},'script':script}}
    record_path.write_text(json.dumps(record,indent=2)+'\\n')
    time.sleep(2)
    if not alive():raise RuntimeError('Relay exited; inspect '+str(directory/'relay.log'))
    print(json.dumps({{'alive':alive(),'process':record}}))
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["deploy", "status", "stop", "forward", "control-forward", "disconnect"])
    parser.add_argument("--ssh-target", default="pi@127.0.0.1")
    parser.add_argument("--ssh-port", type=int, default=2222)
    parser.add_argument("--container", default="puppypi")
    parser.add_argument("--local-port", type=int)
    parser.add_argument("--robot-id", help="Stable Fleet kit identity")
    parser.add_argument("--relay-dir", type=Path, help="Owner-only directory for Fleet forwarding sockets")
    parser.add_argument("--allow-motion", action="store_true")
    parser.add_argument("--wonderpi-normal", action="store_true",
                        help="Select the vendor Normal profile (stands during motion-enabled startup)")
    parser.add_argument("--continuous-drive", action="store_true",
                        help="Enable hold-to-drive with the vendor Normal profile")
    args = parser.parse_args()
    if args.robot_id and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", args.robot_id):
        parser.error("Invalid Fleet robot ID")
    if args.relay_dir and (not args.robot_id or args.local_port is not None):
        parser.error("--relay-dir requires --robot-id and uses Unix sockets instead of --local-port")
    if args.action == "disconnect" and not args.robot_id:
        parser.error("disconnect requires a Fleet --robot-id")
    if args.continuous_drive and not args.wonderpi_normal:
        parser.error("--continuous-drive requires --wonderpi-normal")
    control_channel = args.action == "control-forward"
    if args.local_port is None:
        args.local_port = 18771 if control_channel else 18769
    if control_channel:
        args.action = "forward"
    session_dir = ROOT / "runs/pi-control"
    run_dir = session_dir / args.robot_id if args.robot_id else session_dir
    run_dir.mkdir(parents=True, exist_ok=True)
    if args.robot_id:
        kit_key = hashlib.sha256(
            f"{args.robot_id}/{args.ssh_target}/{args.ssh_port}/{args.container}".encode()
        ).hexdigest()[:16]
        camera_master, command_master = (session_dir / f"{kit_key}-{name}.sock" for name in ("cam", "cmd"))
    else:
        camera_master, command_master = session_dir / "ssh.sock", session_dir / "command-ssh.sock"
    listen_socket = None
    if args.relay_dir:
        relay_dir = args.relay_dir.resolve()
        if not relay_dir.is_dir() or relay_dir.stat().st_mode & 0o077:
            parser.error("The existing relay directory must be owner-only (0700)")
        channel = "command" if control_channel else "camera"
        listen_socket = relay_dir / f"{args.robot_id}.{channel}.sock"
        if ":" in str(listen_socket) or len(os.fsencode(listen_socket)) >= 108:
            parser.error("The Unix forwarding socket path must be short and contain no colon")
    mapping = f"{listen_socket or f'127.0.0.1:{args.local_port}'}:127.0.0.1:18765"
    master = command_master if control_channel else camera_master
    master_existed = master.exists()
    base = ["ssh", "-o", "ConnectTimeout=8", "-o", "ControlMaster=auto",
            "-o", f"ControlPersist={'yes' if args.relay_dir else '600'}",
            "-o", "StreamLocalBindMask=0177", "-o", f"ControlPath={master}",
            "-p", str(args.ssh_port)]

    def remote(command, data=None):
        return subprocess.check_output(base + [args.ssh_target, command], input=data)

    def manage(action):
        command = shlex.join(["docker", "exec", "-i", args.container, "python3", "-"])
        return json.loads(remote(command, manager(
            action, args.allow_motion, args.wonderpi_normal, args.continuous_drive, args.robot_id,
        ).encode()))

    def disconnect(*masters):
        for selected in masters:
            if selected.exists():
                subprocess.run(["ssh", "-S", str(selected), "-O", "exit",
                                "-p", str(args.ssh_port), args.ssh_target], check=True)

    if args.action == "disconnect":
        disconnect(camera_master, command_master)
        return
    if args.action == "status":
        print(json.dumps(manage("status"), indent=2))
        return
    if args.action == "stop":
        print(json.dumps(manage("stop"), indent=2))
        if args.robot_id:
            disconnect(camera_master, command_master)
        else:
            subprocess.run(base + ["-O", "cancel", "-L", mapping, args.ssh_target], check=False)
            if command_master.exists():
                subprocess.run(["ssh", "-S", str(command_master), "-O", "exit",
                                "-p", str(args.ssh_port), args.ssh_target], check=False)
        return
    if args.action == "deploy":
        if manage("status")["alive"]:
            raise RuntimeError("Relay already running; stop it before replacing source")
        buffer = io.BytesIO()
        receipt = []
        with tarfile.open(fileobj=buffer, mode="w") as archive:
            for name in FILES:
                path = ROOT / "scripts" / name
                archive.add(path, arcname=name)
                receipt.append({"file": name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
        remote("umask 077; mkdir -p " + shlex.quote(REMOTE_DIR)
               + " && tar -xf - -C " + shlex.quote(REMOTE_DIR), buffer.getvalue())
        actual = remote("cd " + shlex.quote(REMOTE_DIR) + " && sha256sum " + " ".join(FILES)).decode()
        for row in receipt:
            if f"{row['sha256']}  {row['file']}" not in actual:
                raise RuntimeError("Remote deployment hash mismatch")
        state = manage("start")
        (run_dir / "deployment.json").write_text(json.dumps({"sources": receipt, "remote": state}, indent=2) + "\n")
        print(json.dumps(state, indent=2))
    if args.action == "forward":
        remote("true")  # Establish this explicit master before multiplex commands.
    # A failed local forward must not leave a newly started relay behind.
    # Do not reuse or stop an unidentified listener.
    try:
        if listen_socket:
            if os.path.lexists(listen_socket):
                raise FileExistsError(f"Forward socket already exists: {listen_socket}")
        else:
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", args.local_port))
        subprocess.run(base + ["-O", "forward", "-o", "ExitOnForwardFailure=yes",
                               "-L", mapping, args.ssh_target], check=True)
    except (OSError, subprocess.CalledProcessError):
        if args.action == "deploy":
            print(json.dumps({"forward_failed_cleanup": manage("stop")}))
        if args.relay_dir and not master_existed:
            disconnect(master)
        raise
    print(f"Selected physical relay: {listen_socket or f'127.0.0.1:{args.local_port}'}; ROS 1; AI workers not started")


if __name__ == "__main__":
    main()
