"""Plot the measured model output for each new frame."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

RUN = Path("runs/lightnav05-image-generalization")
DEST = Path("docs/research/2026-12-09-lightnav05-other-images")
SOURCES = {
    "gazebo-boxes": "Gazebo · two boxes",
    "gazebo-offset": "Gazebo · different viewpoint",
    "nyu": "NYU RGB-D · real storage room",
    "sun": "SUN RGB-D · real corridor",
}
COLORS = {"reverse": "#af492c", "forward": "#13688d"}


def parse_log():
    lines = (RUN / "cpu.log").read_text().splitlines()
    runtime, = [json.loads(line.removeprefix("RUNTIME ")) for line in lines if line.startswith("RUNTIME ")]
    runs = [json.loads(line.removeprefix("IMAGE_CASE ")) for line in lines if line.startswith("IMAGE_CASE ")]
    assert len(runs) == 10 and len({(r["source"], r["case"]) for r in runs}) == 10
    assert any(line == 'DONE {"inference_calls": 10}' for line in lines)
    return runtime, {(r["source"], r["case"]): r for r in runs}


def draw(fig, grid, row_ix, source, title, results):
    image_ax = fig.add_subplot(grid[row_ix, 0])
    distance = fig.add_subplot(grid[row_ix, 1])
    yaw_ax = fig.add_subplot(grid[row_ix, 2])
    record = results[(source, "reverse")]
    frame = RUN / "frames" / record["filename"]
    frame_hash = hashlib.sha256(frame.read_bytes()).hexdigest()
    assert frame_hash == record["wire_input_sha256"] == results[(source, "forward")]["wire_input_sha256"]
    with Image.open(frame) as image:
        image_ax.imshow(image)
    image_ax.set_title(title, loc="left", fontsize=12, fontweight="bold")
    image_ax.set_axis_off()
    for kind, color in COLORS.items():
        r = results[(source, kind)]
        wp = np.array(r["output"]["actions"]["actions"])
        steps = np.array(r["local_step_deltas"])
        time = np.arange(1, 1+len(wp)) * r["output"]["waypoint_dt_s"]
        signed_distance = np.cumsum(steps[:, 0]) * 100
        distance.plot(time, signed_distance, marker="o", markersize=4, color=color, label=kind.capitalize())
        yaw_ax.plot(time, np.degrees(wp[:, 2]), marker="o", markersize=4, color=color)
    for ax in (distance, yaw_ax):
        ax.axhline(0, color=".6", lw=.9)
        ax.set_xticks(np.linspace(.1, 1, 10))
        ax.grid(alpha=.18)
        ax.margins(y=.15)
    if row_ix == 0:
        distance.set_title("Sum of signed steps in the robot's heading", loc="left", fontsize=11, fontweight="bold")
        yaw_ax.set_title("Heading relative to the start", loc="left", fontsize=11, fontweight="bold")
        distance.legend(loc="best", frameon=False, ncol=2, fontsize=8)
    distance.set_ylabel("Forward (+) / reverse (−), cm")
    yaw_ax.set_ylabel("Yaw (°)")
    if row_ix == len(SOURCES)-1:
        distance.set_xlabel("Waypoint horizon (s)")
        yaw_ax.set_xlabel("Waypoint horizon (s)")


def main():
    runtime, results = parse_log()
    assert (runtime["device"], runtime["dtype"]) == ("cpu", "torch.bfloat16")
    figure = plt.figure(figsize=(13.2, 11.7), layout="constrained", facecolor="#f6f8fa")
    grid = figure.add_gridspec(len(SOURCES), 3, width_ratios=[1, 1.37, 1.25])
    figure.suptitle('LightNav-0.5 · Same commands on four additional RGB images\n'
                    '“Move straight forward. Do not turn.”  /  “Move straight backward. Do not turn.”',
                    fontsize=15, weight="bold")
    for row_ix, (source, title) in enumerate(SOURCES.items()):
        draw(figure, grid, row_ix, source, title, results)
    DEST.mkdir(parents=True, exist_ok=True)
    figure.savefig(DEST / "other-image-waypoints.png", dpi=144)


if __name__ == "__main__":
    main()
