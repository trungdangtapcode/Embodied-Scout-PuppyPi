"""Compare genuine original VLX-Go outputs to retained original MiniCPM probes."""
import hashlib
import json
from pathlib import Path
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
DOC = ROOT / "docs/research/2026-11-12-vlx-go-trial"
DOC.mkdir(parents=True, exist_ok=True)
baseline = json.loads((ROOT / "runs/2026-11-12-absent-object-probe/result.json").read_text())
runs = {name: json.loads((OUT / name / "result.json").read_text()) for name in ["cpu", "cuda", "cpu-http", "cuda-http"]}
summary = {"overall_follow_acceptance": "OPEN / FAIL", "model_forwards": 84,
           "full_harness_status": "Both initial full harnesses failed only after 40 successful direct calls at HTTP module forward-reference resolution; preserved unchanged.",
           "http_harness_repair": "Register the dynamically imported original server in sys.modules before exec_module; no upstream modification.",
           "results": {}}
for mode in ["cpu", "cuda"]:
    run, http = runs[mode], runs[mode + "-http"]
    assert run["status"] == "FAIL" and run["error_type"] == "PydanticUserError"
    assert http["status"] == "PASS" and http["original_http_asgi"]["max_abs_trajectory_difference"] == 0
    assert len(run["outputs"]) == 40
    for item in [run, http]:
        assert all(all(t["exact_after_dtype_cast"] and t["finite"] for t in audit["tensors"])
                   and not audit["training_modules"] for audit in item["weight_audit"].values())
    rows = [row for row in run["outputs"] if row["phase"] == "paired_matrix"]
    assert len(rows) == 30
    counts = {"plain_absent": [0, 0], "conditional_absent": [0, 0], "text_stop": [0, 0]}
    for row, old in zip(rows, baseline["outputs"]):
        assert (row["input"], row["query"]) == (old["input"], old["query"])
        assert row["model_input"]["valid_history_slots"] == 0
        assert row["model_input"]["actual_decoded_text"].strip() == row["query"]
        group = None
        if old["target_present"] is False:
            if old["query_label"] in ["person", "apple", "dog"]: group = "plain_absent"
            elif old["query_label"].startswith("conditional"): group = "conditional_absent"
        if old["query_label"] == "stop": group = "text_stop"
        if group:
            counts[group][0] += int(any(v != 0 for v in row["prediction"]["action"]))
            counts[group][1] += 1
    differences = []
    for repeat in [row for row in run["outputs"] if row["phase"] == "repeat"]:
        first = next(row for row in rows if (row["input"], row["query"]) == (repeat["input"], repeat["query"]))
        differences.append(float(np.max(np.abs(np.array(first["prediction"]["waypoints"]) - np.array(repeat["prediction"]["waypoints"])))))
    ordered = [row for row in run["outputs"] if row["phase"] == "ordered_history"]
    assert [row["model_input"]["valid_history_slots"] for row in ordered] == list(range(6))
    assert http["outputs"][0]["prediction"]["waypoints"] == rows[0]["prediction"]["waypoints"]
    summary["results"][mode] = {"nonzero_command_counts": counts,
                               "repeat_max_absolute_waypoint_difference": max(differences),
                               "warm_snapshot_median_compute_ms": statistics.median(row["prediction"]["compute_ms"] for row in rows[1:]),
                               "original_asgi_parity_max_difference": http["original_http_asgi"]["max_abs_trajectory_difference"],
                               "initial_full_harness_status": run["status"], "repaired_http_harness_status": http["status"]}

fig, axes = plt.subplots(1, 2, figsize=(15, 5.5), constrained_layout=True)
for ax, model, rows in [(axes[0], "MiniCPM original / CUDA", baseline["outputs"]),
                         (axes[1], "VLX-Go original / CUDA", [row for row in runs["cuda"]["outputs"] if row["phase"] == "paired_matrix"])]:
    matrix = np.zeros((6, 5))
    for i, row in enumerate(rows):
        matrix[i % 6, i // 6] = row["prediction"]["base_velocity"][0] if "base_velocity" in row["prediction"] else row["prediction"]["action"][0]
    heat = ax.imshow(matrix, cmap="RdBu_r", vmin=-.9, vmax=.9, aspect="auto")
    ax.set_title(model); ax.set_xticks(range(5), ["Room", "Gray fixture", "Apple photo", "Dog photo", "Person example"], rotation=25, ha="right")
    ax.set_yticks(range(6), ["Follow person", "Follow apple", "Follow dog", "Apple, else stop", "Dog, else stop", "Stop text"])
    for y in range(6):
        for x in range(5):ax.text(x,y,f"{matrix[y,x]:+.3f}",ha="center",va="center",fontsize=9)
fig.colorbar(heat, ax=axes, label="Proposed forward velocity (m/s)", shrink=.8)
fig.suptitle("Paired diagnostic inputs: both original policies propose motion without a visible requested target\nOpen-loop snapshots, not official tracking benchmarks; no commands executed", fontsize=12)
fig.savefig(DOC / "paired-models.png", dpi=150);plt.close(fig)
(OUT / "summary.json").write_text(json.dumps(summary,indent=2)+"\n")
paths = [*OUT.glob("*.py"), OUT / "summary.json"]
for name in runs: paths.extend([OUT/name/"result.json", OUT/name/"source-receipts.json"])
(OUT / "artifact-hashes.json").write_text(json.dumps({str(p.relative_to(OUT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},indent=2)+"\n")
print(json.dumps(summary,indent=2))
