"""Render hosted and replay timings from this run's retained records."""

import json
from pathlib import Path
from statistics import median

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter
import numpy as np

out = Path(__file__).resolve().parent
root = out.parents[1]
result = json.loads((root / "runs/acceptance-tracking-8vdyiQnQ/browser/result.json").read_text())
observations = [row for row in result["observations"] if row["stream_phase_at_claim"] != "seed"]
before = np.array([row["inference_started_unix_ms"] - row["capture_unix_ms"] for row in observations])
model = np.array([row["step_s"] * 1000 for row in observations])
after = np.array([row["published_unix_ms"] - row["inference_finished_unix_ms"] for row in observations])
labels = [("Handoff" if row["stream_phase_at_claim"] == "handoff" else "Live") +
          f" · frame {row['frame_id'].rsplit(':', 1)[-1]}" for row in observations]

fig, (host, replay) = plt.subplots(1, 2, figsize=(12.8, 5.1), width_ratios=[1.06, 1])
fig.patch.set_facecolor("#f8fafc")
for axis in (host, replay):
    axis.set_facecolor("#f8fafc")
    axis.spines[["top", "right", "left"]].set_visible(False)
    axis.grid(axis="x", color="#dbe4eb", linewidth=.8)
    axis.set_axisbelow(True)
    axis.tick_params(axis="y", length=0)

colors = ("#6488a2", "#006a61", "#d6a344")
rows = range(len(labels))
host.barh(rows, before, color=colors[0], label="Before inference")
host.barh(rows, model, left=before, color=colors[1], label="Original Cutie")
host.barh(rows, after, left=before + model, color=colors[2], label="Before publication")
host.set_yticks(list(rows), labels)
host.invert_yaxis()
host.set_xlabel("Milliseconds from frame capture")
host.set_title("Hosted Gazebo + Chromium", loc="left", fontweight="bold")
host.legend(frameon=False, ncols=3, fontsize=8, loc="lower left", bbox_to_anchor=(0, -0.34))

names = ("baseline-before", "channels-last", "baseline-after")
display = ("Baseline · before", "Channels-last", "Baseline · after")
for index, name in enumerate(names):
    run = json.loads((out / (name + ".json")).read_text())
    samples = [row["step_ms"] for clip in run["clips"].values() for batch in clip["replays"]
               for row in batch if row["phase"] == "live"]
    offsets = np.linspace(-.14, .14, len(samples))
    replay.scatter(samples, index + offsets, s=15, alpha=.65, color=colors[1 if index == 1 else 0])
    replay.scatter(median(samples), index, marker="D", s=31, color="#172a39", zorder=4)
replay.axvline(200, color="#a73f3d", ls="--", lw=1.4)
replay.annotate("5 FPS model budget", (200, 1.60), xytext=(220, 1.60), fontsize=8, color="#8e3433")
replay.set_xscale("log")
replay.set_xlim(125, 1600)
replay.set_xticks([150, 200, 300, 500, 1000], ["150", "200", "300", "500", "1,000"])
replay.xaxis.set_minor_formatter(NullFormatter())
replay.set_yticks(range(len(display)), display)
replay.invert_yaxis()
replay.set_xlabel("Model-step milliseconds on recorded inputs · log scale")
replay.set_title("Offline FP32 replay · socket 0", loc="left", fontweight="bold")

gap = result["operator_gap"]["measurement"]
fig.suptitle("PuppyPi tracking timing", fontsize=17, x=.07, ha="left", fontweight="bold")
fig.text(.07, .875, f"Actual model output and recorded source times. Hosted run ended at a "
         f"{gap['observed_s'] * 1000:.0f} ms source gap against a {gap['limit_s'] * 1000:.0f} ms limit.", fontsize=10)
fig.subplots_adjust(left=.12, right=.98, bottom=.24, top=.77, wspace=.46)
fig.savefig(out / "tracking-timing.png", dpi=150)
