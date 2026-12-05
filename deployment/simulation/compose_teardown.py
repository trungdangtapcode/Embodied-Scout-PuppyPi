"""Remove one prepared Gazebo/SDK Compose project and reclaim its socket."""

import argparse
import json
from pathlib import Path
import subprocess

from .compose_services import BASE_COMPOSE, prepared_service_names
from .sdk_socket import reclaim_sdk_socket


SERVICE_MOUNTS = {"sdk": "/out", "gazebo": "/session", "bridge": "/session"}
OWNER_LABEL = "io.puppypi.owner"
OWNER = "embodied-scout"


def teardown(project: str, directory: Path) -> bool:
    directory = directory.resolve(strict=True)
    overlay = directory / "services.json"
    services = json.loads(overlay.read_text())["services"]
    service_names = prepared_service_names(services)
    if services["sdk"]["labels"].get(OWNER_LABEL) != OWNER:
        raise RuntimeError("Expected a prepared Scout simulator.")
    for name in service_names:
        destination = SERVICE_MOUNTS[name]
        if not any(mount["type"] == "bind" and mount["source"] == str(directory)
                   and mount["target"] == destination for mount in services[name]["volumes"]):
            raise RuntimeError(f"Prepared {name} service belongs to a different directory.")

    compose = ["docker", "compose", "-p", project, "-f", str(BASE_COMPOSE), "-f", str(overlay)]
    inventory = [*compose, "ps", "--all", "--quiet"]
    containers = subprocess.check_output(inventory, text=True, timeout=10).split()
    if containers:
        details = json.loads(subprocess.check_output(["docker", "container", "inspect", *containers], timeout=10))
        for container in details:
            labels = container["Config"]["Labels"]
            name = labels.get("com.docker.compose.service")
            destination = SERVICE_MOUNTS.get(name) if name in service_names else None
            if (labels.get(OWNER_LABEL) != OWNER or labels.get("com.docker.compose.project") != project
                    or destination is None or not any(mount["Type"] == "bind" and mount["Source"] == str(directory)
                                                      and mount["Destination"] == destination
                                                      for mount in container["Mounts"])):
                raise RuntimeError("The selected Compose project uses a different simulator directory or owner.")

    subprocess.run([*compose, "down"], check=True, timeout=35)
    if subprocess.check_output(inventory, text=True, timeout=10).strip():
        raise RuntimeError("The Compose project still owns containers after down.")
    return reclaim_sdk_socket(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--directory", required=True, type=Path)
    args = parser.parse_args()
    try:
        reclaimed = teardown(args.project, args.directory)
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Simulator teardown failed: {error}\n")
    print(json.dumps({"project": args.project, "sdk_socket_reclaimed": reclaimed}))


if __name__ == "__main__":
    main()
