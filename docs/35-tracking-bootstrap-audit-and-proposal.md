# Tracking startup audit and freshness-first proposal

**Subsequent implementation:** the user later requested the general AGENTS rule and
implementation. [Explicit experimental v3](36-tracking-direct-handoff.md) is now
implemented; [all three actual runs](research/2026-11-03-tracking-handoff/report.md)
entered live and subsequently failed the unchanged steady gap gate. The audit,
diagnostics and original proposal below are preserved as the pre-implementation
record. Their prior pending-approval status is no longer the current authorization
state; the quality/continuous-tracking gates remain unpassed.

Date: 2026-11-03. Audited application revision: `fd828ce`.
Status: **audit and diagnostic research complete; production repair NOT implemented**.
The current Gazebo tracking gate remains **OPEN / FAIL**. This document proposes a
method revision for review; it does not replace the accepted v2 design or authorize
changing its temporal thresholds. No paid API, GPU, live robot or Docker was used
for this audit. The original failure remains preserved.

## Conclusion

The recorded failure comes from the project-owned startup scheduler, not an
exception raised by SAM/Cutie. Original inference executed, but the startup bridge
advanced through captured time more slowly than wall time. Its ten-second cutoff
stopped the session before it could enter the existing latest-frame live phase.
A bounded queue and a cutoff prevent unbounded work; they do not make this startup
strategy meet its live-tracking requirement.

Improvement is plausible without replacing either model: evaluate an explicit
**approved-anchor → newest-frame handoff**, then retain latest-only live admission.
The original Cutie implementation accepts this call sequence. Quality under larger
capture gaps is not established; a new, frozen temporal profile needs evaluation
and approval before becoming a supported application path. Adding GPU capacity,
increasing a timeout, or simply lowering an FPS label is not the proposed repair.

## Evidence and exact execution path

Requirement: an operator selects a target on a frozen frame; original SAM generates
its mask; the operator approves it; original Cutie tracks subsequent real inputs;
the app shows each output on its actual processed image with bounded age and work.

| Link | Actual implementation / evidence |
| --- | --- |
| Runtime | Gazebo observation opt-in; `.venv-dev` host and separate CPU `.venv-tracking` worker |
| Input | Native Gazebo RGB from an authored furnished room; 960×720; source/session/capture clock recorded |
| Pin/approve | `TrackingConsole` → tracking API → `TrackingService.pin/prompts/start`; actual operator box and selected SAM candidate |
| SAM | `TrackingModels.preview` → pinned `SAM2ImagePredictor.set_image/predict`; original tiny checkpoint |
| Feed | `TrackingFeed.offer/loop`: rate gate → latest raw mailbox → PNG/SQLite writer |
| Initialization | `TrackingRunner._initialize`: new original `InferenceCore`, exact approved mask on its original anchor |
| Startup | `FrameInbox.claim` → `select_frame`: newest retained frame within 0.6 s of the preceding processed capture |
| Live transition | `FrameInbox.completed`: claimed frame was head AND result age ≤1 s |
| Failure | `TrackingRunner._advance/_publish`: still in bootstrap beyond 10 s → `TRACKING_CATCHUP_EXCEEDED` |
| User result | Historical paired masks and explicit terminal failure; no robot-following command or identity confirmation |

Source files: [scheduler](../teach_and_find/tracking/schedule.py),
[inbox](../teach_and_find/tracking/frames.py),
[service/feed](../teach_and_find/tracking/service.py),
[worker](../teach_and_find/tracking/worker.py),
[original-model adapter](../teach_and_find/tracking/models.py).
See the [prior v2 contract](28-live-stream-scheduling.md) and
[actual Mission Console run](research/2026-11-03-mission-console/report.md).

**Count correction:** the recorded 19 outputs include sequence 0, the initialization
anchor: **1 anchor + 18 subsequent observations**, not 19 future-frame outputs.
This corrects the prior report wording without changing historical raw evidence.

![Measured processing time versus accumulated evidence age](research/2026-11-03-tracking-bootstrap-audit/timing.png)

