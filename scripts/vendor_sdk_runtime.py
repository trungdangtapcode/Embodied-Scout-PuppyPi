"""Prepare/probe the unchanged ARM SDK on x86 CPU. Never claims a native port."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
from uuid import uuid4
import zipfile

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from deployment.simulation.sdk_socket import reclaim_sdk_socket
from teach_and_find.config import VENDOR_SDK_CALLBACKS, VendorSdkSettings


ROOT = Path(__file__).resolve().parents[1]


def check_hash(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise RuntimeError("SHA-256 mismatch: " + str(path))


def check_launch_inputs(cfg, lock):
    backup = "Restore the exact file from the authorized PuppyPi backup."
    setup_hint = "Run make vendor-sdk-setup."
    board = ROOT / cfg.servo_board_dir
    tools = ROOT / cfg.tools_dir
    qemu = tools / "qemu/usr/bin/qemu-aarch64-static"
    qemu_setup = f"{setup_hint} Move an invalid existing QEMU copy aside first."
    for path, expected, remedy in (
        (ROOT / cfg.sdk_path, cfg.sdk_sha256, backup),
        (ROOT / cfg.driver_dir / "puppy.py", cfg.driver_sha256, backup),
        (board / "servo_controller.py", cfg.servo_controller_sha256, backup),
        (board / "pwm_servo_control.py", cfg.pwm_servo_control_sha256, backup),
        (qemu, lock["qemu"]["binary_sha256"], qemu_setup),
    ):
        try:
            check_hash(path, expected)
        except OSError as error:
            raise RuntimeError(f"Cannot read {path} ({error.strerror}). {remedy}") from error
        except RuntimeError as error:
            raise RuntimeError(f"{error}. {remedy}") from error
    if not os.access(qemu, os.X_OK):
        raise RuntimeError(
            f"QEMU is not executable at {qemu}. Restore execute permission on the verified binary."
        )
    site = tools / "site"
    if not site.is_dir():
        raise RuntimeError(f"SDK Python dependencies are missing at {site}. {setup_hint}")


def fetch(url, path, expected):
    if not path.exists():
        pending = path.with_suffix(path.suffix + ".partial")
        try:
            with urllib.request.urlopen(url, timeout=45) as source, pending.open("wb") as output:
                shutil.copyfileobj(source, output)
            check_hash(pending, expected)
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)
    check_hash(path, expected)


def setup(cfg, lock):
    tools = ROOT / cfg.tools_dir
    tools.mkdir(parents=True, exist_ok=True)
    package = tools / "qemu-user-static.deb"
    fetch(lock["qemu"]["url"], package, lock["qemu"]["sha256"])
    # Extract only the required static executable and license, not every ISA.
    qemu = tools / "qemu/usr/bin/qemu-aarch64-static"
    if not qemu.exists():
        process = subprocess.Popen(["dpkg-deb", "--fsys-tarfile", str(package)], stdout=subprocess.PIPE)
        with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
            for member in archive:
                name = member.name.removeprefix("./")
                if name in {"usr/bin/qemu-aarch64-static", "usr/share/doc/qemu-user-static/copyright"}:
                    target = tools / "qemu" / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.extractfile(member) as source, target.open("wb") as output:
                        shutil.copyfileobj(source, output)
                    target.chmod(0o755 if name.endswith("-static") else 0o644)
        if process.wait() != 0:
            raise RuntimeError("QEMU package extraction failed")
    check_hash(qemu, lock["qemu"]["binary_sha256"])
    site = tools / "site"
    wheels = []
    for item in lock["wheels"]:
        path = tools / item["url"].rsplit("/", 1)[-1]
        fetch(item["url"], path, item["sha256"])
        wheels.append(path)
    if site.exists():
        # A live QEMU process may have these extensions mmap'ed. Never truncate
        # or overwrite its .so files during repeated setup.
        for path in wheels:
            with zipfile.ZipFile(path) as wheel:
                for member in wheel.infolist():
                    if member.is_dir():
                        continue
                    installed = site / member.filename
                    if not installed.is_file() or hashlib.sha256(installed.read_bytes()).digest() != hashlib.sha256(wheel.read(member)).digest():
                        raise RuntimeError("Installed SDK dependency differs from pinned wheel; refusing in-place replacement: " + str(installed))
    else:
        pending = tools / ("site.installing-" + uuid4().hex[:8])
        try:
            pending.mkdir()
            for path in wheels:
                with zipfile.ZipFile(path) as wheel:
                    wheel.extractall(pending)
            pending.rename(site)
        finally:
            if pending.exists():
                shutil.rmtree(pending)
    subprocess.run(["docker", "pull", "--platform", lock["python"]["platform"], lock["python"]["image"]], check=True)
    print("ARM SDK compatibility runtime prepared. Native x86 port: NOT AVAILABLE.")


def guest_service(cfg, lock, run, program, arguments):
    adapters = run / "sdk-adapters"
    adapters.mkdir(exist_ok=True)
    for filename in {"probe_vendor_sdk.py", "vendor_servo_policy.py", program}:
        shutil.copy2(ROOT / "scripts" / filename, adapters / filename)
    sdk_support = ("sdk_wire.py", "sdk_readiness.py") if program == "vendor_sdk_guest.py" else ()
    for filename in sdk_support:
        shutil.copy2(ROOT / "robot_runtime/puppypi_sim" / filename, adapters / filename)
    tools = ROOT / cfg.tools_dir
    qemu = tools / "qemu/usr/bin/qemu-aarch64-static"
    check_hash(qemu, lock["qemu"]["binary_sha256"])
    sdk = ROOT / cfg.sdk_path
    check_hash(sdk, cfg.sdk_sha256)
    image = json.loads(subprocess.check_output(["docker", "image", "inspect", lock["python"]["image"]]))[0]
    if image["Id"] != lock["python"]["image_id"] or image["Architecture"] != "arm64":
        raise RuntimeError("Incompatible or unexpected Python image")
    security = json.loads(subprocess.check_output(["docker", "info", "--format", "{{json .SecurityOptions}}"]))
    user = "0:0" if "name=rootless" in security else str(os.getuid()) + ":" + str(os.getgid())
    files = [
        (qemu, "/qemu", True), (tools / "site", "/site", True),
        (sdk, "/vendor/HiwonderPuppy.so", True), (ROOT / cfg.driver_dir, "/original", True),
        (adapters / "probe_vendor_sdk.py", "/probe_vendor_sdk.py", True),
        (adapters / "vendor_servo_policy.py", "/vendor_servo_policy.py", True),
        (ROOT / cfg.servo_board_dir, "/board-source", True),
        (adapters / program, "/runner.py", True), (run, "/out", False),
    ]
    files.extend((adapters / filename, f"/{filename}", True) for filename in sdk_support)
    environment = {"OPENBLAS_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": "/vendor:/site"}
    if os.environ.get("PUPPYPI_SDK_RPC_TRACE") == "1":
        environment["PUPPYPI_SDK_RPC_TRACE"] = "1"
    return {
        "image": image["Id"], "platform": "linux/arm64", "network_mode": "none",
        "read_only": True, "cpus": cfg.cpu_limit, "mem_limit": cfg.memory_limit,
        "pids_limit": 128, "cap_drop": ["ALL"], "security_opt": ["no-new-privileges"],
        "user": user, "environment": environment, "labels": {"io.puppypi.owner": "embodied-scout"},
        "volumes": [{"type": "bind", "source": str(source), "target": target, "read_only": readonly}
                    for source, target, readonly in files],
        "entrypoint": ["/qemu"],
        "command": [lock["python"]["executable"], "/runner.py", *arguments],
    }


def docker_guest_command(service, name, *, detached=False):
    command = ["docker", "run", "--detach" if detached else "--rm", "--name", name,
               "--platform", service["platform"], "--network", service["network_mode"],
               "--read-only", "--cpus", str(service["cpus"]), "--memory", service["mem_limit"],
               "--pids-limit", str(service["pids_limit"]), "--user", service["user"]]
    for label, value in service["labels"].items():
        command.extend(["--label", f"{label}={value}"])
    for value in service["cap_drop"]:
        command.extend(["--cap-drop", value])
    for value in service["security_opt"]:
        command.extend(["--security-opt", value])
    for key, value in service["environment"].items():
        command.extend(["--env", f"{key}={value}"])
    for volume in service["volumes"]:
        mount = "type=bind,source={},target={}{}".format(
            volume["source"], volume["target"], ",readonly" if volume["read_only"] else ""
        )
        command.extend(["--mount", mount])
    command.extend(["--entrypoint", service["entrypoint"][0], service["image"], *service["command"]])
    return command


def runtime_command(cfg, lock, run, name, program, arguments, detached=False):
    return docker_guest_command(guest_service(cfg, lock, run, program, arguments), name, detached=detached)


def stop_guest(name, run):
    remaining = subprocess.run(["docker", "inspect", name], capture_output=True)
    if remaining.returncode != 0:
        return
    owned = json.loads(remaining.stdout)[0]
    if owned["Config"]["Labels"].get("io.puppypi.owner") != "embodied-scout":
        raise RuntimeError("Refusing cleanup: unexpected container ownership")
    with (run / "sdk-worker.log").open("wb") as log:
        subprocess.run(["docker", "logs", name], stdout=log, stderr=subprocess.STDOUT, check=False)
    subprocess.run(["docker", "stop", "--time", "3", name], check=True, capture_output=True)
    remaining = subprocess.run(["docker", "inspect", name], capture_output=True)
    if remaining.returncode == 0:
        with (run / "sdk-worker.log").open("wb") as log:
            subprocess.run(["docker", "logs", name], stdout=log, stderr=subprocess.STDOUT, check=False)
        subprocess.run(["docker", "rm", name], check=True, capture_output=True)
    reclaim_sdk_socket(run)


def original_servo_limits(cfg):
    """Read the robot's pulse limits from its own board code; no hardcoded copy."""
    import ast
    board = ROOT / cfg.servo_board_dir
    check_hash(board / "servo_controller.py", cfg.servo_controller_sha256)
    check_hash(board / "pwm_servo_control.py", cfg.pwm_servo_control_sha256)
    defaults = [node for node in ast.walk(ast.parse((board / "pwm_servo_control.py").read_text()))
                if isinstance(node, ast.Dict) and [getattr(k, "value", None) for k in node.keys] == ["min", "max"]
                and all(isinstance(v, ast.Constant) for v in node.values)]
    if len(defaults) != 1:
        raise RuntimeError("Original default servo threshold not found")
    low, high = (ast.literal_eval(v) for v in defaults[0].values)
    limits = {servo: [low, high] for servo in range(1, 9)}
    for node in ast.walk(ast.parse((board / "servo_controller.py").read_text())):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "setThreshold"):
            servo, low, high = (ast.literal_eval(a) for a in node.args)
            if servo in limits:
                limits[servo] = [low, high]
    return limits


