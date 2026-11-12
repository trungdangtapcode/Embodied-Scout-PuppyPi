# Manual-query waypoint dashboard: software subset and blocked model execution

Date: **2026-11-11, Asia/Tokyo**. The user explicitly requested temporarily
excluding DAM, entering the query directly and designing a dashboard to operate
that path. [Contract and commands](../../64-manual-query-waypoint-dashboard.md).

**Software subset implemented; actual learned-policy execution remains FAIL /
UNVERIFIED.** No DAM process previously existed in the supported app to stop.
This change adds an explicit manual-query profile with no DAM requirement,
dependency, model invocation or model-failure fallback.

## Actual implementation and scope

| Requirement → mechanism | Actual path/result | Limit |
| --- | --- | --- |
| Human target query | Missions → Waypoints → original operator text, retained verbatim with request/source identity | Names/descriptions are human assertions, not model-generated captions or exact-instance identity |
| Camera input | Authenticated `/api/waypoints` captures the exact fresh displayed JPEG; retained source ID/time/provenance/hash | Synthetic software fixture exercised; new native/phone workflow not run |
| Real selected policy | Isolated source/checkpoint setup and launcher imports original `MiniCPMRobotTrackRealworldAgent`; transport targets original `/eval_dual` | Planner loaded on CUDA; full vision load **FAILS at SigLIP OOM**; no policy inference |
| Snapshot initialization | Explicit profile passes `reset=true`; original 31-slot first-frame padding is retained | A one-frame probe, not a substitute claim of continuous history or autonomous Follow |
| Dashboard output | Source-bound input view, robot-local eight-point plot/table, proposed velocity and separate timing labels | Model response rendering tested with a prominently labeled UI fixture only; no actual predicted path generated |
| Manual movement | Drive shortcut reuses the existing Drive workspace and guards | Browser navigation/locked-state subset; no new robot/Gazebo/phone motion acceptance |
| Stop/cancel | Motion-generation invalidation, cancel suppresses late publication; one native call remains busy until return | Does not claim to interrupt upstream GPU computation; timeouts latch until worker/host restart |

Core orchestration is in `teach_and_find/waypoints.py`; HTTP/session boundary is
`teach_and_find/mobile/waypoint_api.py`; optional setup/worker orchestration is
`scripts/waypoint_model.py`. Model transport never imports Torch into the API or
camera/control process. Settings/defaults are in `teach_and_find/config.py`.
Frontend reuses WorkspaceShell, existing tokens/typefaces and Lucide SVGs.

One job is in flight, no pending FIFO; eight bounded in-memory source/result
records are volatile across restart. Accepted request retries within retained
history reuse the original immutable input even after it leaves the live camera
ring. A source-bound absolute publication deadline prevents late success while
keeping a still-running native call's capacity occupied. A delayed deadline from
an old job cannot fault a newer job. No output supplies motor authority.

## Actual local GPU admission attempt

`make waypoint-worker` selected the pinned clean source and GPU 0, then exited
with status **2 / WAYPOINT_GPU_CAPACITY** before dependency/model initialization.

- Actual free VRAM: **2,833 MiB / 2.77 GiB**.
- MiniCPM source/metadata estimate: **2,730,688,876 bytes / 2.54 GiB** for the
  mixed planner plus FP32 active vision. Preserve its BF16 backbone; do not
  incorrectly describe this as an all-FP32 planner or claim a uniform half cast.
- Explicit experiment reserve: **512 MiB**, producing a budget above current
  free VRAM. This is a conservative configured admission decision, **not a model
  OOM, measured peak or conclusive impossibility of a differently qualified run**.
- Corresponding VLX FP32-vision estimate: **3,044,087,672 bytes / 2.84 GiB**.
  Its source supports other attention/vision-dtype paths; those have not run here.
- This first admission attempt did not initialize models. The subsequent setup
  and original CUDA load below are separate evidence. Earlier CUDA math smoke
  and authenticated DINOv3 URL access remain
  [separate evidence](../2026-11-11-region-waypoint-gpu/report.md).

### Subsequent actual setup and original CUDA load: native OOM

`make waypoint-setup` subsequently **completed**. The isolated environment is
Python **3.10.20**, Torch **2.6.0+cu124**, torchvision **0.21.0+cu124**,
Transformers **4.57.3**. Complete pinned task, DINOv3 and SigLIP assets were
downloaded under `data/models/manual-waypoints/`, with per-file hashes and LFS
digest comparison retained in its manifest. This installed `.venv-waypoints/`;
the host/control and other existing environments remain unchanged.

A separate non-actuating diagnostic imported the original author server/class
and attempted its unchanged CUDA model load with a tighter allocator budget:
initial free VRAM minus **128 MiB**. The supported worker's **512 MiB** admission
reserve remains unchanged. This is not a production gate waiver, precision
change or fallback.

- Free before CUDA initialization: **2,970,615,808 bytes / 2.77 GiB**.
- Actual free after CUDA initialization: **2,519,597,056 bytes / 2.35 GiB**.
- Allocator budget: **2,836,398,080 bytes / 2.64 GiB**. Driver/context use is
  outside this cap; the cap is part of the tested environment.
