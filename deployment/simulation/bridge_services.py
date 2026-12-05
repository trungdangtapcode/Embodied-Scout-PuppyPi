"""Build the experimental isolated bridge service within a simulator's budget."""

from decimal import Decimal
from pathlib import Path

from .compose_services import memory_limit_mib


BRIDGE_MEMORY_MIB = 512


def isolate_bridge(gazebo: dict, directory: Path, bridge_cpus: Decimal, opencv_threads: int | None) -> dict:
    period = gazebo.get("cpu_period")
    if not bridge_cpus.is_finite() or bridge_cpus <= 0:
        raise ValueError("The bridge needs a positive finite CPU allocation.")
    if opencv_threads is not None and opencv_threads < 1:
        raise ValueError("The OpenCV bridge thread limit must be positive.")
    if period is None:
        world_cpus = float(Decimal(str(gazebo["cpus"])) - bridge_cpus)
        bridge_cpus_value = float(bridge_cpus)
        if min(world_cpus, bridge_cpus_value) <= 0:
            raise ValueError("The allocation must leave positive Compose CPU limits for Gazebo and the bridge.")
        world_cpu = {"cpus": world_cpus}
        bridge_cpu = {"cpus": bridge_cpus_value}
    else:
        allocation = bridge_cpus * period
        remaining = gazebo["cpu_quota"] - allocation
        if allocation != allocation.to_integral_value() or min(allocation, remaining) < 1000:
            raise ValueError("Each split quota needs at least 1,000 whole microseconds per period.")
        world_cpu = {"cpu_quota": int(remaining)}
        bridge_cpu = {"cpu_period": period, "cpu_quota": int(allocation)}

    world_memory_kib = int((memory_limit_mib(gazebo["mem_limit"]) - BRIDGE_MEMORY_MIB) * 1024)
    if world_memory_kib <= 0:
        raise ValueError("The bridge memory limit must leave memory for Gazebo.")
    world_memory = f"{world_memory_kib}k" if world_memory_kib % 1024 else f"{world_memory_kib // 1024}m"

    scene = directory / "generated-scene"
    scene.mkdir(mode=0o700, exist_ok=True)
    scene_mount = {"type": "bind", "source": str(scene), "target": "/tmp/puppypi-scene"}
    bridge = {
        "image": gazebo["image"], "pull_policy": "never", "init": True,
        "command": ["bridge"], "network_mode": "service:gazebo", "mem_limit": f"{BRIDGE_MEMORY_MIB}m",
        **bridge_cpu,
        "volumes": [*gazebo["volumes"], {**scene_mount, "read_only": True}],
        "depends_on": {"gazebo": {"condition": "service_healthy"}},
        "labels": {"io.puppypi.owner": "embodied-scout"},
        "environment": {"PUPPYPI_SDK_RPC_TRACE": "${PUPPYPI_SDK_RPC_TRACE:-0}"},
        "healthcheck": {
            "test": ["CMD", "python3", "-m", "puppypi_sim.readiness", "/session/profile.json"],
            "interval": "3s", "timeout": "2s", "retries": 15,
        },
        "stop_grace_period": "8s",
    }
    if opencv_threads is not None:
        bridge["environment"]["PUPPYPI_BRIDGE_OPENCV_THREADS"] = str(opencv_threads)
    gazebo["command"] = ["world"]
    gazebo.update(world_cpu, mem_limit=world_memory)
    gazebo["volumes"].append(scene_mount)
    gazebo["healthcheck"] = {
        "test": ["CMD", "python3", "-c", "from xmlrpc.client import ServerProxy; "
                 "r=ServerProxy('http://localhost:11311').hasParam('/scout_readiness','/robot_description'); "
                 "raise SystemExit(0 if r[0] == 1 and r[2] is True else 1)"],
        "interval": "3s", "timeout": "2s", "retries": 15,
    }
    return bridge
