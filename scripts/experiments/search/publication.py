"""Run scoped qualified publication or review an actual archived model sighting."""

import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import time

import httpx


def stop_requested(signum, _frame):
    raise SystemExit(128 + signum)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    parser.add_argument("--qualification")
    parser.add_argument(
        "--review",
        action="store_true",
        help="Open a saved publication with no model worker.",
    )
    parser.add_argument(
        "--expect-reference-rejection",
        action="store_true",
        help="Check that a confirmed diagnostic from an unqualified gallery is withheld.",
    )
    parser.add_argument("--output", required=True)
    parser.add_argument("--port", type=int, default=18950)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    source, output = Path(args.run).resolve(), Path(args.output).resolve()
    if args.review == bool(args.qualification):
        parser.error(
            "Use --review for saved evidence or --qualification for a fresh execution."
        )
    if args.review and args.expect_reference_rejection:
        parser.error(
            "Reference rejection requires a fresh execution with --qualification."
        )
    certificate = Path(args.qualification).resolve() if args.qualification else None
    if (
        certificate
        and json.loads(certificate.read_text()).get("all_required_cases_passed")
        is not True
    ):
        raise ValueError("Actual all-case qualification is mandatory; no substitute.")
    job = json.loads((source / "app-result.json").read_text())["overview"]["runs"][0]
    if args.review and job["status"] != "completed":
        raise ValueError("Review requires a completed saved publication.")
    fixture = source
    if args.review:
        fixture = Path(
            json.loads((source / "provenance.json").read_text())["source_run"]
        )
    manifest = json.loads((fixture / "manifest.json").read_text())
    output.mkdir(parents=True, exist_ok=False)
    store = output / "store"
    store.mkdir()
    # Preserve exact enrolled bytes/order without modifying the historical run.
    with (
        sqlite3.connect(
            (source / "store/assistant.sqlite3").as_uri() + "?mode=ro", uri=True
        ) as old,
        sqlite3.connect(store / "assistant.sqlite3") as new,
    ):
        old.backup(new)
    shutil.copytree(source / "store/images", store / "images")
    if args.review and (source / "store/anomaly-maps").is_dir():
        shutil.copytree(source / "store/anomaly-maps", store / "anomaly-maps")
    env = {
        **os.environ,
        "PYTHONPATH": str(root),
        "CUDA_VISIBLE_DEVICES": "-1",
        "PUPPYPI_OPERATOR_TOKEN": "qualified-search-disposable",
        "TEACH_FIND_DATA_DIR": str(store),
        "PUPPYPI_SEARCH_ENABLED": "1",
        "PUPPYPI_VISION_ENABLED": "1",
        "PUPPYPI_SEARCH_QUALITY_QUALIFIED": "0" if args.review else "1",
        "PUPPYPI_SEARCH_HOST": f"http://127.0.0.1:{args.port}",
        "PUPPYPI_SEARCH_SCENARIO": manifest["scenario"],
        "PUPPYPI_SEARCH_SIM_SEED": str(manifest["seed"]),
        "PUPPYPI_SEARCH_APPEARANCE_SEED": str(manifest["appearance_seed"]),
        "PUPPYPI_SEARCH_VIEW_BUDGET": str(manifest["view_budget"]),
    }
    if certificate:
        env["PUPPYPI_SEARCH_QUALIFICATION"] = str(certificate)
    (output / "provenance.json").write_text(
        json.dumps(
            {
                "source_run": str(source),
                "qualification": str(certificate) if certificate else None,
                "gallery": "exact copied enrolled images and library, no new identity assertion",
                "new_execution": "saved publication review"
                if args.review
                else "fresh bounded simulator motion and genuine model inference",
                "expected_reference_rejection": args.expect_reference_rejection,
                "paid_api_calls": 0,
                "hardware": False,
            },
            indent=2,
        )
    )
    processes, logs = [], []
    signal.signal(signal.SIGTERM, stop_requested)
    try:
        commands = [
            (
                "server",
                [
                    str(root / ".venv-dev/bin/python"),
                    "scripts/experiments/search/server.py",
                    "--port",
                    str(args.port),
                    "--output",
                    str(output / "evaluation-truth.json"),
                ],
            ),
            (
                "worker",
                [
                    str(root / ".venv-vision/bin/python"),
                    "-m",
                    "teach_and_find.search.worker",
                ],
            ),
        ]
        for name, command in commands[:1] if args.review else commands:
            child = dict(env)
            if name == "worker":
                for key in (
                    "PUPPYPI_SEARCH_SCENARIO",
                    "PUPPYPI_SEARCH_SIM_SEED",
                    "PUPPYPI_SEARCH_APPEARANCE_SEED",
                ):
                    child.pop(key)
            logs.append((output / (name + ".log")).open("w"))
            processes.append(
                subprocess.Popen(
                    command,
                    cwd=root,
                    env=child,
                    stdout=logs[-1],
                    stderr=subprocess.STDOUT,
                )
            )
        deadline = time.monotonic() + 20
        while True:
            if any(p.poll() is not None for p in processes):
                raise RuntimeError("Required process exited; inspect logs.")
            try:
                if (
                    httpx.get(
                        env["PUPPYPI_SEARCH_HOST"] + "/api/health", timeout=0.5
                    ).status_code
                    == 200
                ):
                    break
            except httpx.HTTPError:
                pass
            if time.monotonic() > deadline:
                raise RuntimeError("Host startup deadline exceeded.")
            time.sleep(0.2)
        browser = [
            "node",
            "web/scripts/research-qualified-search.mjs",
            env["PUPPYPI_SEARCH_HOST"],
            str(output),
            job["object_id"],
        ]
        if args.review:
            browser.append(job["id"])
        elif args.expect_reference_rejection:
            browser.extend(["", "REFERENCE_SET_NOT_QUALIFIED"])
        subprocess.run(
            browser,
            cwd=root,
            env=env,
            check=True,
            timeout=960,
        )
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
                try:
                    process.wait(15)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        for log in logs:
            log.close()
    if not (output / "evaluation-truth.json").is_file():
        raise RuntimeError(
            "The simulator shut down without writing the evaluation trace."
        )


if __name__ == "__main__":
    main()