def prepare_guest(run, profile=None):
    cfg = VendorSdkSettings()
    selected = cfg.profile if profile is None else profile
    if selected not in VENDOR_SDK_CALLBACKS:
        raise ValueError("Unknown original SDK gait profile: " + str(selected))
    lock = json.loads((ROOT / cfg.lock_path).read_text())
    name = "puppypi-vendor-sdk-" + run.name
    arguments = ["--sdk", "/vendor/HiwonderPuppy.so", "--driver", "/original/puppy.py",
                 "--socket", "/out/vendor-sdk.sock", "--initial-output", "/out/vendor-sdk-initial.json",
                 "--expected-sdk", cfg.sdk_sha256, "--expected-driver", cfg.driver_sha256,
                 "--profile", selected, "--callback", VENDOR_SDK_CALLBACKS[selected],
                 "--servo-limits", json.dumps(original_servo_limits(cfg), sort_keys=True),
                 "--board-source", "/board-source/pwm_servo_control.py",
                 "--expected-board", cfg.pwm_servo_control_sha256,
                 "--active-output-max-age-s", str(cfg.active_output_max_age_s)]
    python_switch = os.environ.get("PUPPYPI_SDK_PYTHON_SWITCH_S")
    if python_switch is None and selected == "joystick-autogait":
        python_switch = str(cfg.joystick_python_switch_s)
    if python_switch is not None:
        arguments.extend(["--python-switch-s", python_switch])
    service = guest_service(cfg, lock, run, "vendor_sdk_guest.py", arguments)
    command = docker_guest_command(service, name, detached=True)
    (run / "sdk-manifest.json").write_text(json.dumps({"container_name": name, "command": command, "lock": lock,
         "native_x86_port": False, "sdk_sha256": cfg.sdk_sha256, "driver_sha256": cfg.driver_sha256,
         "board_sha256": cfg.pwm_servo_control_sha256,
         "threshold_source_sha256": cfg.servo_controller_sha256,
         "profile_key": selected, "callback": VENDOR_SDK_CALLBACKS[selected],
         "adapters": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (run / "sdk-adapters").iterdir()}}, indent=2) + "\n")
    return cfg, name, service, command


