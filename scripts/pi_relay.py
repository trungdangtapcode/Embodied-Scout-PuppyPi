"""Deploy the ROS 1 relay into the selected existing PuppyPi container.

Uses ordinary interactive SSH authentication. Never stores a password, replaces
vendor files, starts a container, or sends a movement command.
"""

import argparse
import hashlib
import io
import json
from pathlib import Path
import shlex
import socket
import subprocess
import tarfile


ROOT = Path(__file__).resolve().parents[1]
REMOTE_DIR = "/home/pi/docker/src/scout-edge"
CONTAINER_DIR = "/home/ubuntu/share/src/scout-edge"
FILES = ("puppypi_edge_relay.py", "puppypi_ros1_relay.py")


def manager(action, allow_motion):
    # Executed by the selected container's Python; no host ROS dependencies.
    return f'''
import json,os,signal,subprocess,time
from pathlib import Path
directory=Path({CONTAINER_DIR!r})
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
    command+=' --host 127.0.0.1 --port 18765 --max-forward-cm-s 2 --max-yaw-rad-s .1 --max-burst-s 1'
    if {allow_motion!r}:command+=' --allow-motion'
    with (directory/'relay.log').open('ab',buffering=0) as log:
        process=subprocess.Popen(['/bin/bash','--noprofile','--norc','-c',command],stdout=log,stderr=log,start_new_session=True)
    record={{'pid':process.pid,'start_ticks':ticks(process.pid),'allow_motion':{allow_motion!r},'script':script}}
    record_path.write_text(json.dumps(record,indent=2)+'\\n')
    time.sleep(2)
    if not alive():raise RuntimeError('Relay exited; inspect '+str(directory/'relay.log'))
    print(json.dumps({{'alive':alive(),'process':record}}))
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["deploy", "status", "stop", "forward", "control-forward"])
    parser.add_argument("--ssh-target", default="pi@127.0.0.1")
    parser.add_argument("--ssh-port", type=int, default=2222)
    parser.add_argument("--container", default="puppypi")
    parser.add_argument("--local-port", type=int)
    parser.add_argument("--allow-motion", action="store_true")
    args = parser.parse_args()
    control_channel = args.action == "control-forward"
    if args.local_port is None:
        args.local_port = 18771 if control_channel else 18769
    if control_channel:
        args.action = "forward"
    run_dir = ROOT / "runs/pi-control"
    run_dir.mkdir(parents=True, exist_ok=True)
    base = ["ssh", "-o", "ConnectTimeout=8", "-o", "ControlMaster=auto",
            "-o", "ControlPersist=600", "-o", f"ControlPath={run_dir / ('command-ssh.sock' if control_channel else 'ssh.sock')}",
            "-p", str(args.ssh_port)]

    def remote(command, data=None):
        return subprocess.check_output(base + [args.ssh_target, command], input=data)

    def manage(action):
        command = shlex.join(["docker", "exec", "-i", args.container, "python3", "-"])
        return json.loads(remote(command, manager(action, args.allow_motion).encode()))

    if args.action == "status":
        print(json.dumps(manage("status"), indent=2))
        return
    if args.action == "stop":
        print(json.dumps(manage("stop"), indent=2))
        subprocess.run(base + ["-O", "cancel", "-L",
            f"127.0.0.1:{args.local_port}:127.0.0.1:18765", args.ssh_target], check=False)
        command_socket = run_dir / "command-ssh.sock"
        if command_socket.exists():
            subprocess.run(["ssh", "-S", str(command_socket), "-O", "exit",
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
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", args.local_port))
        subprocess.run(base + ["-O", "forward", "-o", "ExitOnForwardFailure=yes", "-L",
            f"127.0.0.1:{args.local_port}:127.0.0.1:18765", args.ssh_target], check=True)
    except (OSError, subprocess.CalledProcessError):
        if args.action == "deploy":
            print(json.dumps({"forward_failed_cleanup": manage("stop")}))
        raise
    print(f"Selected physical relay: 127.0.0.1:{args.local_port}; ROS 1; AI workers not started")


if __name__ == "__main__":
    main()
