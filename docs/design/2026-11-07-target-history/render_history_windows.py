"""Authored original-source interpretation; no model inference or user images."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).resolve().parent
plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none",
                     "svg.hashsalt": "puppypi-target-history-2026-11-07"})
fig, ax = plt.subplots(figsize=(16, 8))
fig.patch.set_facecolor("#f6f8fa")
ax.set(xlim=(0, 16), ylim=(0, 8))
ax.axis("off")
ax.text(.45, 7.5, "31 history slots: two different original contracts", fontsize=22,
        color="#193142", weight="bold")
ax.text(.45, 7.06, "Illustration of inspected source. No model output, tracking result or latency measurement.",
        fontsize=11, color="#596b78")

panels = [
    (.45, "MiniCPM-RobotTrack", "Append current coarse BEFORE inference", "#245c83",
     ["[c0 repeated 31 times]", "[c0 repeated 30 times, c1]",
      "[c0 repeated 29 times, c1, c2]", "[c1, c2, ..., c31]"],
     "Startup padding repeats an observed feature; it is not 31 observations."),
    (8.45, "VLX-Go 1.0", "Past coarse only; append current AFTER success", "#a65c2b",
     ["[31 empty slots; all masked]", "[30 empty slots, c0]",
      "[29 empty slots, c0, c1]", "[c0, c1, ..., c30]"],
     "Empty slots contain zeros and have false history-validity flags."),
]
for x, title, subtitle, color, histories, note in panels:
    ax.text(x, 6.42, title, fontsize=16, color=color, weight="bold")
    ax.text(x, 6.00, subtitle, fontsize=10.5, color="#193142")
    ax.text(x, 5.50, "Source", fontsize=10, color="#596b78")
    ax.text(x+.78, 5.50, "Coarse slots supplied to this prediction", fontsize=10, color="#596b78")
    ax.text(x+6.45, 5.50, "Fine", fontsize=10, color="#596b78")
    for y, i, history in zip([4.88, 4.00, 3.12, 2.24], [0, 1, 2, 31], histories):
        ax.text(x, y, f"I{i}", fontsize=12, color="#193142", va="center")
        ax.add_patch(FancyBboxPatch((x+.72, y-.29), 5.48, .58,
                    boxstyle="round,pad=.035,rounding_size=.045", edgecolor=color,
                    facecolor="white", linewidth=1.2))
        ax.text(x+.85, y, history, fontsize=10.2, family="DejaVu Sans Mono",
                color="#193142", va="center")
        ax.text(x+6.45, y, f"f{i}", fontsize=12, color=color, va="center", weight="bold")
    ax.text(x, 1.58, note, fontsize=9.3, color="#596b78")

ax.text(.45, .97, "ci = 4 pooled visual vectors from source Ii. fi = 64 finer vectors from the SAME source Ii.",
        fontsize=11, color="#193142")
ax.text(.45, .58, "The model can predict from the first image. History slots do not mean frames waiting for their processing turn.",
        fontsize=11, color="#193142")
ax.text(.45, .16, "AUTHORED SOURCE SCHEMATIC  |  2026-11-07  |  PINNED RELEASES  |  NO PUPPYPI EXECUTION",
        fontsize=9, color="#596b78")
for ext in ("png", "svg"):
    path = OUT / f"history-windows.{ext}"
    fig.savefig(path, dpi=145, bbox_inches="tight", pad_inches=.16,
                metadata={"Date": None} if ext == "svg" else None)
    if ext == "svg":
        path.write_text("\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n")
plt.close(fig)