def start_guest(run, profile=None, *, stopping=None):
    cfg, name, _, command = prepare_guest(run, profile)
    try:
        if stopping is not None and stopping():
            raise KeyboardInterrupt
        subprocess.run(command, check=True, capture_output=True)
        deadline = time.monotonic() + cfg.timeout_s
        while time.monotonic() < deadline:
            if stopping is not None and stopping():
                raise KeyboardInterrupt
            if (run / "vendor-sdk.sock").exists() and (run / "vendor-sdk-initial.json").is_file():
                return name
            state = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", name], capture_output=True, text=True)
            if state.returncode or state.stdout.strip() != "true":
                raise RuntimeError("Original SDK guest stopped during startup")
            if stopping is None:
                time.sleep(.1)
            elif stopping(.1):
                raise KeyboardInterrupt
        raise RuntimeError("Original SDK guest startup timed out")
    except BaseException:
        stop_guest(name, run)
        raise


def probe(cfg, lock, profile, repeat_command_s=None, original_velocity_callback=False):
    run = ROOT / cfg.run_dir / (datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:8])
    run.mkdir(parents=True)
    name = "puppypi-vendor-sdk-" + run.name
    arguments = [
        "--sdk", "/vendor/HiwonderPuppy.so", "--driver", "/original/puppy.py",
        "--demo", "/original/puppy_demo.py", "--profile", profile, "--output", "/out/controller-output.json"]
    if repeat_command_s is not None:
        arguments.extend(["--repeat-command-s", str(repeat_command_s)])
    if original_velocity_callback:
        arguments.append("--original-velocity-callback")
    command = runtime_command(cfg, lock, run, name, "probe_vendor_sdk.py", arguments)
    manifest = {"native_x86_port": False, "runtime": "qemu_linux_user_arm64_on_x86_64",
                "container": name, "lock": lock, "sdk_sha256": cfg.sdk_sha256, "command": command}
    (run / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Artifacts: " + str(run), flush=True)
    try:
        with (run / "execution.log").open("wb") as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=cfg.timeout_s)
    finally:
        # Timeout of the CLI alone must not leave its container behind.
        stop_guest(name, run)
    result = json.loads((run / "controller-output.json").read_text())
    print(json.dumps({"execution": result["execution"], "native_x86_port": False,
                      "profile": profile, "physical_translation": result["physical_translation"]}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["setup", "preflight", "probe"])
    parser.add_argument("--profile", choices=["demo", "stand-slow", "stand-fast"])
    parser.add_argument("--repeat-command-s", type=float)
    parser.add_argument("--original-velocity-callback", action="store_true")
    args = parser.parse_args()
    cfg = VendorSdkSettings()
    lock = json.loads((ROOT / cfg.lock_path).read_text())
    if args.action == "setup":
        setup(cfg, lock)
    elif args.action == "preflight":
        try:
            check_launch_inputs(cfg, lock)
        except RuntimeError as error:
            parser.exit(1, f"Original Hiwonder SDK preflight failed. {error}\n")
        print("Original Hiwonder SDK launch inputs verified.")
    else:
        if args.profile is None:
            parser.error("Probe requires an explicitly selected --profile")
        probe(cfg, lock, args.profile, args.repeat_command_s, args.original_velocity_callback)


if __name__ == "__main__":
    main()
