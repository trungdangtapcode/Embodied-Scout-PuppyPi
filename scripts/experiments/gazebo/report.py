"""Plot actual optional Gazebo evaluator records; never feed truth into control."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("browser_run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    records = json.loads((args.browser_run / "physics-observer.json").read_text())["trajectory"]
    report = json.loads((args.browser_run / "report.json").read_text())
    args.output.mkdir(parents=True, exist_ok=True)
    start = report["phases"][0]["started_unix_ms"]
    t = np.array([(r["unix_ms"] - start) / 1000 for r in records])
    xyz = np.array([r["xyz"] for r in records])
    q = np.array([r["quat"] for r in records])
    x, y, z, w = q.T
    yaw = np.unwrap(np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))
    fig, axes = plt.subplots(1, 3, figsize=(14, 4), layout="constrained")
    axes[0].plot(xyz[:, 0], xyz[:, 1], color="#21513e", lw=1.5)
    axes[0].scatter(xyz[0, 0], xyz[0, 1], label="Start", color="#e7a537", s=30)
    axes[0].set(xlabel="World x (m)", ylabel="World y (m)", title="Measured body trajectory")
    axes[0].axis("equal")
    axes[0].legend()
    axes[1].plot(t, xyz[:, 0], color="#21513e", label="World x")
    axes[1].plot(t, xyz[:, 1], color="#667d91", label="World y")
    axes[1].set(xlabel="Wall time from first input (s)", ylabel="Position (m)", title="Actual physics response")
    axes[1].legend()
    axes[2].plot(t, yaw, color="#21513e")
    axes[2].set(xlabel="Wall time from first input (s)", ylabel="Yaw (rad)", title="Actual heading")
    for phase in report["phases"]:
        if "ended_unix_ms" not in phase:
            continue
        a, b = ((phase[k] - start) / 1000 for k in ("started_unix_ms", "ended_unix_ms"))
        if phase["name"] in {"forward", "reverse", "left", "right"}:
            for axis in axes[1:]:
                axis.axvspan(a, b, color="#e7a537", alpha=.12)
                axis.text((a + b) / 2, .98, phase["name"], transform=axis.get_xaxis_transform(),
                          ha="center", va="top", fontsize=8, rotation=30)
    for axis in axes:
        axis.grid(alpha=.15)
    fig.suptitle("Gazebo evaluator-only pose · browser input → joint controllers → contact dynamics", fontsize=12)
    fig.savefig(args.output / "measured-motion.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
