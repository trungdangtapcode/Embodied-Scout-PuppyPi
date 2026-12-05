"""Reopen stored Mind Palace evidence in the current Scout console."""

import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import tempfile
import time
import urllib.request


def saved_answer(database):
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as connection:
        job = connection.execute(
            """
            SELECT id, payload_json, result_json FROM memory_jobs
            WHERE kind='question' AND status='succeeded'
            ORDER BY created_at DESC, id DESC LIMIT 1
            """
        ).fetchone()
        count = connection.execute("SELECT COUNT(*) FROM memory_jobs").fetchone()[0]
    if job is None:
        raise ValueError("The source run has no completed recorded question.")
    job_id, payload, result = job[0], json.loads(job[1]), json.loads(job[2])
    images = [entry for entry in result["evidence"] if entry["id"] in result["citations"]]
    if not images or not result.get("answer"):
        raise ValueError("The archived answer must have text and a stored citation.")
    return {
        "job_id": job_id,
        "question": payload["request"]["question"],
        "answer": result["answer"],
        "citations": images,
        "job_count": count,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    entrypoint = Path(__file__).resolve()
    root = entrypoint.parents[3]
    source = args.source_run / "state"
    output = args.output.resolve()
    port = int(os.getenv("PUPPYPI_STREAM_PORT", "18770"))
    address = f"http://127.0.0.1:{port}"
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            parser.error("Port occupied; no reuse.")
    expected = saved_answer(source / "assistant.sqlite3")
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="puppypi-evidence-readback-") as directory:
        temporary = Path(directory)
        shutil.copytree(source, temporary / "state")
        expected_file = temporary / "expected.json"
        expected_file.write_text(json.dumps(expected))
        env = dict(
            os.environ,
            PUPPYPI_STREAM_RUN=directory,
            PUPPYPI_MEMORY_ENABLED="1",
            PUPPYPI_TRACKING_ENABLED="0",
            PUPPYPI_VISION_ENABLED="0",
            PYTHONPATH=str(root),
        )
        env.pop("OPENAI_API_KEY", None)
        with (output / "host.log").open("w") as log:
            server = subprocess.Popen(
                [".venv-dev/bin/python", str(entrypoint.with_name("server.py"))],
                cwd=root, env=env, stdout=log, stderr=log,
            )
            try:
                for _ in range(100):
                    if server.poll() is not None:
                        raise RuntimeError("Readback app exited.")
                    try:
                        urllib.request.urlopen(address + "/api/health", timeout=1).close()
                        break
                    except OSError:
                        time.sleep(.1)
                else:
                    raise TimeoutError("Readback unavailable.")
                subprocess.run(
                    ["node", str(root / "tests/acceptance/memory/archived-answer.mjs"),
                     address, str(expected_file), str(output)],
                    cwd=root, env=env, check=True, timeout=110,
                )
                written = saved_answer(temporary / "state/assistant.sqlite3")
                if written != expected:
                    raise RuntimeError("The saved job changed during readback.")
                (output / "store-verification.json").write_text(json.dumps({
                    "reopened_job": written["job_id"],
                    "source_jobs": expected["job_count"],
                    "host_jobs_after_readback": written["job_count"],
                }, indent=2) + "\n")
            finally:
                if server.poll() is None:
                    server.terminate()
                    try:
                        server.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        server.kill()
                        server.wait()


if __name__ == "__main__":
    main()
