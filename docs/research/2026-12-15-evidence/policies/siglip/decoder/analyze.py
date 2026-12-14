"""Summarize paired model runs without admitting more GPU work."""
import hashlib
import json
import math
from pathlib import Path
import torch

p = Path(__file__).resolve().parent
root = p.parents[1]
modes = ["original", "int8", "canonical"]
records = {m: json.loads((p / f"{m}-result.json").read_text()) for m in modes}
assert all(row["status"] == "PASS" for row in records.values())
features = {m: torch.load(p / f"{m}-input-tensors.pt", map_location="cpu", weights_only=True) for m in modes}
summary = {"queries": [], "features": {}, "route_parity": {}, "history": {}, "peak_allocated_gib": {}}
for index, baseline in enumerate(records["original"]["outputs"]):
    row = {"input": baseline["input"], "query": baseline["query"], "forward_m_s": {}}
    for mode in modes:
        actual = records[mode]["outputs"][index]
        assert actual["input"] == baseline["input"] and actual["query"] == baseline["query"]
        row["forward_m_s"][mode] = actual["prediction"]["base_velocity"][0]
        error = max(math.dist(a[:2], b[:2]) for a, b in zip(
            actual["prediction"]["waypoints"], baseline["prediction"]["waypoints"], strict=True))
        row[f"{mode}_max_xy_difference_cm"] = 100 * error
    summary["queries"].append(row)
for key in records["original"]["inputs"]:
    info = {}
    for mode in modes:
        rows = [r for r in records[mode]["outputs"] if r["input"] == key]
        info[mode] = {
            "unique_siglip_image_inputs": len({r["diagnostics"]["siglip_pixel_sha256"] for r in rows}),
            "unique_siglip_features": len({r["diagnostics"]["siglip_feature_sha256"] for r in rows}),
            "unique_query_tokens": len({str(r["diagnostics"]["text_ids"]) for r in rows}),
            "siglip_input_keys": rows[0]["diagnostics"]["siglip_input_keys"],
        }
        info[mode]["features_finite"] = all(r["diagnostics"]["siglip_feature_finite"] and r["diagnostics"]["fused_features_finite"] for r in rows)
    reference = features["original"][key]["fine_tokens"]
    for mode in ["int8", "canonical"]:
        other = features[mode][key]["fine_tokens"]
        for name, region in [("dino", slice(0, 384)), ("siglip", slice(384, None))]:
            a, b = reference[:, :, region].flatten(), other[:, :, region].flatten()
            info[f"{mode}_{name}_cosine"] = float(torch.nn.functional.cosine_similarity(a, b, dim=0))
            info[f"{mode}_{name}_max_abs"] = float((a-b).abs().max())
    summary["features"][key] = info
for mode, record in records.items():
    summary["peak_allocated_gib"][mode] = record["allocator_peak_bytes"] / 1024**3
    summary["history"][mode] = [row["prediction"]["base_velocity"][0] for row in record["original_history_replay"]]
    if mode != "canonical":
        summary["route_parity"][mode] = {
            "original_route_max_abs": record["original_route_comparison"]["max_abs_waypoint_difference"],
            "model_card_max_abs": record["model_card_paired_max_abs_difference"],
        }
(p / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary,indent=2))
