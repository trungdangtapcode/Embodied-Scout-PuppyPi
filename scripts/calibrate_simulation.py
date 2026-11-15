"""Offline physical video measurement, paired comparison and bounded fitting.

No command in this program actuates a physical robot. Fitting uses an explicitly
selected simulator-runner executable with a versioned JSON input/output protocol.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from teach_and_find.calibration.measurement import measure_video
from teach_and_find.calibration.fitting import measured_trials, residuals, fit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    measure = sub.add_parser("measure")
    for flag in ("video", "camera", "plan", "output"):
        measure.add_argument("--" + flag, type=Path, required=True)
    compare = sub.add_parser("compare")
    compare.add_argument("--measurements", type=Path, required=True)
    compare.add_argument("--predictions", type=Path, required=True)
    compare.add_argument("--output", type=Path, required=True)
    compare.add_argument("--distance-tolerance-m", type=float, required=True)
    compare.add_argument("--yaw-tolerance-rad", type=float, required=True)
    fitting = sub.add_parser("fit")
    for flag in ("measurements", "spec", "runner", "output-dir"):
        fitting.add_argument("--" + flag, type=Path, required=True)
    fitting.add_argument("--max-runs", type=int, required=True)
    args = parser.parse_args()
    if args.command == "measure":
        result = measure_video(args.video, args.camera, json.loads(args.plan.read_text()), args.output)
        print(json.dumps({"trials": [(r["trial"]["id"], r["status"]) for r in result["trials"]]}))
        return
    data = json.loads(args.measurements.read_text())
    rows = measured_trials(data)
    if args.command == "compare":
        import numpy as np
        if args.distance_tolerance_m <= 0 or args.yaw_tolerance_rad <= 0:
            parser.error("Tolerances must be strictly positive and specified before evaluation")
        scales = {"forward_m": args.distance_tolerance_m, "left_m": args.distance_tolerance_m,
                  "yaw_rad": args.yaw_tolerance_rad}
        values = residuals(rows, json.loads(args.predictions.read_text())["predictions"], scales)
        args.output.write_text(json.dumps({"all_within_declared_tolerances": bool(np.all(abs(values) <= 1)),
            "normalized_errors": values.tolist(), "scales": scales,
            "scope": "paired observed endpoints; no independent servo/contact identification"}, indent=2))
        return
    spec = json.loads(args.spec.read_text())
    args.output_dir.mkdir(parents=True, exist_ok=False)
    runner = args.runner.resolve()
    runner_hash = hashlib.sha256(runner.read_bytes()).hexdigest()
    count = 0

    def run(parameters, trials):
        nonlocal count
        count += 1
        directory = args.output_dir / str(count)
        directory.mkdir()
        request = directory / "request.json"
        response = directory / "response.json"
        request.write_text(json.dumps({"schema_version": 1, "parameters": parameters, "trials": trials}, indent=2))
        if hashlib.sha256(runner.read_bytes()).hexdigest() != runner_hash:
            raise RuntimeError("Simulator runner changed during fit")
        with (directory / "execution.log").open("wb") as log:
            process = subprocess.Popen([str(runner), str(request.resolve()), str(response.resolve())],
                           stdout=log, stderr=subprocess.STDOUT,
                           env={**os.environ, "CUDA_VISIBLE_DEVICES": "-1"})
            try:
                code = process.wait(timeout=spec["runner_timeout_s"])
                if code:
                    raise RuntimeError("Simulator execution failed: exit " + str(code))
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=30)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)
        output = json.loads(response.read_text())
        if output.get("schema_version") != 1 or output.get("parameters") != parameters:
            raise ValueError("Simulator runner response does not bind candidate parameters")
        return output["predictions"], {"runner_sha256": runner_hash,
            "request_sha256": hashlib.sha256(request.read_bytes()).hexdigest(),
            "response_sha256": hashlib.sha256(response.read_bytes()).hexdigest(), "directory": str(directory)}

    answer = fit(data, spec["parameters"], run, spec["residual_scales"], args.max_runs)
    (args.output_dir / "fit.json").write_text(json.dumps(answer, indent=2) + "\n")


if __name__ == "__main__":
    main()
