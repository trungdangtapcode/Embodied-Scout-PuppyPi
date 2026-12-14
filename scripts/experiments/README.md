# Experiment entry points

Run from the repository root with the prepared environment documented for
each experiment. Use a new output directory. The numbered status documents
and frozen artifacts describe the code that actually executed at the time.
For current execution use the paths below.

| Area | Current entry points |
| --- | --- |
| Evidence verification | From the repository root run `python3 -m scripts.experiments.evidence.verify` to check the [archived studies](../../docs/research/2026-12-15-evidence/README.md) offline. Use `--sources` only on the machine with the original lab files. |
| Calibrated Search | `search/app.py` pairs a browser with a disposable host. `search/server.py` serves the camera and application. `search/qualification.py` freezes and audits cases. `search/protocol.py` runs them. `search/publication.py` reproduces a qualified sighting or reviews saved evidence. See [the charter](../../tests/acceptance/search/README.md). |
| Object comparison | `vision/app.py` orchestrates the original YOLOE, DINOv2 and ByteTrack experiment. `vision/evaluation.py` audits results. `vision/report.py` renders a saved run. See [the execution record](../../docs/research/2026-11-01-dual-vision-app/report.md). |
| Identity diagnostics | `identity/` holds appearance calibration, independent contradiction probes and the geometry repeat. See [the geometry execution record](../../docs/research/2026-11-02-geometry-fix/report.md). |
| Gazebo | `gazebo/browser.mjs` probes an owned simulator. `gazebo/report.py` reads saved evidence. Use [the current Compose deployment](../../deployment/README.md) for operational startup and teardown. |
| Scripted baseline | `heuristic/benchmark.py`, `heuristic/mujoco_storyboard.py` and `heuristic/mission_storyboard.py` are the current paths for the historical `run_experiments.py`, `render_3d_puppypi_sim.py` and `render_mission_visuals.py`. The `make benchmark` and `make render-3d` user commands use the new paths. |

Keep old protocols with their paired source manifests. The auditor verifies
the frozen fixture path and digest from each historical run. Freeze new runs
after moving the fixture source.

`scripts/research_vision_eval.py` redirects to `vision/evaluation.py` for
the [archived independent vision probe](../../docs/review/evidence/2026-11-02-vision-diagnosis/independent-probe.py).