| Recorded quantity | Value | Interpretation |
| --- | --- | --- |
| SAM preview | 1.026 s, three candidates | One initial prompt operation; separate from per-frame propagation |
| Cutie adapter step | median 0.437 s; range 0.325–0.653 s | Includes adapter tensor work and original inference, not full app latency |
| Time between publications | median 0.516 s | Includes scheduling, image loading, model work and persistence |
| Capture-time advance per output | median 0.405 s | How quickly the worker progressed along recorded source time |
| First → last publication | 9.947 s elapsed | 18 inter-output intervals, about 1.81 outputs/s over this interval |
| First → last processed capture | 7.614 s elapsed | Source timeline advanced less than wall time |
| Result age at publication | 2.753 → 5.087 s | Accumulated lag grew by 2.333 s |
| Phase | bootstrap throughout | The latest-only live phase never became active |

Exact derivation: `age = publication_time − capture_time`.
Across this trace, `age_change = 9.947 − 7.614 = 2.333 seconds`.
The median model step did not need to grow for evidence age to grow.
[Per-output trace and original artifact hash](research/2026-11-03-tracking-bootstrap-audit/trace-metrics.json).

The configured offer rate is a ceiling of 5 Hz, not proof of 5 admitted frames/s.
The retained 41 source records have a median inter-capture gap of approximately
0.315 s. Two such gaps can exceed the allowed 0.6 s hop, limiting opportunities to
skip forward. The exact selection depends on individual timestamps, not this median.
The final original run overlapped other host tests: these values explain that run,
not isolated CPU capacity or the speed advertised by a paper.

## Audit findings

| Finding | Severity / evidence | Consequence |
| --- | --- | --- |
| Startup requires catching an advancing head without a demonstrated service-rate margin | Critical; actual repeated failure | A perfectly bounded live inbox is irrelevant while startup cannot reach it |
| Anchor accumulates age during SAM, operator review and seed initialization | High; first published seed already 2.753 s old | “Just use latest” cannot preserve the current 0.6 s initial-gap contract |
| Gap limit is custom, not an upstream temporal guarantee | High; config and original `InferenceCore.step` inspected | Neither 0.6 s nor a larger replacement value is a proven accuracy envelope |
| Existing scheduling tests mostly establish bounds and individual selection decisions | High; `tests/perception/test_tracking_schedule.py` | They do not establish sustained startup feasibility for real arrival/service distributions |
| Live gap and output-age failures remain possible after startup | High; source audit | A slow single call or storage stall cannot be repaired by dropping waiting frames alone |
| Catch-up deadline uses wall time | Medium; `time.time()` in worker | Host clock steps can alter elapsed deadline behavior; no clock-step failure was observed in this run |
| Profile equality compares literal source-path strings | Medium; preserved first attempt | Equivalent relative/absolute paths caused explicit launch rejection; source/config identity needs canonical comparison without weakening hash validation |
| Previous timing/count explanation conflated model-only throughput and full output count | Reporting correction | 1/0.437 ≈2.29 model calls/s is not measured app FPS; 19 includes the seed |

The mask on an old image must never be moved onto a newer image for apparent
responsiveness. An empty/nonempty mask is also not a reliable identity-quality
certificate. No evidence in this audit proves the complete adapter is bug-free;
it identifies the actual terminal condition and checks the relevant upstream calls.

## What the original research and source support

