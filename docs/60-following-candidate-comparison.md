# Following candidates: releases, interfaces and PuppyPi fit

Checked **2026-11-06**. This consolidates the candidates collected in this
research sequence, including LightNav, rather than claiming an exhaustive list
of every visual-following paper. **Research/source inspection, not integration.**
No new candidate was imported, loaded, benchmarked or connected to the app in
this collection. The existing phone deployment and stationary tracking guard
are unchanged. The user's USS-first selection remains in force; this survey
does not authorize a replacement algorithm.

Read the individual [LightNav](58-lightnav-research-and-puppypi-fit.md) and
[USS](59-uss-research-and-puppypi-fit.md) records for their complete method details.
The [collection report](research/2026-11-06-uss-alternatives/report.md) and
[source inventory](research/2026-11-06-uss-alternatives/source-inventory.json)
record actual source pins, fetched materials, hashes and execution limits.

## 1. Application decision

**USS has the closest modern prompt interface to our selected-object task, but
its original policy and checkpoint remain unavailable in the checked sources.**
That is an acquisition failure, not measured low accuracy, insufficient GPU or
an implementation bug in this project. A website checkout is not policy code.

**MiniCPM-RobotTrack is the most useful newly collected practical benchmark
candidate**, alongside LightNav. Its released RGB pipeline, smaller planner and
original forward/yaw controller option justify measuring it. They do not prove
better quality, Pi-only operation or support for an operator's exact mask.
VLX-Go provides another small released waypoint planner. These three inspected
interfaces are language-conditioned: replacing a selected mask with a generated
description would change target designation and require a reviewed design.

For explicit visual selection, **FAn is a released interaction/control baseline**,
but its original drone controller is unsuitable for direct PuppyPi reuse.
Offline EVT is a real segmentation-to-learned-control alternative; its original
colored scene representation, modified DEVA and recurrent policy must stay
together. It is not an interchangeable controller for an arbitrary Cutie mask.
OA-VAT adds instance references and occlusion recovery, with a substantial aerial
action-space mismatch and an unresolved checkpoint license.

These are selection recommendations inferred from inspected interfaces and
release evidence, not a new agreed implementation plan or a performance ranking.

## 2. Main comparison: what enters and leaves the actual method

“Spatial prompt” means the inspected original method accepts an operator's
point/box/mask as target designation. A model internally predicting a box does
not establish this interface. “RGB only” below describes perception input;
downstream robot controllers may require other measurements.

| Candidate | Target and observation input | Original output | Operator spatial designation | Main PuppyPi gap |
| --- | --- | --- | --- | --- |
| **LightNav-0** | Monocular RGB history + language | Ten absolute `(x,y,yaw)` poses in the chunk-start ego frame, decoded from RVQ tokens | Not verified in released server | Exact-instance binding; original ROS2 MPC needs capture-aligned odometry; new robot adapter |
| **USS** | RGB history + text, point, box or mask; prompt-specific trained policies | Ten ground-plane XY waypoints + target presence | **Yes in paper**; no released implementation verified | Original policy/weights missing; forward/lateral/yaw execution and loss behavior need review |
| **MiniCPM-RobotTrack** | Monocular RGB + instruction, visual history; original DINOv3/SigLIP extraction | Eight `(x,y,yaw)` waypoints, original controller can return base velocity | Not verified in inspected runtime | Exact-instance designation; full encoder/runtime assets; PuppyPi camera/gait transfer |
| **VLX-Go 1.0** | Monocular RGB history + instruction; DINOv3/SigLIP | Eight `(x,y,yaw)` waypoints and downstream action | No box/mask in inspected request schema | Exact-instance designation; controller/scaling/robot transfer; checkpoint-to-paper-stage mapping |
| **OmTrackVLA 0.6B** | Monocular video/history + instruction, cached visual features | Short-horizon waypoints | Not verified | Predecessor/control comparison; Habitat-dependent evaluation; less complete deployment inspection |
| **ReferTrack** | RGB + referring language, person catalog from original YOLO11x/ByteTrack path | Target reasoning and robot action through original policy | Not verified as operator box/mask input | Inspected catalog is person-only; required full specialist pipeline and robot execution |
| **Offline EVT / ECCV 2024** | RGB → modified DEVA/Grounded-SAM colored target/obstacle scene → recurrent policy | Two continuous normalized actions, denormalized to environment bounds | Text-seeded evaluation inspected; click-first interface not verified | Preserve scene representation, original CQL-SAC CNN/LSTM, action units and dependencies; license clarification |
| **FAn / Follow Anything** | RGB + text, image or click/box initialization; original SAM + AOT/DeAOT path | Tracked region and original visual-follow control | **Yes, released visual selection path** | Downward-facing drone control geometry is different from a front-facing quadruped |
| **OA-VAT + released DP branch** | RGB + instance references and tracker; diffusion branch receives current/predicted box | Aerial control; diffusion predicts short 3D action chunks for recovery | Box/reference conditioning exists; app-style one-mask enrollment not qualified | Drone axes/height, recovery motion, model availability for full stack, license and failure semantics |

