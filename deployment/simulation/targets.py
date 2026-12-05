"""Read the registry's Gazebo IDs and Compose relay aliases."""

import argparse
from collections.abc import Iterable, Iterator
from pathlib import Path

from teach_and_find.mobile.fleet.registry import FleetTarget, GazeboRobotConfig, load_registry


def gazebo_entries(registry: Iterable[FleetTarget]) -> Iterator[GazeboRobotConfig]:
    return (entry for entry in registry if isinstance(entry, GazeboRobotConfig))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registry", type=Path)
    args = parser.parse_args()
    try:
        registry = load_registry(args.registry)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    for entry in gazebo_entries(registry):
        print(entry.id, entry.relay_host, sep="\t")


if __name__ == "__main__":
    main()