The [Cutie CVPR 2024 paper](https://openaccess.thecvf.com/content/CVPR2024/papers/Cheng_Putting_the_Object_Back_into_Video_Object_Segmentation_CVPR_2024_paper.pdf)
uses a supplied first-frame mask and subsequent inference with object/pixel memory.
Its reported speed measurements use a V100 and cannot be transferred to this CPU
app. Its inference section updates memory every r-th processed frame (default five)
and describes 480-pixel shorter-edge evaluation. These facts motivate examining
sampling and memory cadence separately, not changing thresholds blindly.

Pinned [author implementation](https://github.com/hkchengrex/Cutie/tree/ec5cdd4cf16f75c73ad785a2f96fb97dbad4125a), MIT:

- `scripting_demo.py` calls `InferenceCore.step(image, mask, objects=...)` first,
  then `step(image)` and `output_prob_to_mask`. Our adapter invokes these originals.
- `cutie/inference/inference_core.py:172` accepts no capture timestamp. It advances
  `curr_ti` per call; memory and sensory update schedules use that processed index.
  Therefore lower/adaptive sampling changes memory cadence in wall-clock seconds.
- The upstream `max_internal_size` path resizes input and restores output geometry;
  the current adapter uses 480. A 320 experiment would be a disclosed profile change,
  not an equivalent implementation justified solely by speed.
- `cutie/inference/data/burst_video_reader.py` supports frame subsampling. That is
  evidence of supported dataset mechanics, not proof of arbitrary live-gap quality.

Pinned [SAM 2 source](https://github.com/facebookresearch/sam2/tree/2b90b9f5ceec907a1c18123530e92e794ad901a4), Apache-2.0 for the relevant predictor:
the image predictor produces masks on the supplied raster. Reusing prompt coordinates
or its mask on a different live image is not a valid substitute for propagation.

[GStreamer appsink documentation](https://gstreamer.freedesktop.org/documentation/app/appsink.html)
describes bounded queues and dropping old buffers. This supports a transport design
pattern, not Cutie quality or a claim that PuppyPi uses GStreamer. Replacing HTTP
transport with GStreamer would not itself remove this startup dependency.

Actual paper/docs were downloaded under
`runs/tracking-bootstrap-audit-2026-11-03/materials`; the PDF methods/inference and
experiment sections were inspected after local text extraction. The browser PDF
fetch failed with 403, but the separately recorded direct download succeeded.
Existing clean author checkouts were reused at their pinned revisions in
`runs/interactive-tracking-research-2026-11-02/{sam2,cutie}`; no source was invented,
re-cloned at a different revision or patched. Source URLs, revisions, licenses,
inspected-file hashes and download hashes are recorded in the
[source manifest](research/2026-11-03-tracking-bootstrap-audit/source-manifest.json) and
[material manifest](research/2026-11-03-tracking-bootstrap-audit/materials-manifest.json).
Existing upstream-example/paired integration evidence is retained in
[the previous executed tracking study](research/2026-11-02-tracking-freshness/report.md).

## New executed diagnostic: original Cutie with sparse inputs

This is an **offline experiment**, not a changed app scheduler. It uses the same
recorded approved SAM mask and exact Gazebo input images. The original Cutie model
and configuration are reused on CPU; each branch receives a fresh `InferenceCore`.
No new SAM prompt, simulator object label, motion oracle or substitute model is used.

- Reference branch: original Cutie processes all 12 retained inputs through the
  largest selected gap. These are admitted tracking inputs, not every raw camera frame.
- Sparse branches: initialize on the original anchor/mask; then call original
  `step` on one later actual image. Each branch resets state independently.
- Comparison: binary-mask IoU against the reference branch at the same image.
  The reference is another model output, **not ground truth**. The NumPy IoU
  calculation was independently checked by invoking the pinned official DAVIS
  `db_eval_iou` on the same saved masks; all four values matched. This is executed
  metric reuse, not execution of the full DAVIS benchmark.
  [Actual metric cross-check](research/2026-11-03-tracking-bootstrap-audit/original-metric-check.json).

| Actual anchor-to-image gap | Mask agreement IoU | Meaning |
| --- | --- | --- |
| 0.482 s | 1.0000 | Both branches use the same two inputs here; not an independent quality result |
| 0.886 s | 0.9984 | Small output difference on this recorded view |
| 1.898 s | 0.9989 | Original inference executes across this gap |
| 3.891 s | 0.9946 | Promising for this low-change view only |

![Actual original-Cutie output comparison; no ground-truth accuracy claim](research/2026-11-03-tracking-bootstrap-audit/sampling.png)

[Raw inputs/hashes, configuration, timings and results](research/2026-11-03-tracking-bootstrap-audit/sampling-probe.json).
The locally retained reproducer is `runs/tracking-bootstrap-audit-2026-11-03/probe.py`:

```bash
PYTHONPATH=. CUDA_VISIBLE_DEVICES=-1 .venv-tracking/bin/python \
  runs/tracking-bootstrap-audit-2026-11-03/probe.py
```

This low-change scene cannot establish tolerance to rapid motion, occlusion,
distractors, small targets or camera rotation. It does not validate a 3.9-second
production limit. The earlier moving-image diagnostic already showed materially
lower agreement (mean 0.902). Both results must remain visible; selecting only the
favorable scene would be invalid. No held-out J/F or identity result was measured.

## Proposed revision for review

Keep SAM 2.1 tiny, Cutie base-mega, the exact approved seed and upstream inference.
Evaluate a new **explicit experimental profile**, preserving v2 histories and its
unmet 5 FPS/five-minute gate. Do not modify the current 0.6/1/10-second budgets
in place or silently switch profiles when a run fails.

### Before and after: viewable without Mermaid

![Current and proposed tracking architecture; the proposal is not implemented](research/2026-11-03-tracking-bootstrap-audit/architecture-before-after.png)

This is an authored explanatory diagram, not execution evidence. The PNG can be
opened directly in an image viewer; no Mermaid renderer is required.

| Responsibility | Current architecture | Proposed architecture |
| --- | --- | --- |
| Camera, manual control and Stop | Independent from model inference | Remain independent; a slow model cannot hold motion authority |
| SAM and target approval | Original SAM on the pinned image; operator chooses the mask | Unchanged |
| Cutie initialization | Original approved mask on the original image | Unchanged; never paste the old mask onto a new image |
| Transition to current observations | Process retained history until the head is reached | Infer on the newest actual image if its gap is within a separately evaluated startup envelope |
| Startup failure | Cannot catch up within 10 s → terminal failure | Unsupported initial gap or stale output → explicit cannot-start/failure; no automatic target replacement |
| Live workload | Latest-only, but only after catching up | Latest-only after the evaluated direct handoff |
| Presentation | Pair each mask with its actual processed source image | Unchanged; never imply a delayed mask belongs to the live camera image |

The new path changes **input selection and startup lifecycle**, not the model
architecture. It must be a separate explicit profile because its initial temporal
assumptions differ from v2. A successful latest-only queue alone does not validate
tracking quality or the full application.

### Worked example: 0.44 seconds per model call

**Illustrative timing only, not an additional measurement or promised latency.**
Assume initialization finishes at t=1.90 s, source images are available at the
shown selection times, each later model call takes exactly 0.44 s, and transport,
image loading, persistence and display costs are omitted. The actual pipeline has
those costs and irregular camera arrivals; its latency will differ.

| Time | Proposed action | Correct displayed evidence |
| --- | --- | --- |
| 0.00 s | Pin image A; SAM/approval/seed work starts | A is the selection anchor, not a current tracking result |
| 1.90 s | Seed initialization is complete; check the startup gap, then process the newest image B captured at 1.90 s | Do not display A's mask on B |
| 1.90–2.34 s | Camera replaces the pending image while Cutie processes B | No FIFO of all intervening frames |
| 2.34 s | Publish B's newly inferred mask; take newest image C captured at 2.34 s | B + B's mask, approximately 0.44 s old in this idealized example |
| 2.78 s | Publish C's newly inferred mask; take the newest available image | C + C's mask, approximately 0.44 s old under the same assumptions |

Intermediate unprocessed frames are discarded, so their processing time is not
added to an ever-growing queue. In real operation, result age also includes source
age at selection and all other pipeline stages. The raw camera can continue to
update separately from the slower, explicitly timestamped tracking evidence.

**Critical condition:** the initial 1.90 s gap in this example exceeds the current
0.6 s contract. The example is feasible only if a new initial-gap profile is
approved and validated; it is not permission to bypass the existing guard. The
current design attempts intermediate propagation instead and can fail to catch up.
The proposed design must fail explicitly if its validated envelope is unavailable.

There is one pending frame at the model boundary, plus separately bounded upstream
capture/writer resources. This is not a claim of one total buffered image across
the entire system. Low delivered FPS, bounded latency and segmentation/identity
quality remain separate measurements.

### Proposed invariants


1. Separate the initial anchor-to-live handoff envelope from steady-state sampling.
   Both need empirical validation; the new probe supports running that evaluation,
   not deploying arbitrary gaps. Original model propagation handles the new image;
   no seed mask is pasted onto it.
2. Replace startup replay catch-up with one evaluated direct handoff. Keep latest-only
   admission afterward. Fail before starting when the selected profile cannot
   support the anchor age; do not automatically reacquire a different object.
3. Keep admission bounds at every boundary: one pending raw capture, one writer in
   flight, one pending model frame, one model call in flight. These are distinct
   resources, not one total buffered image. Expired evidence remains historical.
4. Keep source capture clocks for age/gap; use monotonic time for local deadlines.
   Record model load/warmup, pin, prompt, approval, seed, read/decode, model execution,
   write/commit and paint stages so a model-only timing is never presented as latency.
5. A requested low-rate CPU operating profile must be explicitly separate from
   the original 5 FPS requirement. “Fresh output at reduced FPS” is a useful new
   acceptance target only if accepted; it does not close the original failed gate.
6. UI distinguishes initializing, live, delayed and failed. Stop/generation changes
   revoke publication. No automatic motion, implicit rearm or restart after failure.

| Alternative | Assessment |
| --- | --- |
| Keep current startup and optimize original execution | Valid comparison arm; may work if a measured service margin exists, but retains the catch-up dependency |
| Proposed direct handoff + latest-only | Recommended research arm; original inference reused, startup/steady gap quality must be evaluated |
| Compute tentative propagation while user reviews SAM | Secondary arm only; candidate changes invalidate state, additional work/lifecycle complexity, and requires revising approval semantics |
| Lower internal size / use explicit GPU | Separate performance/quality arms; no automatic CPU/GPU fallback or claim that speed alone repairs correctness |
| Increase timeout, enlarge history, ignore stale results | Rejected as the primary repair; can conceal the same failure |
| Replace tracker or automatically re-detect | Not selected; changes the agreed mechanism/identity problem and needs its own research review |

## Implementation plan and acceptance gates (not yet executed)

**Stage 1 — Measurement and reproducible boundaries.** Retain this failed trace,
add regression scenarios using recorded arrival/service distributions, slow I/O,
clock discontinuity, cancellation during seed/inference, source changes and missing
models. Separate unloaded and concurrent host runs. Canonicalize validated source
configuration without bypassing revision/checkpoint hashes. No quality claim yet.

**Stage 2 — Frozen offline comparison.** Before another model sweep, register
separate development and held-out clips covering stationary scenes, moving objects,
rapid camera motion, occlusion/reappearance, look-alikes and lost targets. Evaluate
startup gap candidates 0.6/1/2/4 s and steady-state sampling separately. These are
experiment inputs, not production defaults. Keep original size/checkpoint/memory
settings fixed first. Preserve failed sparse branches as failures.

Use the pinned [official DAVIS evaluator](https://github.com/davisvideochallenge/davis2017-evaluation/tree/ac7c43fca936f9722837b7fbd337d284ba37004b)
(BSD-3-Clause) with separately licensed ground-truth masks for J/F,
plus explicit identity-switch/lost-target annotations where relevant. The original
`evaluation_method.py` reuses existing result CSVs; each evaluated run must use a
new source/profile/input-hashed results directory to avoid stale scores. The dataset
license, local data availability and split manifest remain preflight gates; source
code availability does not establish licensed dataset acquisition. Dense-versus-
sparse agreement is only diagnostic. A proposed non-inferiority criterion is ≤2
J&F points degradation with a reported uncertainty interval and no increase in
false target switches on held-out clips; review/freeze this criterion and an absolute
quality floor before qualification. Neither threshold is measured as passed here.

**Stage 3 — Explicit v3 experiment after method approval.** Implement policy/lifecycle
changes behind a new profile; retain source/mask binding and original model calls.
Freeze the initial and steady gap limits from the approved evaluation, not the
single favorable Gazebo clip. Source/dependency failures must stay terminal.

**Stage 4 — Actual app acceptance.** Run at least five minutes with host-only and
concurrent workloads, then test tunnel/physical phone separately. Measure pending
bounds, replacements, initial handoff success, per-stage p50/p95/max, result age,
output FPS, capture gaps, memory/CPU/storage and errors. A 30-minute soak checks
retention/restart resource bounds. Do not hide startup failures in FPS averages.

- Existing 5 FPS gate remains FAIL unless its original full criteria pass.
- Proposed reduced-rate gate: fresh host-publication output within the existing
  one-second age budget, bounded live pending work, and no positive age drift across
  fixed early/middle/late windows; report missing intervals/failures rather than
  filtering them. Required delivered rate must be agreed and frozen separately.
- Test explicit expiry of a single slow inference; no arbitrary extension of age
  budget, forced success, automatic re-selection or future-mask interpolation.
- Verify the failed/missing model path, Stop during native inference, disconnect,
  worker restart and an expired initial anchor through the actual UI.
- Quality, runtime stability, throughput and physical evidence are separate gates.
  Passing one cannot promote the others or close the broader capability incident.

## Work performed in this audit

Read the actual source, retained SQLite/frame trace, relevant contracts and tests;
verified clean pinned upstream revisions; fetched/read primary materials; ran the
original CPU inference diagnostic; generated and inspected trace/mask figures.
Production code, sampling policy and acceptance thresholds were not changed.
No new API calls, Docker containers, background workers or physical actuation.
`make check` is required for these documentation/evidence changes; this audit does
not claim another full app test or repaired live tracking run.
