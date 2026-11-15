"""Bounded SciPy fitting against an injected, evidence-producing simulator runner.

The runner must return actual simulation trial records. The optimizer never uses
validation trials in its residuals, never alters a live profile and never treats
nominal commanded distances as physical measurements.
"""

import math
import numpy as np


FIELDS = ("forward_m", "left_m", "yaw_rad")


def measured_trials(dataset):
    if dataset["source"] != "recorded_video_opencv_tag36h11_ippe_square":
        raise ValueError("Physical fitting requires measured video evidence")
    rows = dataset["trials"]
    ids = [r["trial"]["id"] for r in rows]
    if not ids or len(ids) != len(set(ids)) or any(r["status"] != "MEASURED" for r in rows):
        raise ValueError("Duplicate, empty or failed physical trial measurements")
    if set(r["trial"]["split"] for r in rows) != {"fit", "validation"}:
        raise ValueError("Both disjoint fit and validation trials are required")
    return rows


def residuals(rows, predictions, scales):
    if set(predictions) != {r["trial"]["id"] for r in rows}:
        raise ValueError("Simulator must return exactly the requested trial identities")
    values = []
    for row in rows:
        predicted = predictions[row["trial"]["id"]]
        if predicted["source"] != "actual_gazebo_model_states":
            raise ValueError("Predictions require actual Gazebo execution evidence")
        if predicted["trial"] != row["trial"]:
            raise ValueError("Simulation and physical command schedules differ")
        for phase in ("held", "settled"):
            for key in FIELDS:
                delta = predicted[phase][key] - row[phase][key]
                if key == "yaw_rad":
                    delta = math.atan2(math.sin(delta), math.cos(delta))
                values.append(delta / scales[key])
    if not np.isfinite(values).all():
        raise ValueError("Nonfinite simulation or physical measurement")
    return np.asarray(values)


def fit(dataset, parameters, runner, scales, max_runs):
    from scipy.optimize import least_squares

    if dataset.get("evidence_environment") != "physical_video":
        raise ValueError("Physical fitting cannot use a synthetic or unclassified video")
    rows = measured_trials(dataset)
    train = [r for r in rows if r["trial"]["split"] == "fit"]
    validation = [r for r in rows if r["trial"]["split"] == "validation"]
    names = list(parameters)
    if not names or not 2 <= max_runs <= 200 or any(not math.isfinite(v) or v <= 0 for v in scales.values()):
        raise ValueError("Explicit finite calibration budget and residual scales required")
    cache = {}
    evidence = []

    def evaluate(values):
        key = tuple(float(v) for v in values)
        if key not in cache:
            if len(evidence) >= max_runs - 1:
                raise RuntimeError("CALIBRATION_RUN_BUDGET_EXCEEDED; no partial fit accepted")
            prediction, receipt = runner(dict(zip(names, key)), [r["trial"] for r in train])
            cache[key] = residuals(train, prediction, scales)
            evidence.append(receipt)
        return cache[key]

    answer = least_squares(evaluate, [parameters[k]["initial"] for k in names],
                           bounds=([parameters[k]["low"] for k in names],
                                   [parameters[k]["high"] for k in names]),
                           diff_step=.1, max_nfev=max_runs - 1)
    if not answer.success:
        raise RuntimeError("CALIBRATION_OPTIMIZER_FAILED: " + answer.message)
    chosen = dict(zip(names, map(float, answer.x)))
    prediction, receipt = runner(chosen, [r["trial"] for r in validation])
    heldout = residuals(validation, prediction, scales)
    singular = np.linalg.svd(answer.jac, compute_uv=False)
    return {"schema_version": 1, "candidate_parameters": chosen,
            "numerical_jacobian_rank": int(np.linalg.matrix_rank(answer.jac)),
            "numerical_jacobian_singular_values": singular.tolist(),
            "identifiability": "UNVERIFIED; numerical Jacobian is not physical identification evidence",
            "method": "original scipy.optimize.least_squares; bounded simulator evaluation",
            "fit_trial_ids": [r["trial"]["id"] for r in train],
            "validation_trial_ids": [r["trial"]["id"] for r in validation],
            "fit_normalized_rmse": float(np.sqrt(np.mean(answer.fun ** 2))),
            "validation_normalized_rmse": float(np.sqrt(np.mean(heldout ** 2))),
            "run_receipts": [*evidence, receipt],
            "acceptance": "UNVERIFIED; fit completion is not a physical-fidelity certificate",
            "deployment": "NOT_APPLIED"}
