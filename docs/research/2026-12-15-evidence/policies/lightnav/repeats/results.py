"""Check replicated LightNav outputs and visualize the resulting trajectories."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("runs/lightnav05-repeat-frame-audit")
DEST = Path("docs/research/2026-12-09-lightnav05-repeat-frame-audit")
PREVIOUS = Path("docs/research/2026-12-08-lightnav05-wire-audit/evidence.json")
CONDITIONS = {
    "single": ("1 image", "#276b98"),
    "repeat_2": ("2 identical images", "#785fab"),
    "repeat_64": ("64 identical images", "#ad4c2e"),
    "native_64": ("64 Gazebo frames", "#147a64"),
}
COMMANDS = {
    "reverse": "Move straight backward. Do not turn.",
    "forward": "Move straight forward. Do not turn.",
    "right": "Turn right in place without moving forward or backward.",
}


def main():
    log = (ROOT / "gpu.log").read_bytes()
    previous = json.loads(PREVIOUS.read_text())
    records = {}
    for line in log.decode().splitlines():
        label, _, body = line.partition(" ")
        if label in {"RUNTIME", "INPUT", "CASE", "DONE"}:
            records.setdefault(label, []).append(json.loads(body))
    assert log.decode().splitlines()[0] == previous["docker_image_id"]
    assert log.decode().splitlines()[-1] == "CLEANUP one-off container absent"
    assert records["DONE"] == [{"inference_calls": 24}]
    assert len(records["CASE"]) == 24

    inputs = {record["condition"]: record for record in records["INPUT"]}
    assert [inputs[c]["distinct_rgb_frames"] for c in CONDITIONS] == [1, 1, 1, 29]
    assert len({record["rgb_fingerprints"][-1] for record in inputs.values()}) == 1
    assert inputs["repeat_64"]["slowfast_segments"] == inputs["native_64"]["slowfast_segments"]
    assert inputs["single"]["slowfast_segments"][0]["frame_ids"] == [0, 0]

    cases = {(r["round"], r["case"], r["condition"]): r for r in records["CASE"]}
    assert len(cases) == 24
    for command in COMMANDS:
        a = cases[1, command, "repeat_64"]["trace"]
        b = cases[1, command, "native_64"]["trace"]
        for field in ("prompt_text", "video_grid_thw", "prompt_count"):
            assert a[field] == b[field]
        for condition in CONDITIONS:
            first = cases[1, command, condition]
            second = cases[2, command, condition]
            for field in ("raw_text", "stop", "actions", "pointing"):
                assert first["output"][field] == second["output"][field]
            assert first["trace"]["generated_tokens"] == second["trace"]["generated_tokens"]
            output = first["output"]
            assert output["rc"] == 0 and len(output["actions"]["actions"]) == 10
            assert first["query"] == COMMANDS[command] and first["query"] in first["trace"]["prompt_text"]
            end = output["actions"]["actions"][-1]
            dx = [pose[0] for pose in first["local_step_deltas"]]
            print(f'{command:7} {condition:10} pose {[round(v,5) for v in end]} yaw {np.degrees(end[2]):+6.2f}° '
                  f'sum local x {sum(dx)*100:+7.2f} cm stop={output["stop"]} '
                  f'{first["trace"]["prompt_count"]} tokens · {output["raw_text"]}')
    DEST.mkdir(parents=True, exist_ok=True)
    result = {
        "source_revision": previous["source_revision"],
        "checkpoint_revision": previous["checkpoint_revision"],
        "docker_image_id": previous["docker_image_id"],
        "runtime": records["RUNTIME"][0],
        "inputs": inputs,
        "predictions": records["CASE"],
        "artifact_directory": str(ROOT),
        "artifact_sha256": {"gpu.log": hashlib.sha256(log).hexdigest(),
                            "repeat_audit.py": hashlib.sha256((ROOT/"repeat_audit.py").read_bytes()).hexdigest()},
        "container_removed": True,
    }
    (DEST/"evidence.json").write_text(json.dumps(result, indent=2)+"\n")
    draw(cases)


def draw(cases):
    fig, axes = plt.subplots(3, 2, figsize=(10.3, 8.7), layout="constrained", facecolor="#f4f7f8")
    fig.suptitle("LightNav-0.5 · Same final pixels, different frame history",
                 fontsize=16, fontweight="bold")
    for row, (command, query) in enumerate(COMMANDS.items()):
        left, right = axes[row]
        markers = ["o", "^", "s", "x"]
        for i, (condition, (label, color)) in enumerate(CONDITIONS.items()):
            result = cases[1, command, condition]
            d = result["output"]
            waypoints = np.array(d["actions"]["actions"])
            times = np.arange(1, len(waypoints)+1) * d["waypoint_dt_s"]
            dx = np.array(result["local_step_deltas"])[:, 0]
            left.plot(times, np.cumsum(dx)*100, marker=markers[i], ms=5+i*.5, color=color, label=label,
                      lw=1.4, markerfacecolor="none")
            right.plot(times, np.degrees(waypoints[:, 2]), marker=markers[i], ms=5+i*.5, color=color,
                       lw=1.4, markerfacecolor="none")
        left.set_title(query, loc="left", fontsize=10, fontweight="bold")
        left.set_ylabel("Signed distance (cm)")
        right.set_ylabel("Yaw (°)")
        for ax in (left, right):
            ax.axhline(0, color="#a1adb3", lw=.85, zorder=0)
            ax.grid(alpha=.18)
            ax.set_xticks(np.arange(1,11)/10)
            ax.tick_params(labelsize=8)
    axes[0, 0].legend(frameon=False, ncol=2, fontsize=8)
    axes[-1, 0].set_xlabel("Prediction horizon (s)")
    axes[-1, 1].set_xlabel("Prediction horizon (s)")
    fig.savefig(DEST/"repeat-frame-waypoints.png", dpi=135)


if __name__ == "__main__":
    main()
