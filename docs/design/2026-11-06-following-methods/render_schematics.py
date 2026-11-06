"""Authored paper/source schematics; no inference, benchmark or robot execution."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


OUT = Path(__file__).resolve().parent
INK, BLUE, RED, GREEN = "#193142", "#245c83", "#a54137", "#26725d"
plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none",
                     "svg.hashsalt": "puppypi-follow-methods-2026-11-06"})


def canvas(title, subtitle):
    fig, ax = plt.subplots(figsize=(16, 9))
    fig.patch.set_facecolor("#f6f8fa")
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9)
    ax.axis("off")
    ax.text(.55, 8.4, title, color=INK, fontsize=23, weight="bold")
    ax.text(.55, 7.9, subtitle, color="#596b78", fontsize=11)
    ax.text(.55, .2, "PAPER / SOURCE INTERPRETATION  |  2026-11-06  |  NO PUPPYPI EXECUTION", color="#596b78", fontsize=10)
    return fig, ax


def box(ax, x, y, title, text, color=BLUE, width=3.25, height=1.7):
    ax.add_patch(FancyBboxPatch((x, y), width, height, boxstyle="round,pad=.03,rounding_size=.08",
                              facecolor="white", edgecolor=color, linewidth=1.5))
    ax.text(x+.16, y+height-.36, title, color=color, fontsize=12, weight="bold")
    ax.text(x+.16, y+height-.72, text, color=INK, fontsize=10.5, va="top", linespacing=1.55)


def arrow(ax, start, end, color=BLUE):
    ax.add_patch(FancyArrowPatch(start, end, color=color, arrowstyle="-|>",
                               mutation_scale=16, linewidth=1.7))


def save(fig, name):
    for ext in ("png", "svg"):
        path = OUT / f"{name}.{ext}"
        fig.savefig(path, dpi=130, bbox_inches="tight", pad_inches=.12,
                    metadata={"Date": None} if ext == "svg" else None)
        if ext == "svg":
            path.write_text("\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n")
    plt.close(fig)


fig, ax = canvas("LightNav-0: RGB + language to robot travel", "Pinned original source interpretation. Model input and full robot-stack dependencies are different.")
xs = [.55, 4.4, 8.25, 12.1]
box(ax, xs[0], 5.6, "Observation + goal", "Ordered RGB history\nLanguage instruction\nOne episode / source clock")
box(ax, xs[1], 5.6, "Original learned model", "Qwen3-VL-4B backbone\nPointing + RVQ tokens\nTrained navigation weights")
box(ax, xs[2], 5.6, "Original RVQ decoder", "Codebooks + config required\nCompose SE(2) differentials\nKeep frame / unit semantics")
box(ax, xs[3], 5.6, "10 planned poses", "(x, y, yaw) in start frame\nRobot-relative trajectory\nNot measured target XYZ", GREEN)
for left, right in zip(xs, xs[1:]):
    arrow(ax, (left+3.25, 6.45), (right, 6.45))
box(ax, xs[0], 2.6, "Required robot input", "Timestamped odometry\nPose history at capture\nNo hidden simulator truth", RED)
box(ax, xs[1], 2.6, "Original ROS2 MPC", "Align poses using odom\nCasADi unicycle controller\nVelocity + acceleration limits", GREEN)
box(ax, xs[2], 2.6, "Platform adapter", "Velocity command interface\nExclusive owner / watchdog\nIndependent stop", GREEN)
box(ax, xs[3], 2.6, "Robot locomotion", "Existing low-level controller\nPlatform gait / actuators\nNo joint angles from VLA", GREEN)
for left, right in zip(xs, xs[1:]):
    arrow(ax, (left+3.25, 3.45), (right, 3.45), RED if left==xs[0] else GREEN)
arrow(ax, (13.6, 5.6), (6.05, 4.3), GREEN)
ax.text(.6, 1.55, "PuppyPi gaps: exact-mask designation, qualified odometry, ROS/platform integration and closed-loop acceptance.", color=RED, fontsize=11)
ax.text(.6, 1.05, "Pretrained transfer is a candidate to evaluate. A released checkpoint is not a completed PuppyPi follower.", color=INK, fontsize=11)
save(fig, "lightnav")

fig, ax = canvas("USS: spatial target selection to robot travel", "Paper-described method. Original source/checkpoint release has not been verified.")
box(ax, xs[0], 5.6, "RGB + initial prompt", "Text OR point / box / mask\nTarget visible at initialization\nPolicy instance per interface")
box(ax, xs[1], 5.6, "Learned perception", "Visual + prompt encoding\nAttention / temporal memory\nSingle-view robot variant")
box(ax, xs[2], 5.6, "10 future waypoints", "Robot-relative ground plane\nTarget-presence logits\nNot servo / joint commands", GREEN)
box(ax, xs[3], 5.6, "Velocity conversion", "First displacement: vx, vy\nFinal direction: yaw rate\nFixed horizon in paper", GREEN)
for left, right in zip(xs, xs[1:]):
    arrow(ax, (left+3.25, 6.45), (right, 6.45))
box(ax, .55, 2.6, "Training only", "Auxiliary latent world-model predictor + EMA target\nRemoved at inference; temporal memory remains\nNo external room world model supplied by the app", width=7.1, color=BLUE)
box(ax, xs[3], 2.6, "Original G1 controller", "Receives vx, vy, yaw rate\nOwn low-level locomotion\nReported real-robot platform", GREEN)
arrow(ax, (13.7, 5.6), (13.7, 4.3), GREEN)
ax.text(.6, 1.55, "PuppyPi gaps: unverified release, lateral-velocity compatibility, loss policy and actual quality/timing.", color=RED, fontsize=11)
ax.text(.6, 1.05, "Dropping vy or replacing the network with a handcrafted controller is not unchanged USS integration.", color=INK, fontsize=11)
save(fig, "uss")
