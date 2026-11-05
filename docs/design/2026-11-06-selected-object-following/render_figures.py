"""Render authored proposal diagrams; no measurements or runtime model work."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


OUT = Path(__file__).resolve().parent
INK = "#152a38"
BLUE = "#245c83"
GREEN = "#26725d"
RED = "#a54137"
GREY = "#5c6b77"

plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none",
                     "svg.hashsalt": "puppypi-follow-proposal-2026-11-06"})


def canvas(title, subtitle, height=8.5):
    fig, ax = plt.subplots(figsize=(15, height))
    fig.patch.set_facecolor("#f6f8fa")
    ax.set_facecolor("#f6f8fa")
    ax.set_xlim(0, 15)
    ax.set_ylim(0, height)
    ax.axis("off")
    ax.text(.4, height-.45, title, fontsize=21, weight="bold", color=INK)
    ax.text(.4, height-.85, subtitle, fontsize=11, color=GREY)
    ax.text(.4, .12, "PUPPYPI  /  PROPOSAL  /  2026-11-06  /  NOT IMPLEMENTED",
            fontsize=9, color=GREY)
    return fig, ax


def box(ax, x, y, w, h, title, body, color=BLUE, fill="white"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                              linewidth=1.4, edgecolor=color, facecolor=fill))
    ax.text(x+.16, y+h-.34, title, fontsize=12, weight="bold", color=color)
    ax.text(x+.16, y+h-.64, body, fontsize=10.5, va="top", color=INK, linespacing=1.5)


def arrow(ax, start, end, color=BLUE, dashed=False, bend=0):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=14,
                               linewidth=1.6, color=color,
                               linestyle="--" if dashed else "-",
                               connectionstyle=f"arc3,rad={bend}"))


def save(fig, name):
    for ext in ("png", "svg"):
        path = OUT / f"{name}.{ext}"
        metadata = {"Date": None} if ext == "svg" else None
        fig.savefig(path, dpi=135, bbox_inches="tight", pad_inches=.12, metadata=metadata)
        if ext == "svg":
            path.write_text("\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n")
    plt.close(fig)


fig, ax = canvas("Selected-object following: deployment", "Proposed component boundaries. Arrows show design intent, not a completed execution trace.", 9.5)
for x, w, label in [(0.4, 3.25, "PHONE"), (4.0, 6.75, "HOST COMPUTER"), (11.1, 3.5, "ROBOT / NATIVE GAZEBO")]:
    ax.text(x+.1, 8.15, label, color=GREY, weight="bold", fontsize=11)
    ax.add_patch(FancyBboxPatch((x, 1.7), w, 6.15, boxstyle="round,pad=0.03",
                               facecolor="#edf1f4", edgecolor="#d4dce2"))
box(ax, .65, 5.45, 2.75, 1.9, "Phone console", "Pin image + select mask\nExplicit Start / Stop\nPaired evidence + age")
box(ax, .65, 2.35, 2.75, 1.7, "Phone supervision", "Heartbeat / foreground\nFresh displayed evidence\nNo automatic resume", RED)
box(ax, 4.3, 5.45, 2.9, 1.9, "API + coordinator", "Auth / source lineage\nExclusive Follow owner\nGeneration + deadlines")
box(ax, 7.55, 5.45, 2.9, 1.9, "Original SAM / Cutie", "Separate Torch worker\nExplicit host GPU budget\nOne latest pending input")
box(ax, 7.55, 2.35, 2.9, 1.9, "Original ViSP", "Native C++ process\nValidated feature / range\nProposal, not actuation", GREEN)
box(ax, 4.3, 2.35, 2.9, 1.9, "Motion admission", "Evidence expiry + limits\nIndependent priority zero\nACK != measured rest", RED)
box(ax, 11.4, 5.45, 2.9, 1.9, "Camera source", "Exact frame ID / pixels\nCapture clock uncertainty\nNo evaluator truth")
box(ax, 11.4, 2.35, 2.9, 1.9, "Pi / native adapter", "Receiver-side expiry\nGait + local watchdog\nActual motion + zero ACK", RED)
arrow(ax, (3.4, 6.4), (4.3, 6.4))
arrow(ax, (7.2, 6.4), (7.55, 6.4))
arrow(ax, (11.4, 6.7), (10.45, 6.7))
arrow(ax, (9, 5.45), (9, 4.25), GREEN)
ax.text(9.15, 4.8, "fresh target", fontsize=9, color=GREEN)
arrow(ax, (7.55, 3.3), (7.2, 3.3), GREEN)
ax.plot([6.2, 6.2, 12.8], [2.35, 1.88, 1.88], color=RED, lw=1.6)
arrow(ax, (12.8, 1.88), (12.8, 2.35), RED)
ax.text(8.1, 1.48, "leased commands / priority zero", fontsize=9, color=RED)
arrow(ax, (5.75, 5.45), (5.75, 4.25), RED)
arrow(ax, (3.4, 3.2), (4.3, 3.2), RED, dashed=True)
ax.text(.65, 1.05, "GPU inference lives on the host. The phone and Pi are endpoints.\nThe automatic loop does not wait for the tunnel, phone paint or image downloads.", fontsize=11, color=INK)
save(fig, "architecture")

fig, ax = canvas("Selected-object following: lifecycle", "Preparation and confirmation do not grant motion. Every stop revokes authority.", 8.6)
box(ax, .6, 5.1, 3.0, 1.6, "1  STOPPED", "New zero request + ACK\nModels warm without lease", RED)
box(ax, 4.1, 5.1, 3.0, 1.6, "2  SELECTING", "Pin source; approve mask\nAnchor age keeps increasing")
box(ax, 7.6, 5.1, 3.0, 1.6, "3  TRACKING ONLY", "Stationary paired output\nValidate startup + range")
box(ax, 11.1, 5.1, 3.0, 1.6, "4  READY", "Readiness gates valid\nExplicit Start required", GREEN)
for x1, x2 in [(3.6, 4.1), (7.1, 7.6), (10.6, 11.1)]:
    arrow(ax, (x1, 5.9), (x2, 5.9))
box(ax, 10.2, 2.45, 3.9, 1.6, "5  FOLLOWING", "New exclusive authority epoch\nOnly fresh qualified observations", GREEN)
box(ax, 5.4, 2.45, 3.9, 1.6, "6  STOPPING", "Revoke epoch; priority zero\nReject late results and commands", RED)
box(ax, .6, 2.45, 3.9, 1.6, "7  STOPPED / FAULT", "ACK and measured rest distinct\nNew selection / new manual Arm", RED)
arrow(ax, (12.6, 5.1), (12.6, 4.05), GREEN)
ax.text(12.75, 4.5, "Start", fontsize=10, color=GREEN)
arrow(ax, (10.2, 3.25), (9.3, 3.25), RED)
arrow(ax, (5.4, 3.25), (4.5, 3.25), RED)
ax.text(5.2, 1.65, "Stop / stale source / loss / expired supervision / worker or adapter fault", fontsize=10, color=RED)
ax.text(.65, .9, "Any phase can stop. Expired selection requires explicit fresh selection.\nNo automatic target switch, historical catch-up, rearm or recovery after a fault.", fontsize=11, color=INK)
save(fig, "lifecycle")

fig, ax = canvas("Real-time design: freshness is not model FPS", "ILLUSTRATIVE TIMING ONLY. Proposed 500 ms hard observation age, not an observed run.", 8.5)
left, right = 4.4, 14.1
def tx(ms):
    return left + (right-left)*ms/800

for ms in range(0, 801, 100):
    ax.plot([tx(ms), tx(ms)], [2, 6.5], color="#dbe2e7", lw=.8)
    ax.text(tx(ms), 1.72, str(ms), ha="center", color=GREY, fontsize=10)
ax.text(13.95, 1.25, "milliseconds", ha="right", fontsize=10, color=GREY)
rows = [(6.15, "Camera", "10 Hz proposed source"), (5.2, "Tracking consumer", "5 Hz first evaluation"),
        (4.25, "Original servo", "Only on fresh observations"), (3.3, "Command sender", "80 ms tick; expiry still applies"),
        (2.35, "Phone display", "Separate cadence / paired evidence")]
for y, label, sub in rows:
    ax.text(.65, y+.08, label, weight="bold", fontsize=12, color=INK)
    ax.text(.65, y-.22, sub, fontsize=9.5, color=GREY)
    ax.plot([left, right], [y, y], color="#b6c1ca", lw=1)
for ms in range(0, 801, 100):
    ax.plot(tx(ms), 6.15, "o", color=BLUE, ms=7)
for ms in [0, 200, 400, 600, 800]:
    ax.plot(tx(ms), 5.2, "s", color=BLUE, ms=7)
for ms in [80, 280, 480, 680]:
    ax.plot(tx(ms), 4.25, "D", color=GREEN, ms=6)
for ms in range(0, 801, 80):
    ax.plot(tx(ms), 3.3, "|", color=RED, ms=14, markeredgewidth=2)
for ms in [180, 430, 680]:
    ax.plot(tx(ms), 2.35, "o", color=GREY, ms=6)
ax.axvline(tx(500), ymin=.20, ymax=.78, color=RED, ls="--", lw=1.5)
ax.text(tx(500)+.12, 6.6, "Frame captured at t=0 expires at t=500 ms", color=RED, fontsize=10)
ax.text(.65, .65, "A command heartbeat does not make old evidence fresh. New frames have their own deadlines.\nUse latest-value mailboxes; never relabel old masks or accumulate an inference replay backlog.", color=INK, fontsize=11)
save(fig, "timing")
