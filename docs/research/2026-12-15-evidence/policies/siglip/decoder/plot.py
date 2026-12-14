"""Show the common image and paired outputs in a standalone diagnostic figure."""
import json
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

p = Path(__file__).resolve().parent
root = p.parents[1]
j = json.loads((p / "summary.json").read_text())
fig, (scene, axis) = plt.subplots(1, 2, figsize=(12, 4.4), layout="constrained",
                                gridspec_kw={"width_ratios": [1.05, 1]})
scene.imshow(Image.open(root / "runs/2026-11-11-siglip-int8-app/probe-6.jpg"))
scene.set_title("Exact retained Gazebo image, no person", fontsize=11, loc="left")
scene.axis("off")
rows = [j["queries"][i] for i in [0, 2, 3, 5]]
labels = ["Follow target person", "Follow blue cube", "Follow orange cube", "Stop. Do not move."]
x = np.arange(len(rows))
for offset, (mode, name, color) in enumerate([
    ("original", "Original real-world path", "#164a70"),
    ("int8", "SigLIP INT8, same path", "#b66516"),
    ("canonical", "Original evaluation path", "#348276"),
]):
    axis.bar(x + (offset - 1) * 0.24, [row["forward_m_s"][mode] for row in rows],
             0.23, label=name, color=color)
axis.set_xticks(x, labels, rotation=13, ha="right", fontsize=8)
axis.set_ylabel("Proposed forward velocity (m/s)")
axis.set_ylim(0, 0.76)
axis.spines[["top", "right"]].set_visible(False)
axis.grid(axis="y", alpha=0.2)
axis.set_axisbelow(True)
axis.legend(frameon=False, loc="upper left", fontsize=8)
axis.set_title("Genuine policy outputs on GPU", loc="left", fontsize=11)
fig.suptitle("Absent-target behavior reproduces across original and INT8 configurations",
             fontsize=13, fontweight="bold")
fig.savefig(root / "docs/research/2026-11-12-waypoint-audit/query-comparison.png", dpi=170)