Primary sources:
[LightNav source](https://github.com/lightorigins/LightNav-0),
[USS paper](https://arxiv.org/html/2606.25880v2),
[MiniCPM source](https://github.com/OpenBMB/MiniCPM-Robot/tree/main/MiniCPM-RobotTrack),
[VLX source](https://github.com/om-ai-lab/VLX-Go),
[OmTrackVLA source](https://github.com/om-ai-lab/OmTrackVLA),
[ReferTrack source](https://github.com/MedlarTea/referTrack),
[Offline EVT source](https://github.com/wukui-muc/Offline_RL_Active_Tracking),
[FAn source](https://github.com/alaamaalouf/FollowAnything),
[OA-VAT source](https://github.com/SHWplus/OA-VAT).

## 3. Release and acquisition evidence

“Public weight metadata verified” means the model manifest was fetched, including
revision, file size and upstream LFS digest. It does **not** mean the tensor was
downloaded, its digest independently recomputed, the model loaded or inference
completed. Decimal file sizes are storage sizes, not RAM/VRAM requirements.

| Candidate | Original source acquired locally | Trained weights / actual local state | License evidence and remaining scope |
| --- | --- | --- | --- |
| LightNav | Yes, pinned source | [Official checkpoint](https://huggingface.co/LightOriginsHQ/LightNav-0); ~9.70 GB main tensor; metadata/config only | Source/model declarations in [individual record](58-lightnav-research-and-puppypi-fit.md); preserve component licenses |
| USS | **Author website only**, not policy | No verified original policy checkpoint | No policy license verified; release gate FAIL |
| MiniCPM | Yes, sparse pinned original source | [Official checkpoint](https://huggingface.co/openbmb/MiniCPM-RobotTrack); ~0.93 GB main tensor; metadata/config/card only; additional encoders needed | Code and model declare Apache-2.0; DINOv3/SigLIP and other dependencies need separate terms/assets |
| VLX-Go | Yes, sparse pinned original source | [Official checkpoint](https://huggingface.co/omlab/VLX-Go-1.0); ~1.24 GB main tensor; metadata/config/card only; additional encoders needed | Code Apache-2.0; HF model license field absent in fetched metadata, so weight terms not established by the code license |
| OmTrackVLA | Yes, sparse original source | [Official checkpoint](https://huggingface.co/omlab/OmTrackVLA-0.6B); ~1.24 GB safetensors export; metadata only | Model metadata declares MIT; root README mentions Apache-2.0 but no root LICENSE found in inspected tree; reconcile before reuse/redistribution |
| ReferTrack | Yes, pinned source | [Official checkpoint](https://huggingface.co/hjyeee/ReferTrack-Qwen3-4B); ~8.18 GB main file; metadata only | See earlier source inventory; full detector/backbone/model terms remain distinct |
| Offline EVT | Yes, sparse pinned original source | **2,731,251-byte original policy file acquired** from `trained_models/`; not deserialized or run; DEVA/SAM/GroundingDINO weights not prepared | Nested DEVA CC-BY-NC-SA-4.0; no root policy/checkpoint license found; clarification required |
| FAn | Yes, pinned source | Model prerequisites described in original repo; no newly verified complete weight set or inference | Main file MIT header; nested model/framework licenses separate |
| OA-VAT | Yes, sparse pinned original source | [Released DP checkpoint](https://huggingface.co/Harry2222/follow-dp-unrealcv); ~4.38 GB; metadata/card only; not a complete stack snapshot | HF card explicitly leaves weight license undecided; root license not found; nested DP MIT does not license the whole release |

All nine remain **unverified as complete PuppyPi Follow implementations**. Sparse
checkouts contain selected inspected files, not necessarily every dependency.
The newly acquired Offline EVT policy is a genuine upstream weight artifact;
its presence alone cannot establish loading, quality or a runnable environment.

## 4. Runtime and hardware: compare equivalent measurements

| Candidate | Published/official speed evidence | Hardware and measurement limits | Pi-only conclusion |
| --- | --- | --- | --- |
| LightNav | Author short BF16 replay: median 268 ms (~3.7 Hz); FP8 server example: 178 ms (~5.6 Hz); separate deployment claims ~4.5–4.8 Hz | Jetson Thor examples and different precision/deployment profiles; upstream vLLM guidance ~15 GB VRAM, recommends 24 GB; **not our phone loop** | No Pi-only evidence |
| USS | Main language policy 57 FPS; separate point/mask/box rows 68/72/65 FPS | RTX 4090; modalities/configurations differ; no locally reproducible original release | No Pi-only evidence |
| MiniCPM | Official guide claims 5+ FPS and ~180 ms end-to-end | Go2 EDU deployment specifies **Jetson Orin NX 16 GB**, optimized vision/TensorRT/CUDA path; not an ordinary Go2/Pi CPU result | No Pi-only evidence |
| VLX-Go | No numerical realtime result verified in inspected source/paper for the released checkpoint | Small ~0.6B planner still requires both vision encoders; full pipeline must be timed | No Pi-only evidence |
| OmTrackVLA | No verified full-runtime timing in this inspection | Planner size excludes runtime/vision costs; no independent execution | No Pi-only evidence |
| ReferTrack | No reproduced timing in this project | Qwen3-4B plus detector/catalog and remaining pipeline; tensor size is not a VRAM budget | No Pi-only evidence |
| Offline EVT | No qualified numeric throughput extracted in this inspection | Paper's robot experiment uses host **RTX A3000** over Wi-Fi; original evaluation explicitly uses CUDA; policy-only timing would omit segmentation | No Pi-only evidence |
| FAn | Author reports approximately 6–20 FPS, 6–8 GB GPU memory | Original model/profile and drone deployment; not current SAM2/Cutie or measured PuppyPi latency | No Pi-only evidence |
| OA-VAT | NVIDIA GPU recommended; no qualified complete-stack FPS verified here | Detector, DINOv3, ORTrack and optional diffusion/recovery have different costs | No Pi-only evidence |

Sources: [LightNav deployment source](https://github.com/lightorigins/LightNav-0),
[USS results](https://arxiv.org/html/2606.25880v2),
[MiniCPM guide](https://openbmb.cn/docs/en/guides/minicpm-robot/minicpm-robottrack),
[MiniCPM deployment prerequisites](https://openbmb.cn/docs/en/guides/minicpm-robot/minicpm-robottrack/deploy),
[Offline EVT paper](https://arxiv.org/html/2404.09857v2),
[FAn paper](https://arxiv.org/abs/2308.05737),
[OA-VAT prerequisites](https://github.com/SHWplus/OA-VAT).

These numbers do not measure phone → tunnel → host → inference → safety admission
→ gait ACK → rendered response → phone paint. A 57 FPS policy and a 5 Hz policy
may both coexist with a slower display/control loop. Measure source-time progress,
initialization, sustained service time, delivered cadence, source age P50/P95,
replacement count, loss/recovery, expiry and actual motion separately.

## 5. Published task quality, without an invented universal ranking

Values below are author-reported percentages. STT/DT/AT mean single-target,
distracted and ambiguous tracking in the EVT-Bench protocol used by the cited
tables. They are episode/trajectory measures, **not detector accuracy**, calibrated
identity probabilities or expected PuppyPi physical success.

| Method / reported configuration | STT SR / TR / CR | DT SR / TR / CR | AT SR / TR / CR | Provenance / comparability limit |
| --- | --- | --- | --- | --- |
| LightNav-0, monocular | **91.7 / 87.7 / 1.87** | **82.6 / 80.1 / 4.62** | Not in cited table | LightNav v2 Table VIII; author result, not paired with USS here |
| ReferTrack | 89.4 / 92.5 / 1.60 | 73.3 / 81.8 / 7.60 | 74.1 / 85.7 / 7.70 | ReferTrack paper/README; task-specific catalog |
| MiniCPM-RobotTrack | 84.1 / 89.8 / 3.0 | 53.2 / 73.4 / 13.6 | 58.0 / 80.4 / 9.0 | Original root README table; release/profile must be tied to evaluator before comparison |
| OmTrackVLA, as listed in MiniCPM table | 81.4 / 82.8 / 5.1 | 41.5 / 58.8 / 11.3 | 60.0 / 73.9 / 7.6 | Cross-paper reference row; not independently reproduced or guaranteed to match current checkpoint revision |
| VLX-Go, README snapshot | 85.42 / 94.08 / 6.55 | Not combined here | Not combined here | README STT; released checkpoint's exact mapping to final paper stage unverified |
| USS, language, **three views** | 70.8 / 72.1 / 3.13 | 49.8 / 54.6 / 9.89 | 34.2 / 35.8 / 28.2 | USS v2 Table 2; different camera configuration from monocular rows |
| USS, box prompt, **three views** | 86.7 / 92.2 / 2.73 | 83.6 / 81.5 / 2.93 | Not given here | Spatial-prompt experiment, visible target initialization; different prompt/policy/protocol |
| USS, box prompt, **one view** | Not given here | 78.1 / 76.3 / 3.10 | Not given here | Separate view-count ablation, not a replacement for all main-table results |

Sources: [LightNav v2 Table VIII](https://arxiv.org/html/2608.30935v2#S6.T8),
[ReferTrack paper](https://arxiv.org/abs/2607.20061),
[MiniCPM original benchmark table](https://github.com/OpenBMB/MiniCPM-Robot),
[VLX-Go README](https://github.com/om-ai-lab/VLX-Go),
[VLX-Go paper](https://arxiv.org/html/2610.19361v2),
[USS v2](https://arxiv.org/html/2606.25880v2).

VLX-Go's paper separately reports DT SR **55.80%** after its multi-stage recipe
and **58.22%** after preliminary on-policy refinement. Do not merge the latter
with the README STT row and present it as one verified released-checkpoint run.
MiniCPM's guide also expands the task abbreviations differently from the standard
single/distracted/ambiguous definitions; use the original benchmark/evaluator,
not the conflicting shorthand, when reproducing results.

FAn, Offline EVT and OA-VAT use different experiments/task definitions in the
collected materials. Blank entries are intentional: converting their results to
this table without a shared evaluator would invent comparability. No verified
direct LightNav-versus-USS experiment was found in the earlier scoped check.

## 6. What happens when the person leaves the frame?

| Method / family | Actual relevant mechanism | What remains unproven or incompatible |
| --- | --- | --- |
| LightNav | Temporal context, predicted trajectory and target-visible signal | Inspected MPC does not use parsed visibility as a general stop gate; history does not guarantee exact-instance reacquisition |
| USS | Temporal memory, presence output, optional previous-waypoint reuse below presence threshold | Continuing an old plan conflicts with current stop-on-loss expectations; no executable released recovery policy to test |
| MiniCPM / VLX / OmTrack | Learned history-conditioned waypoint prediction | No independently verified bounded-loss/identity-recovery contract; motion proposals must not become authority merely because history exists |
| ReferTrack | Referring reasoning plus detected/tracked person catalog | Detector/catalog loss and wrong-person recovery still require paired evaluation; person identity is not an arbitrary-object guarantee |
| FAn | Original tracker and redetection pipeline | Re-detection quality and drone-to-front-camera transfer must be tested; cannot substitute our SAM/Cutie and retain unchanged FAn claims |
| Offline EVT | Original recurrent policy consumes target/obstacle segmentation through time | Recurrent memory alone does not certify arbitrary out-of-view identity recovery or obstacle safety on PuppyPi |
| OA-VAT | Explicit detector/reference reacquisition plus diffusion repositioning branch | Real mechanism, but aerial recovery motion changes the safety contract; source also contains defaults/substitutions that must not silently enter our supported path |

OA-VAT's inspected recovery source creates a centered 20%-size box when no
predicted box is supplied. Its loader can return `None` on errors and selects
CUDA/CPU automatically. These are concrete upstream semantics, **not behavior
we ran or adopted**. Our explicit-input/no-fallback contract would need a reviewed
adapter/patch plan. The Tello conversion maps 3D motion into forward/vertical/yaw
commands and even uses asymmetric yaw scaling; it is not a PuppyPi velocity API.

None of these papers establishes “person exits any edge → robot always finds the
same person again.” Distinguish short out-of-view continuation, occlusion recovery,
same-instance reacquisition and long-term global search. No selected algorithm
has passed that complete requirement in our app.

## 7. Controllers and watchlist: different roles, not interchangeable models

| Item | Collected evidence | Role / reason it does not replace a released USS policy |
| --- | --- | --- |
| **ViSP v3.7** | Original source acquired; original numerical Pioneer simulation executed in earlier work | Established visual servo framework, no trained following policy. Requires valid features/interaction/range assumptions; arbitrary-mask translation remains unresolved |
| **Nav2 following / opennav_following** | Jazzy source acquired and inspected; not executed | Consumes target pose/TF rather than an RGB mask. Localization/pose supply is a missing stage, not something Nav2 infers from our video |
| **TrackVLA** | Original source acquired; inspected public evaluation includes baseline/dependency paths; original policy/checkpoint not qualified | Important learned EVT baseline; a runnable baseline is not evidence of released trained policy execution |
| **CoMaTrack** | [Paper](https://arxiv.org/abs/2603.22846) fetched | Broader sensing/deployment footprint; inspected Go2 setup includes four RGB cameras and LiDAR; reusable policy release not verified |
| **CST-WM** | [Paper](https://arxiv.org/abs/2609.06302) and [author repo](https://github.com/junyi2005/cst-wm) materials inspected earlier | Inspected release is a project page, not runnable policy/weights |
| **VP-EVT / OccEVTBench** | [Paper](https://arxiv.org/abs/2610.21999) fetched | Relevant occlusion task/protocol; original reusable release not verified in this collection |
| **TRACE** | [Paper v2](https://arxiv.org/html/2610.41275v2) fetched | Evaluator/safety comparison context; not automatically another runnable following checkpoint |
| **OP-Follower** | [Author project](https://op-follower.github.io/) fetched | Relevant delay-aware person following and IBVS–NMPC; no implementation link verified on inspected page |

Earlier acquisition details:
[initial source audit](research/2026-11-06-target-following/report.md),
[SOTA materials](research/2026-11-06-follow-sota/report.md),
[fresh USS release audit](research/2026-11-06-uss-release-check/report.md).
“Release not verified” is scoped to checked sources and date; it is not proof
that private code, an unindexed release or a later publication cannot exist.

## 8. Proposed next experiment, pending an explicit method decision

The comparison favors **two complementary evaluation axes**:

1. **Practical monocular learned following:** original MiniCPM RGB pipeline versus
   original LightNav, with VLX-Go as an additional small-planner comparison.
   Use released checkpoints first; do not presume PuppyPi retraining is required.
   Keep language target designation explicit. Benchmark full encoders and startup,
   not a cached-feature or planner-only shortcut labeled end-to-end.
2. **Exact visual designation:** retain USS acquisition as blocked until original
   code/weights appear. Compare FAn or full Offline EVT only as separately agreed
   methods with their actual prompt/scene/control assumptions. Do not claim that
   attaching a box-to-text prompt to a language model preserves USS semantics.

Before implementation: settle source/weight licenses, exact checkpoint/profile,
target binding, action frames/units and loss policy. Then run original examples
and paired project adapters without motion. Only after that review simulator
authority, watchdogs, overload, held-out identity/occlusion and phone/robot gates.

The supported execution path for every new candidate is currently **absent**:
no new `make follow-*` command, worker, API, autonomous controller or feature
acceptance result is delivered by this survey. Original USS acquisition remains
FAIL. Documentation and source collection are complete within the stated scope;
model execution, quality and application integration remain unverified.
