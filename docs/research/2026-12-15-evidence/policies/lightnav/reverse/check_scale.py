"""Re-decode archived action tokens with the original, verified CPU decoder."""
import hashlib
import json
from pathlib import Path

import numpy as np

from lightnav.agent import decode_prediction, resolve_action_tokenizer
from lightnav.embodiment import checkpoint_default, embodiment_prior
from lightnav.serving.protocol import prediction_payload
from lightnav.traj_vocab import compose_to_abs, diff_from_abs, load_rvq_bundle

ROOT = Path("runs/lightnav05-reverse-audit")
ASSETS = ROOT / "decoder-assets"
EVIDENCE = Path("docs/research/2026-12-08-lightnav05-reverse-audit/evidence.json")
TASK_KEYS = {"vlnce": "vlnce", "tracking": "trackvla"}

def normalized_steps(bundle, codes):
    codewords = [codebook[index] for codebook, index in zip(bundle.codebooks, codes, strict=True)]
    return (sum(codewords) / bundle.jacobian_weights).reshape(bundle.horizon, 3).astype(np.float64)

def checked_prior(config, bundle, task):
    configured = config["tasks"][TASK_KEYS[task]]["embodiment"]
    return embodiment_prior(checkpoint_default(configured, bundle.manifest))

def examples(records):
    ids = (("original", 1), ("original", 64), ("back-up", 1), ("forward-control", 1))
    return [next(row for row in records if (row["id"], row["frames"]) == key and row["task"] == "vlnce")
            for key in ids]

def main():
    evidence = json.loads(EVIDENCE.read_text())
    config = json.loads((ASSETS / "eval_config.json").read_text())
    bundles = {task: load_rvq_bundle(resolve_action_tokenizer(ASSETS, task=task), horizon=10)
               for task in TASK_KEYS}
    assert all(bundle.representation == "prior_se2_diff" for bundle in bundles.values())
    priors = {task: checked_prior(config, bundle, task) for task, bundle in bundles.items()}
    records = []
    for row in evidence["predictions"]:
        task = row["task"]
        bundle = bundles[task]
        prior = priors[task]
        assert prior == embodiment_prior(row["embodiment"])
        dt = bundle.prior["dt_s"]
        assert dt == row["output"]["waypoint_dt_s"]
        scale = np.array([prior[0], prior[0], prior[1]]) * dt
        axis_bins = config["common"]["posxy_axis_bins"]
        prediction = decode_prediction(row["output"]["raw_text"], bundle, prior, posxy_axis_bins=axis_bins)
        assert prediction.codes == row["codes"]
        features = normalized_steps(bundle, prediction.codes)
        physical = features * scale
        np.testing.assert_array_equal(compose_to_abs(physical), row["codebook_waypoints_before_stop_handling"])
        payload = prediction_payload(prediction, seq=1, step=row["frames"],
                                     frame_size=tuple(row["output"]["pointing"]["frame_size"]), waypoint_dt_s=dt, axis_bins=axis_bins)
        for field in ("actions", "stop", "visible", "pointing", "raw_text"):
            assert payload[field] == row["output"][field], (row["id"], task, field)
        step_local = diff_from_abs(payload["actions"]["actions"])
        if not prediction.is_stop:
            np.testing.assert_allclose(step_local, physical, rtol=0, atol=3e-7)
        records.append({
            "task": task, "id": row["id"], "frames": row["frames"], "codes": row["codes"],
            "stop": prediction.is_stop, "normalized_longitudinal": features[:, 0].tolist(),
            "longitudinal_m_each_step": step_local[:, 0].tolist(),
            "final_waypoint": prediction.waypoints[-1].tolist(),
        })

    reverse = [r for r in records if not r["id"].endswith("-control")]
    assert len(reverse) == 20
    assert all(v >= 0 for r in reverse for v in r["longitudinal_m_each_step"])
    print("CPU replay matches original GPU logs exactly for 32/32 predictions.")
    print("Priors and dt:", priors, {task: bundle.prior["dt_s"] for task, bundle in bundles.items()})
    for row in examples(records):
        print(row["id"], row["frames"], row["codes"], row["stop"], "fwd normalized first",
              row["normalized_longitudinal"][0], "first step m", row["longitudinal_m_each_step"][0],
              "last waypoint", row["final_waypoint"])

    task = "vlnce"
    bundle = bundles[task]
    prior = priors[task]
    v_scale = prior[0] * bundle.prior["dt_s"]
    codes = next(row["codes"] for row in evidence["decoder_only"] if row["task"] == task)
    features = normalized_steps(bundle, codes)
    text = "".join(f"<act_l{level}_{index}>" for level, index in enumerate(codes))
    diagnostic = decode_prediction(text, bundle, prior, pointing_format="posxy")
    prior_record = next(row for row in evidence["decoder_only"] if row["task"] == task)
    np.testing.assert_array_equal(diagnostic.waypoints, prior_record["waypoints"])
    step = float(diff_from_abs(diagnostic.waypoints)[0, 0])
    print("NEGATIVE-CONTROL", codes, "normalized dx0", float(features[0, 0]), "scale", v_scale,
          "physical dx0 m", step, "endpoint x m", float(diagnostic.waypoints[-1, 0]))
    summary = {
        "source_evidence_sha256": hashlib.sha256(EVIDENCE.read_bytes()).hexdigest(),
        "decoder_assets": json.loads((ASSETS / "receipt.json").read_text()),
        "priors": priors,
        "predictions_exactly_reproduced": len(records),
        "reverse_predictions": len(reverse),
        "reverse_predictions_with_negative_longitudinal_step": 0,
        "negative_control": {
            "source": "decoder-only diagnostic tuple",
            "codes": codes, "normalized_dx0": float(features[0, 0]), "scale_m": v_scale,
            "physical_dx0_m": step, "endpoint_x_m": float(diagnostic.waypoints[-1, 0]),
        },
        "records": records,
    }
    (ROOT / "scale-check.json").write_text(json.dumps(summary, indent=2) + "\n")

if __name__ == "__main__":
    main()
