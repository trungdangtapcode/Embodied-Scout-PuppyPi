"""Plot original outputs in robot coordinates beside the common input JPEG."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
from PIL import Image

run = Path(__file__).resolve().parent
root = run.parents[1]
result = json.loads((run / "result.json").read_text())
report = root / "docs/research/2026-11-11-waypoint-query-check"
fig, (camera, plot) = plt.subplots(1, 2, figsize=(11, 4), layout="constrained",
                                  gridspec_kw={"width_ratios": [1, 1.2]})
camera.imshow(Image.open(root / result["input_path"]))
camera.set_title("Same Gazebo camera frame for every query", loc="left", fontsize=11)
camera.set_axis_off()
styles = [
    ("Target person (absent)", "#444444", ":", "x"),
    ("Cube (unspecified)", "#735294", "--", "D"),
    ("Blue cube", "#0069b1", "-", "o"),
    ("Orange cube", "#c04b04", "-.", "s"),
]
for output, (label, color, line, marker) in zip(result["outputs"][:4], styles, strict=True):
    x, y, _ = zip(*output["waypoints"], strict=True)
    plot.plot([v * 100 for v in x], [v * 100 for v in y], label=label,
              color=color, linestyle=line, marker=marker, markersize=4, linewidth=1.6)
plot.set_title("MiniCPM predicted waypoints (CPU)", loc="left", fontsize=11)
plot.set(xlabel="Forward (cm)", ylabel="Left (cm)", xlim=(-1, 33), ylim=(-1, 7))
plot.grid(alpha=0.25)
plot.legend(loc="upper left", frameon=False, fontsize=8)
plot.text(0.99, 0.02, "Robot-local coordinates, separate from image pixels",
          transform=plot.transAxes, ha="right", fontsize=8, color="#4d4d4d")
fig.savefig(report / "same-frame-query-paths.png", dpi=170)
