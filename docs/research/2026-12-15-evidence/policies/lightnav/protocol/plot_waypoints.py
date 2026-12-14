"""Render original LightNav wire waypoints in the capture-time robot frame."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

ROOT = Path("docs/research/2026-12-08-lightnav05-wire-audit")
FRAME = Path("runs/lightnav05-context-audit/gazebo-10hz-attempt/gazebo-frames/0063.png")
rows = json.loads((ROOT / "evidence.json").read_text())["parsed_responses"]
cases = {(r["case"], r["frame_count"]): r for r in rows if r["source"] == "room" and r["task"] == "vlnce"}
selected = [("forward", 1), ("reverse", 1), ("reverse", 64)]
assert all(cases[key]["frame_sha256"] == hashlib.sha256(FRAME.read_bytes()).hexdigest() for key in selected)

colors = ["#116a91", "#b94f2c", "#197b66"]
titles = ["Forward · 1 frame", "Reverse · 1 frame", "Reverse · 64 frames"]
fig = plt.figure(figsize=(15.5, 8), layout="constrained", facecolor="#f6f8fa")
grid = fig.add_gridspec(2, 5, height_ratios=[1.25, 1], width_ratios=[1, 1, 1, 1, 1])
fig.suptitle("LightNav-0.5 · 10 poses returned by the WebSocket", fontsize=20, weight="bold")
camera = fig.add_subplot(grid[0, :2])
camera.imshow(Image.open(FRAME))
camera.set_title("The same final Gazebo camera frame", loc="left", fontsize=12, weight="bold")
camera.set_axis_off()

distance = fig.add_subplot(grid[1, :2])
yaw_ax = fig.add_subplot(grid[1, 2:])
for i, key in enumerate(selected):
    data = cases[key]["response"]["data"]
    positions = np.array(data["actions"]["actions"])
    assert positions.shape == (10, 3)
    x, y, yaw = positions.T
    times = np.arange(1, 11) * data["waypoint_dt_s"]
    label = titles[i]
    color = colors[i]
    ax = fig.add_subplot(grid[0, i+2])
    ax.set_title(label, color=color, fontweight="bold", pad=27)
    ax.text(.5, 1.015, f'"{cases[key]["query"]}"', transform=ax.transAxes,
            ha="center", va="bottom", fontsize=8.3, color="#253238")
    ax.axvline(0, lw=1, color=".72", linestyle="--")
    ax.axhline(0, lw=1, color=".72", linestyle="--")
    ax.plot(y * 100, x * 100, ".-", lw=1.5, ms=8, color=color, alpha=.84)
    ax.scatter([0], [0], s=38, marker="+", color="#17232c", zorder=5)
    if i == 0:
        steps = np.array([0, 2, 5, 9])
        ax.quiver(y[steps]*100, x[steps]*100, np.sin(yaw[steps])*12, np.cos(yaw[steps])*12,
                  angles="xy", scale_units="xy", scale=1, width=.008, color=color, zorder=4)
    else:
        if data["stop"]:
            ax.quiver([0], [0], [0], [15], angles="xy", scale_units="xy", scale=1,
                      width=.009, color=color, zorder=4)
        else:
            steps = np.array([0, 3, 6, 9])
            ax.quiver(np.zeros(4), np.zeros(4), np.sin(yaw[steps])*15, np.cos(yaw[steps])*15,
                      angles="xy", scale_units="xy", scale=1, width=.009,
                      color=color, alpha=.75, zorder=4)
    summary = ("End: 108.7 cm forward" if i == 0 else ("10 poses at the origin · heading changes" if i == 1 else
               "10 poses at the origin · heading fixed"))
    ax.text(.5, .96, summary, transform=ax.transAxes, ha="center", va="top", fontsize=8.5)
    ax.set(xlabel="Lateral (cm, positive left)", xlim=(66, -66), ylim=(-26, 136), aspect="equal")
    if i == 0:
        ax.set_ylabel("Forward (cm)")
    ax.grid(alpha=.18)
    distance.plot(times, x*100, color=color, marker=["o", "s", "x"][i],
                  markersize=[5, 6, 5][i], linestyle=["-", "--", ":"][i], label=label)
    yaw_ax.plot(times, np.degrees(yaw), color=color, marker=["o", "s", "x"][i],
                markersize=[5, 6, 5][i], linestyle=["-", "--", ":"][i], label=label)

distance.set(title="Forward position of each waypoint", xlabel="Prediction horizon (s)", ylabel="Forward x (cm)")
yaw_ax.set(title="Heading of each waypoint", xlabel="Prediction horizon (s)", ylabel="Yaw (°, right is negative)")
for ax in (distance, yaw_ax):
    ax.set_xticks(np.arange(1, 11)/10)
    ax.axhline(0, color=".6", lw=.7, zorder=0)
    ax.grid(alpha=.2)
yaw_ax.legend(loc="lower left", frameon=True, fontsize=9)
fig.savefig(ROOT / "gazebo-waypoints.png", dpi=145)
