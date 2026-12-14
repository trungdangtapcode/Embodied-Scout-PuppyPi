"""Plot a real negative endpoint and the positive local steps behind it."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

root = Path("runs/lightnav05-wire-audit")
out = Path("docs/research/2026-12-08-lightnav05-wire-audit")
evidence = json.loads((root / "consumer-results.json").read_text())
case = next(r for r in evidence["parsed_responses"] if
            (r["task"], r["source"], r["case"], r["frame_count"]) == ("vlnce", "person", "clearance", 1))
waypoints = np.array(case["response"]["data"]["actions"]["actions"])
path = np.vstack((np.zeros(3), waypoints))
deltas = np.array(case["body_step_longitudinal_m"])
assert path[-1, 0] < 0 and min(deltas) > 0
color = "#086d64"
fig, (ax, steps) = plt.subplots(1, 2, figsize=(10.8, 4.7), layout="constrained")
fig.suptitle("A negative endpoint can come from forward steps while turning", weight="bold", fontsize=15)
ax.axvline(0, color=".65", linestyle="--", lw=1)
ax.plot(path[:, 0] * 100, path[:, 1] * 100, "o-", color=color, markersize=4, lw=1.8)
selected = [0, 3, 5, 8, 10]
x, y, yaw = path[selected].T
ax.quiver(x * 100, y * 100, 12 * np.cos(yaw), 12 * np.sin(yaw),
          color="#c15e31", angles="xy", scale_units="xy", scale=1, width=.012)
ax.annotate("Start", (0, 0), (-12, -7), fontsize=10)
ax.annotate("End: x = −4.65 cm", (path[-1, 0]*100, path[-1, 1]*100),
            (5, 84), arrowprops={"arrowstyle": "-", "color": ".55"}, fontsize=10)
ax.set(title="Model trajectory and heading arrows",
       xlabel="Forward axis at capture (cm)", ylabel="Leftward axis at capture (cm)",
       xlim=(-16, 30), ylim=(-10, 101), aspect="equal")
ax.grid(alpha=.15)
steps.bar(np.arange(1, 11), deltas * 100, color=color)
steps.axhline(0, color=".3", lw=1)
steps.set(title="Actual longitudinal component of each step",
          xlabel="Waypoint step (0.1 s per step)", ylabel="Forward in robot's current heading (cm)",
          xticks=np.arange(1, 11))
steps.grid(alpha=.15, axis="y")
fig.savefig(out / "negative-endpoint.png", dpi=145)
