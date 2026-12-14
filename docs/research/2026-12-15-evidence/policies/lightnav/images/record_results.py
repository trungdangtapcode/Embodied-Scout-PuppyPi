"""Record image and environment provenance for the runnable LightNav experiment."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import statistics

from render_results import parse_log

ROOT = Path("runs/lightnav05-image-generalization")
DEST = Path("docs/research/2026-12-09-lightnav05-other-images")
PREVIOUS = Path("docs/research/2026-12-08-lightnav05-wire-audit/evidence.json")
SOURCES = {
    "anchor": {
        "type": "Prior exact-input replay on CPU",
        "path": "runs/lightnav05-context-audit/gazebo-10hz-attempt/gazebo-frames/0063.png",
    },
    "gazebo-boxes": {
        "type": "Archived native Gazebo RGB",
        "path": "docs/research/2026-11-03-gazebo-app/source-proof/ros-frame-q85.jpg",
    },
    "gazebo-offset": {
        "type": "Archived Gazebo camera view from the motion/calibration run",
        "path": "docs/research/2026-11-16-claude-continuation/camera-settled.jpg",
    },
    "nyu": {
        "type": "Real indoor RGB, restated losslessly from the original PPM to PNG",
        "upstream_archive": "https://github.com/isl-org/open3d_downloads/releases/download/20220201-data/SampleNYURGBDImage.zip",
        "archive_file": "SampleNYURGBDImage.zip",
        "member": "NYU_color.ppm",
    },
    "sun": {
        "type": "Real indoor RGB, original JPEG bytes",
        "upstream_archive": "https://github.com/isl-org/open3d_downloads/releases/download/20220201-data/SampleSUNRGBDImage.zip",
        "archive_file": "SampleSUNRGBDImage.zip",
        "member": "SUN_color.jpg",
    },
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    runtime, results = parse_log()
    previous = json.loads(PREVIOUS.read_text())
    metadata = json.loads(Path("runs/lightnav05-gpu-fsXHQN/hf-lightnav05.json").read_text())
    assert metadata["sha"] == previous["checkpoint_revision"]
    assert f'LIGHTNAV_CHECKPOINT_VERIFIED {metadata["sha"]} 22' in (ROOT/"model-download.log").read_text()
    prior_cases = {r["case"]: r for r in previous["parsed_responses"]
                   if (r["task"], r["source"], r["frame_count"]) == ("vlnce", "room", 1)}
    parity = {}
    declared = set()
    for (source, case), row in results.items():
        assert row["output"]["rc"] == 0
        assert len(row["local_step_deltas"]) == 10
        assert len(row["trace"]["video_grid_thw"]) == 1
        path = ROOT / "frames" / row["filename"]
        assert sha(path) == row["wire_input_sha256"]
        if source not in declared:
            if "path" in SOURCES[source]:
                assert sha(Path(SOURCES[source]["path"])) == sha(path)
            else:
                SOURCES[source]["archive_sha256"] = sha(ROOT/"sources"/SOURCES[source]["archive_file"])
            declared.add(source)
        if source == "anchor":
            matched = prior_cases[case]
            assert matched["frame_sha256"] == row["wire_input_sha256"] and matched["query"] == row["query"]
            gpu = matched["response"]["data"]
            cpu = row["output"]
            parity[case] = {key: cpu[key] == gpu[key] for key in ("actions", "stop", "raw_text")}
        pose = row["output"]["actions"]["actions"]
        dx = [p[0] for p in row["local_step_deltas"]]
        print(f'{source:16} {case:7} endpoint x,y cm {pose[-1][0]*100:+.3f}, {pose[-1][1]*100:+.3f} '
              f'yaw {math.degrees(pose[-1][2]):+.3f}° local sum {sum(dx)*100:+.3f} cm '
              f'local min {min(dx)*100:+.5f} cm stop={row["output"]["stop"]} '
              f'{row["output"]["raw_text"]}')
    reverse = [row for (source, case), row in results.items() if source!="anchor" and case=="reverse"]
    print("anchor CPU / GPU parity", parity)
    print("negative step count by source", {r["source"]: sum(step[0]<0 for step in r["local_step_deltas"])
                                            for r in reverse})
    print("warm median model latency ms", statistics.median(r["output"]["latency_ms"]
                                                            for r in list(results.values())[1:]))
    receipt = {
        "upstream_revision": previous["source_revision"],
        "checkpoint_revision": metadata["sha"],
        "checkpoint_model_sha256": next(x["lfs"]["sha256"] for x in metadata["siblings"]
                                         if x["rfilename"]=="model-00001-of-00001.safetensors"),
        "runtime": runtime,
        "inputs": SOURCES,
        "previous_gpu_anchor_response": str(PREVIOUS),
        "anchor_cpu_gpu_parity": parity,
        "predictions": list(results.values()),
        "artifact_directory": str(ROOT),
        "artifact_sha256": {name: sha(ROOT/name) for name in (
            "cpu.log", "model-download.log", "image_audit.py", "run_cpu.sh", "cpu-timing.patch", "render_results.py", "record_results.py",
        )},
    }
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST/"evidence.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
