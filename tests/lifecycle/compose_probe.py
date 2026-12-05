from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import signal
import subprocess
import traceback
import time
from uuid import uuid4
from urllib.request import urlopen

SUITE = Path(__file__).resolve().parent
REPO = SUITE.parents[1]
RUN_ID = uuid4().hex[:10]
ROOT = REPO / "runs" / f"lifecycle-compose-{RUN_ID}"
ROOT.mkdir(parents=True)
PREFIX = f"scout-cycle-{RUN_ID}"
print(f"Evidence: {ROOT}", flush=True)
PROJECTS = [PREFIX + "-a", PREFIX + "-b"]
RESULTS = []
LOG = ROOT / "compose.log"


def command(*args, ok=True, options=None):
    env = {
        key: value
        for key, value in os.environ.items()
        if key
        not in {
            "COMPOSE_PROFILES",
            "COMPOSE_REMOVE_ORPHANS",
            "PROBE_PORT",
            "PROBE_UNHEALTHY",
        }
    }
    env.update(options or {})
    run = subprocess.run(args, capture_output=True, text=True, timeout=28, env=env)
    with LOG.open("a") as log:
        log.write(
            f"{' '.join(args)} [exit {run.returncode}]\n{run.stdout}{run.stderr}\n"
        )
    if ok:
        run.check_returncode()
    return run


def compose(project, *args, **kwargs):
    return command(
        "docker",
        "compose",
        "-p",
        project,
        "-f",
        str(SUITE / "compose.yaml"),
        *args,
        **kwargs,
    )


def ids(project, resource, *args):
    return command(
        "docker",
        *resource,
        *args,
        *(["--no-trunc"] if resource == ("ps",) else []),
        "--filter",
        f"label=com.docker.compose.project={project}",
    ).stdout.split()


def up(project, *services, options=None, ok=True):
    return compose(
        project,
        "up",
        "-d",
        "--pull",
        "never",
        "--wait",
        "--wait-timeout",
        "13",
        *services,
        options=options,
        ok=ok,
    )


def down(project, *, purge=False):
    compose(
        project,
        "--profile",
        "optional",
        "down",
        "--remove-orphans",
        *(["--volumes"] if purge else []),
    )
    assert not ids(project, ("ps",), "-aq")
    assert not ids(project, ("network", "ls"), "-q")
    volumes = ids(project, ("volume", "ls"), "-q")
    if purge:
        assert not volumes


def http(project):
    target = compose(project, "port", "api", "8080").stdout.strip()
    with urlopen("http://" + target, timeout=2) as response:
        return target, response.read().decode()


def write(project, value):
    compose(
        project,
        "exec",
        "-T",
        "api",
        "sh",
        "-ec",
        'printf "%s" "$1" > /data/index.html',
        "sh",
        value,
    )


def row(name, fn):
    start = time.monotonic()
    try:
        detail = fn()
        result = dict(scenario=name, passed=True, detail=detail)
    except Exception as exc:
        result = dict(scenario=name, passed=False, error=repr(exc))
        with LOG.open("a") as log:
            traceback.print_exc(file=log)
    result["seconds"] = round(time.monotonic() - start, 3)
    RESULTS.append(result)
    print(json.dumps(result), flush=True)


def repeat():
    assert http(a)[1] == "initial"
    write(a, "a-receipt")
    observations = []
    for cycle in range(1, 11):
        old_api = compose(a, "ps", "-q", "api").stdout.strip()
        start = time.monotonic()
        down(a)
        down_s = time.monotonic() - start
        assert len(ids(a, ("volume", "ls"), "-q")) == 1
        start = time.monotonic()
        up(a)
        assert http(a)[1] == "a-receipt"
        new_api = compose(a, "ps", "-q", "api").stdout.strip()
        assert old_api and new_api and new_api != old_api
        observations.append(
            dict(
                cycle=cycle,
                down_s=round(down_s, 3),
                ready_s=round(time.monotonic() - start, 3),
            )
        )
    return observations


