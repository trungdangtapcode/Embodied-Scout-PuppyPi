"""Capture kernel CPU placement and throttling for the owned Gazebo test."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import time


def cpu_set(cpu_list):
    result = set()
    for part in cpu_list.split(","):
        bounds = part.split("-", 1)
        result.update(range(int(bounds[0]), int(bounds[-1]) + 1))
    return result


def allowed_cpus(pid):
    status = Path(f"/proc/{pid}/status").read_text()
    return next(line.split()[1] for line in status.splitlines() if line.startswith("Cpus_allowed_list:"))


def process_task_affinity(pid):
    masks = Counter()
    for task in Path(f"/proc/{pid}/task").iterdir():
        try:
            masks[allowed_cpus(int(task.name))] += 1
        except FileNotFoundError:
            continue
    if not masks:
        raise RuntimeError(f"No live tasks visible for process {pid}")
    return {
        "allowed_cpus": sorted(set.union(*(cpu_set(mask) for mask in masks))),
        "task_masks": dict(sorted(masks.items())),
    }


def openmp_environment(pid):
    allowed = {b"OMP_PROC_BIND", b"OMP_PLACES", b"OMP_WAIT_POLICY", b"GOMP_SPINCOUNT"}
    result = {}
    for entry in Path(f"/proc/{pid}/environ").read_bytes().split(b"\0"):
        key, _, value = entry.partition(b"=")
        if key in allowed:
            result[key.decode()] = value.decode()
    return result


def cgroup(pid):
    return next(
        line.removeprefix("0::/") for line in Path(f"/proc/{pid}/cgroup").read_text().splitlines()
        if line.startswith("0::/")
    )


def task_masks(container_id, group, *, apply=None):
    pids = subprocess.check_output(["docker", "top", container_id, "-eo", "pid"],
                                   text=True, timeout=5).split()[1:]
    masks = {}
    for pid in pids:
        for thread in Path(f"/proc/{pid}/task").glob("[0-9]*"):
            tid = int(thread.name)
            try:
                if cgroup(tid) != group:
                    raise RuntimeError(f"Task {tid} is outside the owned container cgroup")
                if apply is not None and os.sched_getaffinity(tid) != apply:
                    os.sched_setaffinity(tid, apply)
                masks[tid] = allowed_cpus(tid)
            except (FileNotFoundError, ProcessLookupError):
                continue
    if not masks:
        raise RuntimeError(f"No live tasks visible for container {container_id}")
    return masks


def container_cpu(name, expected, *, apply=False):
    properties = subprocess.check_output([
        "docker", "inspect", "--format",
        '{{.Id}} {{json .HostConfig.CpusetCpus}} {{.State.Pid}} {{index .Config.Labels "io.puppypi.owner"}}',
        name,
    ], text=True, timeout=5)
    container_id, configured_cpus, pid, owner = properties.split()
    if owner != "embodied-scout":
        raise RuntimeError(f"Unexpected ownership for container {name}")
    group = cgroup(pid)
    if apply and expected is not None:
        task_masks(container_id, group, apply=expected)
    masks = task_masks(container_id, group)
    misplaced = []
    if expected is not None:
        for tid, mask in masks.items():
            if cpu_set(mask) == expected:
                continue
            try:
                thread_name = Path(f"/proc/{tid}/comm").read_text().strip()
            except FileNotFoundError:
                thread_name = None
            misplaced.append({"task": tid, "name": thread_name, "allowed_cpus": mask})
    counters = (Path("/sys/fs/cgroup") / group / "cpu.stat").read_text()
    return {
        "name": name,
        "configured_cpus": json.loads(configured_cpus),
        "allowed_cpus": allowed_cpus(pid),
        "task_count": len(masks),
        "task_allowed_cpus": sorted(set(masks.values())),
        "misplaced_tasks": misplaced,
        "cpu_stat": {key: int(value) for key, value in map(str.split, counters.splitlines())},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("host_pid", type=int)
    parser.add_argument("worker_pid", type=int)
    parser.add_argument("--simulator-cpus", type=cpu_set)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    manifest = json.loads((args.run / "manifest.json").read_text())
    sdk = json.loads((args.run / "sdk-manifest.json").read_text())
    worker = allowed_cpus(args.worker_pid)
    worker_tasks = process_task_affinity(args.worker_pid)
    host = allowed_cpus(args.host_pid)
    expected = args.simulator_cpus
    if expected is not None and expected.intersection(worker_tasks["allowed_cpus"]):
        raise RuntimeError("Requested simulator and actual worker CPUs overlap")
    containers = {
        "gazebo": container_cpu(manifest["container_name"], expected, apply=args.apply),
        "sdk": container_cpu(sdk["container_name"], expected, apply=args.apply),
    }
    print(json.dumps({
        "monotonic_s": time.monotonic(),
        "host_allowed_cpus": host,
        "worker_allowed_cpus": worker,
        "worker_tasks": worker_tasks,
        "worker_openmp_environment": openmp_environment(args.worker_pid),
        "containers": containers,
    }, indent=2))
    if any(container["misplaced_tasks"] for container in containers.values()):
        raise SystemExit("Verified CPU placement differs from the requested simulator CPUs")


if __name__ == "__main__":
    main()
