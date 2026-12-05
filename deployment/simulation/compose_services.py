"""Docker Compose adapter for prepared Gazebo and SDK service pairs."""

from dataclasses import dataclass
import json
from math import isfinite
import os
from pathlib import Path
import re
import subprocess

BASE_COMPOSE = Path(__file__).with_name("compose.yaml")
SERVICE_NAMES = ("gazebo", "sdk")
SEPARATE_BRIDGE_SERVICES = ("bridge", *SERVICE_NAMES)
RESERVED_STATES = frozenset({"running", "paused", "restarting", "removing"})
CONTAINER_STATES = RESERVED_STATES | {"created", "exited", "dead"}


@dataclass(frozen=True)
class ComposeServiceStates:
    by_name: dict[str, str]

    @property
    def running(self) -> set[str]:
        return {name for name, state in self.by_name.items() if state == "running"}

    @property
    def reserved(self) -> set[str]:
        return {name for name, state in self.by_name.items() if state in RESERVED_STATES}

    @property
    def blocked(self) -> dict[str, str]:
        return {name: self.by_name[name] for name in self.reserved - self.running}


@dataclass(frozen=True)
class Simulator:
    id: str
    project: str
    relay: str
    overlay: Path
    cpus: float
    memory_mib: float
    service_names: tuple[str, ...] = SERVICE_NAMES

    @property
    def relay_service(self) -> str:
        return "bridge" if "bridge" in self.service_names else "gazebo"

    def compose(self, *args, timeout: int = 12, operation_fd: int | None = None) -> str:
        result = subprocess.run(
            ["docker", "compose", "-p", self.project, "-f", str(BASE_COMPOSE), "-f", str(self.overlay), *args],
            env={**os.environ, "SCOUT_SIMULATOR_NAME": self.relay},
            capture_output=True, text=True, timeout=timeout,
            pass_fds=() if operation_fd is None else (operation_fd,),
        )
        if result.returncode:
            raise RuntimeError(f"Compose command failed: {result.stderr[-600:].strip()}")
        return result.stdout

    def services(self) -> ComposeServiceStates:
        states = {}
        rows = self.compose("ps", "--all", "--format", "{{.Service}} {{.State}}")
        for row in rows.strip().splitlines():
            name, state = row.split()
            if name not in self.service_names or name in states or state not in CONTAINER_STATES:
                raise ValueError(f"Unexpected Compose service state for {self.id}: {row!r}.")
            states[name] = state
        return ComposeServiceStates(states)

    def service_state(self, service: str) -> dict | None:
        containers = self.compose("ps", "-a", "-q", service, timeout=3).split()
        if not containers:
            return None
        if len(containers) != 1:
            raise RuntimeError(f"Expected one Compose container for {service}.")
        result = subprocess.run(
            ["docker", "inspect", "--type", "container", "--format", "{{json .State}}", containers[0]],
            capture_output=True, text=True, timeout=3, check=True,
        )
        return json.loads(result.stdout)

    def sdk_failed_before_gazebo_start(self) -> bool:
        sdk = self.service_state("sdk")
        if not sdk or not sdk["Running"] or (sdk.get("Health") or {}).get("Status") != "unhealthy":
            return False
        gazebo = self.service_state("gazebo")
        return (gazebo is not None and gazebo["Status"] == "created" and gazebo["Pid"] == 0
                and gazebo["StartedAt"] == "0001-01-01T00:00:00Z")

    def readiness_failure(self) -> dict | None:
        for service, prefix in (("sdk", "SDK"), (self.relay_service, "Gazebo")):
            probe = self.failed_health_probe(service)
            if probe and probe["Output"].startswith(f"{prefix} readiness failed:"):
                return {"service": service, "ended_at": probe["End"], "exit_code": probe["ExitCode"],
                        "output": probe["Output"].strip()}
        return None

    def failed_health_probe(self, service: str) -> dict | None:
        try:
            state = self.service_state(service)
            if not state or not state["Running"]:
                return None
            health = state.get("Health") or {}
            entries = health.get("Log", []) if health.get("Status") in {"starting", "unhealthy"} else []
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
            return None
        return entries[-1] if entries and entries[-1]["ExitCode"] != 0 else None


def memory_limit_mib(value: str) -> float:
    matched = re.fullmatch(r"(\d+)([kmg])", value, re.I)
    if matched is None:
        raise ValueError(f"Unsupported Compose memory limit {value!r}")
    return int(matched[1]) * {"k": 1 / 1024, "m": 1, "g": 1024}[matched[2].lower()]


def service_cpu_limit(service: dict) -> float:
    if "cpu_period" in service or "cpu_quota" in service:
        period, quota = service.get("cpu_period"), service.get("cpu_quota")
        if ("cpus" in service or type(period) is not int or type(quota) is not int
                or not 1000 <= period <= 1000000 or quota < 1000):
            raise ValueError("Expected one finite Compose CPU limit with a valid period and quota.")
        return quota / period
    cpus = float(service["cpus"])
    if not isfinite(cpus) or cpus <= 0:
        raise ValueError("Expected a positive finite Compose CPU limit.")
    return cpus


def prepared_service_names(services: dict) -> tuple[str, ...]:
    names = set(services)
    for expected in (SERVICE_NAMES, SEPARATE_BRIDGE_SERVICES):
        if names == set(expected):
            return expected
    raise ValueError(f"Unexpected prepared simulator services: {', '.join(sorted(names))}.")


def prepare_targets(registry, project: str, profiles: Path) -> dict[str, Simulator]:
    from .targets import gazebo_entries

    targets = {}
    for record in gazebo_entries(registry):
        overlay = profiles / record.id / "services.json"
        services = json.loads(overlay.read_bytes())["services"]
        service_names = prepared_service_names(services)
        targets[record.id] = Simulator(
            record.id, f"{project}-{record.id}", record.relay_host, overlay,
            sum(service_cpu_limit(service) for service in services.values()),
            sum(memory_limit_mib(service["mem_limit"]) for service in services.values()),
            service_names,
        )
    return targets