def optional():
    initial_api = compose(a, "ps", "-q", "api").stdout.strip()
    assert initial_api
    for _ in range(5):
        up(a, "worker")
        assert len(ids(a, ("ps",), "-q")) == 2 and http(a)[1] == "a-receipt"
        compose(a, "stop", "worker")
        assert len(ids(a, ("ps",), "-aq")) == 2 and len(ids(a, ("ps",), "-q")) == 1
        compose(a, "rm", "-f", "worker")
        assert ids(a, ("ps",), "-aq") == [initial_api] and http(a)[1] == "a-receipt"
    repeated = up(a, "api")
    assert repeated.returncode == 0 and ids(a, ("ps",), "-aq") == [initial_api]
    return dict(
        worker_cycles=5, core_id_stayed_the_same=True, second_up_idempotent=True
    )


def parallel():
    down(a)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for future in (pool.submit(up, a), pool.submit(up, b)):
            future.result()
    a_port, a_value = http(a)
    b_port, b_value = http(b)
    assert a_port != b_port and a_value == "a-receipt" and b_value == "initial"
    b_id = compose(b, "ps", "-q", "api").stdout.strip()
    write(b, "b-receipt")
    down(a)
    assert http(b) == (b_port, "b-receipt") and ids(b, ("ps",), "-aq") == [b_id]
    up(a)
    assert http(a)[1] == "a-receipt"
    return dict(parallel_starts=2, separate_ports=True, b_container_preserved=True)


def conflict():
    down(b)
    port, _ = http(a)
    result = up(b, options={"PROBE_PORT": port.split(":")[1]}, ok=False)
    assert result.returncode != 0 and (
        "address already in use" in result.stderr
        or "already allocated" in result.stderr
    )
    residual = ids(b, ("ps",), "-aq")
    assert len(residual) == 1 and len(ids(b, ("network", "ls"), "-q")) == 1
    assert http(a) == (port, "a-receipt")
    down(b)
    up(b)
    assert http(b)[1] == "b-receipt"
    return dict(
        rejected_exit=result.returncode,
        residual_containers=len(residual),
        original_service_healthy=True,
    )


def unhealthy():
    down(b)
    result = up(b, "worker", options={"PROBE_UNHEALTHY": "1"}, ok=False)
    assert result.returncode and "unhealthy" in result.stderr.lower()
    assert len(ids(b, ("ps",), "-q")) == 1
    assert (
        "worker"
        not in compose(b, "ps", "--status", "running", "--services").stdout.split()
    )
    residual = ids(b, ("ps",), "-aq")
    down(b)
    up(b, "worker")
    assert len(ids(b, ("ps",), "-q")) == 2 and http(b)[1] == "b-receipt"
    return dict(
        rejected_exit=result.returncode,
        residual_containers=len(residual),
        dependant_did_not_start=True,
    )


def killed():
    before = compose(a, "ps", "-q", "api").stdout.strip()
    compose(a, "kill", "api")
    assert ids(a, ("ps",), "-aq") == [before] and not ids(a, ("ps",), "-q")
    up(a)
    assert http(a)[1] == "a-receipt"
    return dict(service_started_again=True, state_preserved=True)


def start_fixture():
    up(a)
    assert http(a)[1] == "initial"
    return {"live_http": True}


def terminate(signum, frame):
    raise KeyboardInterrupt


def main():
    signal.signal(signal.SIGTERM, terminate)
    try:
        row("temporary HTTP fixture starts", start_fixture)
        if RESULTS[0]["passed"]:
            for label, scenario in (
                ("10 full stop/start cycles", repeat),
                ("optional worker toggled 5 times", optional),
                ("two stacks in parallel", parallel),
                ("host-port conflict and retry", conflict),
                ("unhealthy dependency and retry", unhealthy),
                ("abrupt container exit and retry", killed),
            ):
                row(label, scenario)
    finally:
        for project in PROJECTS:
            row(
                f"owned cleanup {project}",
                lambda project=project: down(project, purge=True),
            )
        (ROOT / "compose-results.json").write_text(json.dumps(RESULTS, indent=2) + "\n")
    return not all(result["passed"] for result in RESULTS)


a, b = PROJECTS
if __name__ == "__main__":
    raise SystemExit(main())
