"""Apply a diagnostic CPU quota or affinity to one prepared Gazebo service."""

import argparse
import json
import os
from pathlib import Path


def main(run, cpu_limit, cpu_set):
    overlay_path = run / "services.json"
    profile_path = run / "profile.json"
    overlay = json.loads(overlay_path.read_text())
    profile = json.loads(profile_path.read_text())
    gazebo = overlay["services"]["gazebo"]
    period = gazebo.get("cpu_period")
    previous = gazebo["cpus"] if period is None else gazebo["cpu_quota"] / period
    if previous != profile["cpu_limit"] or int(previous) != previous:
        raise ValueError("Expected a matching whole-CPU quota in the prepared profile and overlay")
    if cpu_limit is None:
        cpu_limit = int(previous)
    allowed = os.sched_getaffinity(0)
    if not 1 <= cpu_limit <= len(allowed):
        raise ValueError("The diagnostic CPU limit must fit the host's allowed CPU count")
    affinity = None
    if cpu_set is not None:
        selected = set(cpu_set)
        if len(selected) != len(cpu_set) or len(selected) != cpu_limit or not selected <= allowed:
            raise ValueError("The affinity must list one distinct allowed CPU per CPU in the quota")
        if "entrypoint" in gazebo:
            raise ValueError("Expected the Gazebo image's original entrypoint")
        affinity = ",".join(map(str, sorted(selected)))
        gazebo["entrypoint"] = ["/usr/bin/taskset", "--cpu-list", affinity,
                                "/bin/bash", "/opt/puppypi/entrypoint.sh"]
    if period is None:
        gazebo["cpus"] = cpu_limit
    else:
        gazebo["cpu_quota"] = cpu_limit * period
    profile["cpu_limit"] = cpu_limit
    overlay_path.write_text(json.dumps(overlay, indent=2) + "\n")
    profile_path.write_text(json.dumps(profile, indent=2) + "\n")
    (run / "cpu-quota-diagnostic.json").write_text(
        json.dumps({"service": "gazebo", "previous_cpus": previous, "selected_cpus": cpu_limit,
                    "period_us": period, "quota_us": gazebo.get("cpu_quota"),
                    "cpu_set": affinity}) + "\n"
    )
    print(cpu_limit - int(previous))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--cpus", type=int)
    parser.add_argument("--cpu-set", type=str, help="Comma-separated CPU identifiers")
    args = parser.parse_args()
    cpu_set = None
    if args.cpu_set is not None:
        try:
            cpu_set = [int(cpu) for cpu in args.cpu_set.split(",")]
        except ValueError:
            parser.error("--cpu-set requires comma-separated CPU identifiers")
    if args.cpus is None and cpu_set is None:
        parser.error("Choose --cpus or --cpu-set")
    main(args.run, args.cpus, cpu_set)