- Original planner loaded on CUDA in **1.235 s**. Actual parameter storage:
  **867,747,840 BF16 bytes + 63,652,448 FP32 bytes**; buffers are separate.
  This is load time, not inference latency.
- DINOv3 loaded; the failure occurred at original `vision_cache.py:293`,
  **`self.siglip.eval().to(self.device)`**, with actual **CUDA OutOfMemoryError**.
  The failing allocation requested 20 MiB; the exception reported 24.88 MiB
  device free and about 2.74 GiB total use for this probe process. Fragmentation
  and allocator/driver overhead are not separated by this single failed run.
- Peak Torch allocated/reserved counters: **2,282,283,008 / 2,493,513,728 bytes**.
  These are **partial-load** counters, not full-model peak VRAM.
- **No complete model, image inference, waypoint, paired adapter prediction or
  model FPS/latency** was produced. This is a real CUDA load failure under the
  documented allocation/profile, not an accuracy measurement or algorithm bug.

The original example JPEG/query were acquired from the pinned author repository.
The JPEG visibly contains instruction text and a green path/arrow overlay; it
was retained unmodified and cannot qualify clean-RGB/held-out quality. JSONL
ground-truth waypoint arrays were not fed to inference. The OOM happened before
any image inference, so even this annotated example was not processed.

The probe exited; GPU free memory returned to the original **2,833 / 1,032 /
1,032 MiB** values. No unrelated process was stopped. Environment, original
weights and failure evidence remain for reuse. No paid API or Docker job ran.
The production model server, original full inference example, paired adapter,
new native/phone flow and positive native-worker interrupt path remain unqualified.
Unit-injected interruption evidence is software-only. The plotted path in the
screenshot below remains an authored UI fixture, not output from this CUDA trial.

## Visual evidence — synthetic software tests only

The product UI was rendered with the disposable browser server; no user camera,
old phone session, root `image*.png` or native robot was used for these screenshots.

![Phone landscape UI, scripted synthetic camera, model unavailable](../../design/2026-11-11-query-dashboard/synthetic-unavailable-900.png)

[667px landscape](../../design/2026-11-11-query-dashboard/synthetic-unavailable-667.png),
[portrait](../../design/2026-11-11-query-dashboard/synthetic-unavailable-390.png),
[desktop unavailable](../../design/2026-11-11-query-dashboard/synthetic-unavailable-1440.png).

![UI response-rendering fixture, not learned-model output](../../design/2026-11-11-query-dashboard/ui-fixture-path-desktop.png)

The fixture trajectory is authored in the browser test and visibly identified
as **UI fixture · no model inference**. It never enters normal product behavior.
It establishes input/plot presentation, not following quality, model execution,
camera-to-world geometry or a room map. No model video exists for this phase.

## Verification and preserved failure

Final software verification: **273 Python tests, 76 browser scenarios and 8
scheduler tests PASS**; `make build` and isolated `make app-build` PASS.
The final documentation check is recorded in the dated handoff. An initial
full browser run passed 73/74 and failed one new assertion because the explicit
fixture disclosure appeared in two places and the test used a strict ambiguous
selector. The selector was corrected to target the source figure. The failed log
is retained as `runs/2026-11-11-query-dashboard/app-test-initial-failed.log`; it is
not erased or reclassified as a passing run.

A later prepared build failed all six then-existing Waypoints browser scenarios:
the newly added age clock used an unbound `performance.now` initializer, producing
actual `TypeError: Illegal invocation` and a blank task pane. Other 69 browser
scenarios passed. The initializer now invokes `performance.now()` inside a
closure. Failed logs, unique error summary and traces remain under
`app-test-age-render-failed.log`, `age-render-failure-summary.json` and
`age-render-failure/` in the ignored run directory. This prepared-build failure
never replaced the running phone bundle. Source-bound age now advances with
client monotonic time and an HTTP round-trip bound even when polling fails;
the browser regression exercises that disconnection.

The original upstream `reset` does not clear its instruction-token cache. The
wrapper explicitly clears that cache under its exclusive snapshot admission;
the original tokenizer/model/decision code is unchanged. A source-extracted
software guard test verifies that bound without claiming model inference.
The optional environment/weight setup and actual partial CUDA load are distinct
from these default tests; default tests never load these models or require GPU.

The [inventory](source-inventory.json) records final code/source/build hashes,
model assets, actual environment versions and the sanitized CUDA outcome. Full
tracebacks, process identity and original receipts remain in ignored run artifacts.

Final `make check`: **PASS**, 1,319 local link targets in 138 documents, 131 commit
subjects, Ruff and unstaged/staged whitespace. This does not close any failed
model-inference, quality, live-Follow or physical acceptance gate.

Assets are built into isolated `runs/2026-11-11-query-dashboard/static/`. The
running phone host/bundle, tunnel, pairing, durable Library and APK were not
replaced or restarted. No Docker container was started. No commit/push requested.
Original user images and `.gitignore` must remain unchanged. Exact source/build,
run logs and preservation hashes are retained in workspace artifacts; no keys
or private user-image fingerprints are published.

Remaining gates: genuine original/model-adapter execution, measured memory and
service time, actual camera/native/phone acceptance, continuous history/sampling,
target identity/loss behavior and reviewed autonomous controller. A usable
single-frame UI cannot close the full Follow requirement.
