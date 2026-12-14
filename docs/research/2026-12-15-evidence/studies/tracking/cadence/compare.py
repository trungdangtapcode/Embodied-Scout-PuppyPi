"""Compare retained native browser runs against their real worker records."""

import json
from pathlib import Path
import sqlite3
import sys


def summarize(run):
    report = json.loads((run / "browser/result.json").read_text())
    acceptance = report["live_acceptance"]
    elapsed = acceptance["observed_live_s"]
    start = acceptance["live_start_unix_ms"]
    end = start + elapsed * 1000
    db_path = run / "store/assistant.sqlite3"
    with sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True) as conn:
        rows = conn.execute(
            "SELECT record_json FROM tracking_observations WHERE session_id = ?",
            (report["final"]["id"],),
        ).fetchall()
    observations = [json.loads(row[0]) for row in rows]
    live = [
        item for item in observations
        if item["stream_phase_at_claim"] == "live" and start < item["published_unix_ms"] <= end
    ]
    if len(live) != acceptance["model_attempts"]:
        raise ValueError(f"Worker attempt count differs from evidence for {run}")
    model_cpu_s = sum(item["step_process_cpu_s"] for item in live)
    return {
        "run": str(run.relative_to(Path.cwd())),
        "admission_hz": report["offer_hz"],
        "status": acceptance["status"],
        "elapsed_s": elapsed,
        "results": acceptance["processed_frames"],
        "results_fps": acceptance["processed_fps"],
        "painted_pairs": acceptance["painted_pairs"],
        "painted_fps": acceptance["painted_fps"],
        "paint_age_p95_ms": acceptance["paint_age_p95_ms"],
        "publication_interval_p95_ms": acceptance["publication_interval_p95_ms"],
        "model_wall_ms": acceptance["attempt_phase_times"]["inference_wall_ms"],
        "model_cpu_seconds": model_cpu_s,
        "model_cpu_seconds_per_live_second": model_cpu_s / elapsed,
        "window_admissions": acceptance["window_admissions"],
        "skipped_admissions": sum(acceptance["skipped_admissions_by_selected_source_timing"].values()),
        "peak_pending": report["final"]["stream"]["peak_live_pending"],
        "final_error": report["final"]["error_code"],
        "after_stop": report["after_stop"]["status"],
    }


print(json.dumps([summarize(Path(arg).resolve()) for arg in sys.argv[1:]], indent=2))
