"""Show LightNav's archived waypoint poses without simulating execution."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
from PIL import Image

DEST = Path("docs/research/2026-12-09-lightnav05-other-images")
FRAMES = Path("runs/lightnav05-image-generalization/frames")
SOURCES = (
    ("gazebo-boxes", "Gazebo · two boxes"),
    ("gazebo-offset", "Gazebo · different viewpoint"),
    ("nyu", "NYU RGB-D · storage room"),
    ("sun", "SUN RGB-D · corridor"),
)
STYLES = {
    "forward": ("#126d97", "Forward query"),
    "reverse": ("#b7492e", "Reverse query"),
}
BG = "#f5f7f9"
INK = "#1b2936"
ROWS = {(row["source"], row["case"]): row
        for row in json.loads((DEST / "evidence.json").read_text())["predictions"]}


def trajectory(source, case):
    row = ROWS[source, case]
    data = row["output"]
    points = np.array(data["actions"]["actions"])
    assert points.shape == (10, 3) and data["waypoint_dt_s"] == .1
    return np.vstack((np.zeros(3), points))


def show_camera(ax, source, heading):
    row = ROWS[source, "forward"]
    frame = FRAMES / row["filename"]
    assert hashlib.sha256(frame.read_bytes()).hexdigest() == row["wire_input_sha256"]
    with Image.open(frame) as image:
        ax.imshow(image)
    ax.set_title(heading, loc="left", fontsize=11, fontweight="bold", color=INK)
    ax.set_axis_off()


def setup_pose_axes(ax):
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlim(.88, -.28)
    ax.set_ylim(-.34, 1.68)
    ax.set_xticks([.75, .5, .25, 0, -.25])
    ax.set_yticks([-.25, 0, .5, 1, 1.5])
    ax.tick_params(labelsize=8)
    ax.axhline(0, color="#9aa8b0", lw=.9)
    ax.axvline(0, color="#9aa8b0", lw=.9)
    ax.grid(alpha=.16)
    ax.set_xlabel("Lateral (m, positive left)", fontsize=9)
    ax.set_ylabel("Forward at capture (m)", fontsize=9)


def arrow(ax, pose, color, length=.22):
    x, y, yaw = pose
    ax.quiver(y, x, np.sin(yaw)*length, np.cos(yaw)*length, angles="xy", scale_units="xy",
              scale=1, color=color, width=.018, zorder=6)


def draw_path(ax, poses, color, step):
    past = poses[:step+1]
    ax.plot(past[:, 1], past[:, 0], "o-", ms=3.9, lw=2, color=color, alpha=.82, zorder=3)
    ax.scatter(0, 0, marker="+", s=78, linewidth=1.65, color=INK, zorder=5)
    arrow(ax, past[-1], color)


def static_figure():
    fig = plt.figure(figsize=(12.2, 10.6), layout="constrained", facecolor=BG)
    grid = fig.add_gridspec(2, 4, width_ratios=[1.32, 1, 1.32, 1])
    fig.suptitle("LightNav-0.5 · Predicted trajectories in the robot frame", fontsize=18, weight="bold", color=INK)
    for index, (source, title) in enumerate(SOURCES):
        i, j = index // 2, index % 2 * 2
        show_camera(fig.add_subplot(grid[i, j]), source, title)
        ax = fig.add_subplot(grid[i, j+1])
        setup_pose_axes(ax)
        for case, (color, _) in STYLES.items():
            draw_path(ax, trajectory(source, case), color, 10)
        ax.set_title("Top-down · 0.1–1.0 s", fontsize=10, color=INK, fontweight="bold")
    handles = [Line2D([0], [0], marker="o", lw=2, color=color, label=label)
               for color, label in STYLES.values()]
    fig.legend(handles=handles, loc="outside lower center", ncol=2, frameon=False, fontsize=10)
    fig.savefig(DEST / "top-down-trajectories.png", dpi=145)
    plt.close(fig)


def animation():
    source = "sun"
    paths = {case: trajectory(source, case) for case in STYLES}
    images = []
    for step in range(11):
        fig = plt.figure(figsize=(9.8, 5.5), dpi=98, layout="constrained", facecolor=BG)
        grid = fig.add_gridspec(2, 3, height_ratios=[1, .16], width_ratios=[1.18, 1, 1])
        fig.suptitle("LightNav-0.5 · One second of predicted poses", color=INK, fontsize=17, fontweight="bold")
        show_camera(fig.add_subplot(grid[0, 0]), source, "Input · SUN RGB-D corridor")
        for col, (case, (color, _)) in enumerate(STYLES.items(), 1):
            ax = fig.add_subplot(grid[0, col])
            setup_pose_axes(ax)
            pose = paths[case][step]
            draw_path(ax, paths[case], color, step)
            label = "Move straight forward" if case == "forward" else "Move straight backward"
            ax.set_title(f"{label}.\nDo not turn.", color=color, fontsize=10, fontweight="bold")
            ax.text(.5, .97, f"x {pose[0]:+.2f} m · yaw {np.degrees(pose[2]):+.1f}°",
                    transform=ax.transAxes, color=INK, ha="center", va="top", fontsize=8,
                    bbox={"facecolor":"white", "edgecolor":"none", "alpha":.82})
        footer = fig.add_subplot(grid[1, :])
        footer.set_axis_off()
        footer.text(.5, .7, f"Prediction time  {step * .1:.1f} s   /   1.0 s",
                    fontsize=13, color=INK, weight="bold", ha="center", va="center")
        footer.text(.5, .17, "Replay of ten model waypoints · Arrow shows predicted heading · Playback slowed for inspection",
                    fontsize=9, color=INK, ha="center", va="center")
        fig.canvas.draw()
        frame = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[:, :, :3].copy())
        images.append(frame.quantize(colors=128))
        plt.close(fig)
    images[0].save(DEST / "sun-corridor-trajectory.gif", save_all=True, append_images=images[1:],
                   duration=[650]+[190]*9+[1400], loop=0, optimize=True, disposal=2)


if __name__ == "__main__":
    static_figure()
    animation()
