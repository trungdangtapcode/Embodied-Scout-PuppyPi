"""Interrupt a hosted publication test while its real inference is running."""

import argparse
import json
import os
from pathlib import Path
import signal
import socket
import sqlite3
import subprocess
import sys
import time


def processes():
    rows = subprocess.check_output(
        ["ps", "-eo", "pid=,ppid=,stat=,comm="], text=True
    ).splitlines()
    return {
        int(pid): (int(parent), state, name)
        for pid, parent, state, name in (row.split(maxsplit=3) for row in rows)
    }


def descendants(table, launcher):
    owned = {launcher}
    while True:
        children = {pid for pid, (parent, _, _) in table.items() if parent in owned}
        if children <= owned:
            return {pid: table[pid] for pid in owned if pid in table}
        owned.update(children)


def latest_search(database):
    if not database.is_file():
        return None
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as conn:
        return conn.execute(
            """SELECT id, status, (SELECT count(*) FROM search_events
               WHERE search_id = searches.id AND kind = 'frame_inferred')
               AS inferences, (SELECT count(*) FROM model_sightings
               WHERE search_id = searches.id) AS sightings
               FROM searches ORDER BY created_at DESC LIMIT 1"""
        ).fetchone()


def port_open(port):
    with socket.socket() as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    parser.add_argument("--qualification", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if port_open(args.port):
        parser.error("Choose an unused test port.")
    output.mkdir(parents=True, exist_ok=False)
    publication = output / "publication"
    database = publication / "store/assistant.sqlite3"
    command = [
        sys.executable,
        "scripts/experiments/search/publication.py",
        "--run",
        args.run,
        "--qualification",
        args.qualification,
        "--output",
        str(publication),
        "--port",
        str(args.port),
    ]
    with (output / "launcher.log").open("w") as log:
        launcher = subprocess.Popen(
            command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
        )
        try:
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                if launcher.poll() is not None:
                    raise RuntimeError("Launcher exited before the interruption point.")
                job = latest_search(database)
                if job and job[1] == "running" and job[2] > 0:
                    break
                time.sleep(0.1)
            else:
                raise TimeoutError(
                    "No active search recorded its first actual inference."
                )
            owned = descendants(processes(), launcher.pid)
            launcher.send_signal(signal.SIGTERM)
            status = launcher.wait(30)
            deadline = time.monotonic() + 5
            while True:
                current = processes()
                surviving = {
                    pid: record
                    for pid, record in current.items()
                    if pid in owned
                    and record[2] == owned[pid][2]
                    and not record[1].startswith("Z")
                }
                if (
                    not surviving and not port_open(args.port)
                ) or time.monotonic() >= deadline:
                    break
                time.sleep(0.2)
            after = latest_search(database)
            simulator_trace = (publication / "evaluation-truth.json").is_file()
            result = {
                "job_at_signal": job,
                "job_after_exit": after,
                "launcher_exit": status,
                "owned_processes_at_signal": owned,
                "remaining_live_processes": surviving,
                "port_open": port_open(args.port),
                "simulator_trace_saved": simulator_trace,
            }
            (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
            if status != 143 or not simulator_trace or surviving or result["port_open"]:
                raise RuntimeError("Publication cleanup failed; inspect result.json.")
            if (
                after is None
                or after[0] != job[0]
                or after[1] not in {"failed", "cancelled"}
                or after[3]
            ):
                raise RuntimeError(
                    "The interrupted search did not terminate without publishing."
                )
        finally:
            if launcher.poll() is None:
                os.killpg(launcher.pid, signal.SIGKILL)
                launcher.wait()


if __name__ == "__main__":
    main()
