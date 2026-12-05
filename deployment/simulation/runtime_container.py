"""Build and identify the Gazebo runtime and describe its containers."""

from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess

from .bridge_services import isolate_bridge


ROOT = Path(__file__).resolve().parents[2]


def source_hashes():
    paths = [p for p in (ROOT / "robot_runtime").rglob("*")
             if p.is_file() and "__pycache__" not in str(p)]
    paths.append(ROOT / "scripts/puppypi_edge_relay.py")
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def setup(config):
    sources = source_hashes()
    target = ROOT / config.run_dir / "build-context"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(ROOT / "robot_runtime", target, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(ROOT / "scripts/puppypi_edge_relay.py", target / "puppypi_edge_relay.py")
    subprocess.run(["docker", "build", "--label", "io.puppypi.owner=embodied-scout",
                    "-t", config.image, str(target)], check=True)
    if sources != source_hashes():
        raise RuntimeError("Sources changed during build; build again before running")
    image = json.loads(subprocess.check_output(["docker", "image", "inspect", config.image]))[0]
    (ROOT / config.run_dir / "built-image.json").write_text(json.dumps({"image_id": image["Id"], "sources": sources}, indent=2))


def require_built_image(cfg):
    identity = json.loads(subprocess.check_output(["docker", "image", "inspect", cfg.image]))[0]
    built = json.loads((ROOT / cfg.run_dir / "built-image.json").read_text())
    if built["image_id"] != identity["Id"] or built["sources"] != source_hashes():
        raise RuntimeError("Runtime source/image mismatch; run make gazebo-setup explicitly")
    return built


def gazebo_cpu_resources(cpus, period):
    if not math.isfinite(cpus) or cpus <= 0:
        raise ValueError("Gazebo requires a positive finite CPU limit")
    if period is None:
        return {"cpus": cpus}
    if type(period) is not int or not 1000 <= period <= 1000000:
        raise ValueError("Gazebo CPU period must be between 1000 and 1000000 microseconds")
    quota = round(cpus * period)
    if quota < 1000:
        raise ValueError("Gazebo CPU quota must be at least 1000 microseconds")
    return {"cpu_period": period, "cpu_quota": quota}


def prepare_compose(cfg, directory, *, bridge_cpus=None, bridge_opencv_threads=None):
    from scripts.vendor_sdk_runtime import prepare_guest

    built = require_built_image(cfg)
    run = directory.resolve()
    run.mkdir(parents=True, mode=0o700)
    gazebo = {
        "image": built["image_id"], "pull_policy": "never",
        **gazebo_cpu_resources(cfg.cpu_limit, cfg.cpu_period_us), "mem_limit": cfg.memory_limit,
        "environment": {"LP_NUM_THREADS": str(cfg.software_render_threads)},
        "volumes": [{"type": "bind", "source": str(run), "target": "/session", "read_only": True}],
    }
    bridge = None if bridge_cpus is None else isolate_bridge(gazebo, run, bridge_cpus, bridge_opencv_threads)
    (run / "profile.json").write_text(json.dumps(asdict(cfg), indent=2) + "\n")
    sdk, _, guest, _ = prepare_guest(run, cfg.vendor_sdk_profile)
    python_lock = json.loads((ROOT / sdk.lock_path).read_text())["python"]
    guest.update(image=python_lock["image"], pull_policy="never")
    services = {"sdk": guest, "gazebo": gazebo}
    if bridge is not None:
        services["bridge"] = bridge
    overlay = run / "services.json"
    overlay.write_text(json.dumps({"services": services}, indent=2) + "\n")
    print(overlay)


def container_run_command(profile, name, run, image_id):
    """Bound software rendering inside the selected container CPU budget."""
    threads = profile["software_render_threads"]
    if isinstance(threads, bool) or not isinstance(threads, int) or not 1 <= threads <= 16:
        raise ValueError("Software render threads must be an integer between 1 and 16")
    cpu = gazebo_cpu_resources(profile["cpu_limit"], profile.get("cpu_period_us"))
    cpu_args = [argument for field, value in cpu.items()
                for argument in ("--" + field.replace("_", "-"), str(value))]
    return ["docker", "run", "--detach", "--name", name,
            "--label", "io.puppypi.owner=embodied-scout",
            "--publish", "127.0.0.1:{0}:{0}".format(profile["relay_port"]),
            "--mount", "type=bind,source={},target=/session,readonly".format(run),
            "--shm-size", "256m", *cpu_args, "--memory", profile["memory_limit"],
            "--env", "LP_NUM_THREADS={}".format(threads), image_id]


def capture_scene_artifacts(name, run):
    """Retain the actual generated launch/robot without delaying cleanup on failure."""
    outcomes = {}
    for filename in ("vendor-launch.json", "vendor-launch.patch", "simulation.launch", "robot.urdf", "camera-model.json", "physical-model.json"):
        try:
            result = subprocess.run(["docker", "cp", name + ":/tmp/puppypi-scene/" + filename,
                                     str(run / filename)], capture_output=True, timeout=3)
            outcomes[filename] = {"copied": result.returncode == 0,
                                  "error": result.stderr.decode(errors="replace")[:500] if result.returncode else None}
        except subprocess.TimeoutExpired:
            outcomes[filename] = {"copied": False, "error": "artifact copy deadline exceeded"}
    (run / "scene-artifact-capture.json").write_text(json.dumps(outcomes, indent=2))


def stop_gazebo(name, run):
    owned = subprocess.run(["docker", "container", "inspect", name], capture_output=True, text=True, timeout=5)
    if owned.returncode and "No such container" in owned.stderr:
        return
    owned.check_returncode()
    container = json.loads(owned.stdout)[0]
    if container["Config"]["Labels"].get("io.puppypi.owner") != "embodied-scout":
        raise RuntimeError("Refusing Gazebo cleanup: unexpected container ownership")
    container_id = container["Id"]
    try:
        capture_scene_artifacts(container_id, run)
    finally:
        try:
            subprocess.run(["docker", "stop", "--time", "8", container_id], capture_output=True, timeout=12)
        finally:
            subprocess.run(["docker", "rm", "-f", container_id], check=True, capture_output=True, timeout=8)
