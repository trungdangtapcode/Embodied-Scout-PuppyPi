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

The later [parameter/resource and checkpoint audit](research/2026-11-06-follow-resources/report.md)
adds whole-pipeline counts, download sizes, runtime-memory evidence and required
dependency-weight gates. A published planner checkpoint alone does not qualify
the complete pipeline for implementation.

## 0. Consolidated view ordered by published DT success

Added **2026-11-07** to keep the chat summary in the repository. Further
original-source investigation of the two shortlisted smaller models is in
[MiniCPM/VLX-Go assessment](61-minicpm-vlx-go-puppypi-assessment.md).

This sorts descriptive published DT values within the collected candidate set.
It is not a common-checkpoint reproduction, an overall quality score or a
deployment ranking. Unranked methods have different/missing conditions rather
than zero performance. GB is selected weight-file storage, not runtime memory.

| DT order | Method / source scope | DT SR ↑ | STT SR ↑ | AT SR ↑ | Parameter/configuration and selected storage | Runtime memory evidence | Checkpoint/application gate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | **LightNav** | **82.60%** | **91.70%** | Not reported | ~4.848B stored elements; **9.70 GB** main tensor | Author ~15 GB VRAM; recommends 24 GB GPU | Original policy/RVQ released; original example and project integration not run |
| 2 | **ReferTrack** | **73.30%** | **89.40%** | **74.10%** | Qwen3-4B + vision/YOLO; **19.94 GB** original bootstrap assets | Peak unknown | Policy released; gated DINOv3 dependency acquisition required |
| 3, paper profiles only | **VLX-Go family** | **55.80–58.22% P** | **85.42% R** | **60.64–60.93% P** | Public export ~1.059B with vision; **4.84 GB** | Peak unknown | Public checkpoint exists; paper-profile mapping, gated encoder and weight terms unresolved |
| 4 | **MiniCPM-RobotTrack** | **53.20%** | **84.10%** | **58.00%** | ~0.900B with vision; **4.53 GB** | Original deployment uses Orin NX 16 GB unified memory; minimum unknown | Policy released; gated DINOv3 acquisition required |
| 5, historical baseline | **OmTrackVLA** | **41.54%** | **81.40%** | **60.04%** | Current public export ~1.059B with vision; **4.84 GB** | Peak unknown | Historical scores not mapped to current export; gated encoder and terms remain |
| Unranked | **USS** | 78.10%, box/single-view ablation | Not mixed here | Not mixed here | PE-Spatial/fusion/memory; full count/size unverified | Peak unknown; paper used RTX 4090 | Original policy/checkpoint not verified; **FAIL** |
| Unranked | **FAn** | Different protocol | Different protocol | Not mixed here | SAM-B + DINO-S/8 + DeAOT; **≥0.462 GB**, DeAOT extra | Author reports 6–8 GB GPU | Exact DeAOT tensor acquisition unverified |
| Unranked | **Offline EVT** | No qualified equivalent row here | Not mixed here | Not mixed here | Policy + DEVA/GroundingDINO/SAM-H **≥3.54 GB**, bootstrap extra | Peak unknown | Original small policy acquired; full dependency/terms closure incomplete |
| Unranked | **OA-VAT** | Different benchmark | Not mixed here | Not mixed here | **4.38 GB DP file only**; detector/tracker/encoder extra | Peak unknown | DP released; full profile/weights/license not qualified |

**R = VLX README snapshot; P = distinct three-stage/DAgger paper profiles.**
These are separate result sources, not one verified checkpoint attaining every
number in that row. OmTrackVLA's benchmark baseline and current export also
have no verified one-to-one mapping here. USS's box initialization is different
from language grounding; keep it unranked in this language-conditioned list.
Detailed primary sources, protocols, metrics and profile caveats are in
Sections 3–5 below. No feature or method acceptance gate changes with this sort.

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

The [target-prompt/history audit](62-target-prompts-and-history-audit.md) confirms
that the inspected MiniCPM/VLX releases have no native point/box/mask target
conditioning. Their mask-named arguments are token/history/loss masks, not
segmentation prompts. The earlier uncertainty wording is superseded for these
specific released paths.

“Spatial prompt” means the inspected original method accepts an operator's
point/box/mask as target designation. A model internally predicting a box does
not establish this interface. “RGB only” below describes perception input;
downstream robot controllers may require other measurements.

| Candidate | Parameters / actual configuration | Weight storage / runtime memory evidence | Target and observation input | Original output | Operator spatial designation | Main PuppyPi gap |
| --- | --- | --- | --- | --- | --- | --- |
| **LightNav-0** | Qwen3-VL-4B class; **4.848B stored elements**, BF16; integrated vision + RVQ | ~9.70 GB main weights; upstream ~15 GB VRAM, recommends 24 GB GPU | Monocular RGB history + language | Ten absolute `(x,y,yaw)` poses in the chunk-start ego frame, decoded from RVQ tokens | Not verified in released server | Exact-instance binding; original ROS2 MPC needs capture-aligned odometry; new robot adapter |
| **USS** | PE-Spatial-B16-512 + prompt/fusion/memory 16 + waypoint head; language adds PE-Core text encoder; full count unverified | Policy size/minimum RAM/VRAM unknown; RTX 4090 test hardware is not measured VRAM usage | RGB history + text, point, box or mask; prompt-specific trained policies | Ten ground-plane XY waypoints + target presence | **Yes in paper**; no released implementation verified | Original policy/weights missing; forward/lateral/yaw execution and loss behavior need review |
| **MiniCPM-RobotTrack** | **449.787M planner; ~899.609M with vision**; 384², history 31, eight waypoints | ~4.53 GB selected weight files; original hardware Orin NX 16 GB unified memory, minimum runtime unverified | Monocular RGB + instruction, visual history; original DINOv3/SigLIP extraction | Eight `(x,y,yaw)` waypoints, original controller can return base velocity | **Unsupported in inspected release** | Exact-instance designation; gated DINOv3 assets; PuppyPi camera/gait transfer |
| **VLX-Go 1.0** | **609.225M planner; ~1.059B with vision**; 384², history 31, eight waypoints | ~4.84 GB selected weight files; minimum RAM/VRAM unverified | Monocular RGB history + instruction; DINOv3/SigLIP | Eight `(x,y,yaw)` waypoints and downstream action | **Unsupported in inspected release** | Exact-instance designation; gated DINOv3/weight terms; controller/scaling/robot transfer |
| **OmTrackVLA 0.6B** | **609.230M planner; ~1.059B with vision**; 384², original DINOv3/SigLIP cache | ~4.84 GB selected weight files; minimum RAM/VRAM unverified | Monocular video/history + instruction, cached visual features | Short-horizon waypoints | Not verified | Predecessor/control comparison; gated encoder, code/model terms and Habitat-dependent evaluation |
| **ReferTrack** | Qwen3-4B + learned heads, DINOv3/SigLIP + YOLO11x/ByteTrack; complete parameter count not verified | ~19.94 GB selected original-loader assets, including base Qwen; minimum RAM/VRAM unverified | RGB + referring language, person catalog from original YOLO11x/ByteTrack path | Target reasoning and robot action through original policy | Not verified as operator box/mask input | Person-only catalog; gated DINOv3; full specialist pipeline and robot execution |
| **Offline EVT / ECCV 2024** | Original CQL-SAC CNN/LSTM + modified DEVA + GroundingDINO Swin-T + **SAM ViT-H default**; full count unverified | **At least 3.54 GB** policy + three perception files; bootstrap assets extra; minimum runtime unknown | RGB → modified DEVA/Grounded-SAM colored target/obstacle scene → recurrent policy | Two continuous normalized actions, denormalized to environment bounds | Text-seeded evaluation inspected; click-first interface not verified | Preserve scene representation, recurrent policy, action units and dependencies; license/bootstrap closure |
| **FAn / Follow Anything** | Original **SAM ViT-B + R50-DeAOT-L + DINO ViT-S/8** profile; no verified aggregate count | At least ~0.462 GB SAM/DINO, **DeAOT extra/unverified**; author reports 6–8 GB GPU memory | RGB + text, image or click/box initialization; original SAM + AOT/DeAOT path | Tracked region and original visual-follow control | **Yes, released visual selection path** | Full DeAOT acquisition not verified; downward-facing drone control differs from front-facing quadruped |
| **OA-VAT + released DP branch** | YOLOE/ORTrack + DINOv3 + diffusion recovery; paper reports 584M, correspondence to pinned defaults unverified | ~4.38 GB **DP checkpoint only**; other weights extra; minimum RAM/VRAM unverified | RGB + instance references and tracker; diffusion branch receives current/predicted box | Aerial control; diffusion predicts short 3D action chunks for recovery | Box/reference conditioning exists; app-style one-mask enrollment not qualified | Drone axes/height, recovery motion, full-stack checkpoints, license and failure semantics |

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

### 3.1 Whole-pipeline storage and runtime-memory accounting

**GB = 10⁹ bytes; GiB = 2³⁰ bytes.** Counts marked “stored elements” come from
official HF metadata and, for MiniCPM/VLX/OmTrack/SigLIP, independently parsed
safetensors headers. They are serialized tensor elements, potentially including
buffers and excluding tied aliases; they are not a measured trainable-parameter
count. Full tensor payloads were not downloaded or loaded in this audit.

For MiniCPM/VLX/OmTrack, the reused vision components are **DINOv3 ViT-S/16:
21,596,544 elements**, and **SigLIP vision tower: 428,225,600 elements**.
The standard downloadable SigLIP checkpoint includes text as well as vision:
**877,960,498 elements / 3,511,950,624 bytes**. The inspected runtime loads
`SiglipVisionModel`, so the unused text tower counts toward that download,
not toward the active vision-tower total. Do not download another base MiniCPM
or Qwen model when an original self-contained planner export already includes it.
ReferTrack's original loader is a separate case that instantiates base Qwen
before loading its trained checkpoint.

| Selected original profile | Files counted on disk | Arithmetic weight-only footprint | What can be said about RAM/VRAM |
| --- | --- | --- | --- |
| LightNav BF16 | Main tensor **9.696 GB / 9.030 GiB**; tokenizer/processor/eval config and original RVQ arrays also required | **9.696 GB** BF16 tensor payload, before cache/graphs | Original vLLM guide estimates ~15 GB VRAM and recommends 24 GB; host peak RAM not verified |
| MiniCPM, original mixed planner + FP32 vision accounting | **4.530 GB / 4.219 GiB** = planner 0.931 GB + DINOv3 0.086 GB + full SigLIP 3.512 GB | **~2.731 GB / 2.543 GiB** = stored mixed planner + DINOv3 FP32 + SigLIP vision FP32 | Weight-only arithmetic, **not runtime peak or a minimum GPU specification**. Reported deployment is Orin NX 16 GB unified memory with optimized TensorRT vision |
| VLX-Go, same accounting | **4.843 GB / 4.511 GiB** | **~3.044 GB / 2.835 GiB** | Peak unknown. Original attention backend can change vision load dtype; do not label every path FP16 or infer that a 4 GB GPU is sufficient |
| OmTrackVLA, same accounting | **4.843 GB / 4.511 GiB**, selecting safetensors rather than also downloading duplicate `.bin` weights | **~3.044 GB / 2.835 GiB** | Peak unknown; no executed CPU/GPU qualification |
| ReferTrack original bootstrap | **~19.941 GB / 18.572 GiB** = trained policy 8.183 + Qwen3-4B 8.045 + SigLIP 3.512 + DINOv3 0.086 + YOLO11x 0.115 GB | Not established for the complete original loader | Base Qwen and fine-tuned policy coexist on disk; that does not imply two complete Qwen models remain resident. CPU state dict/device copies can increase load peak; measure it |
| Offline EVT default original SAM profile | **≥3.538 GB / 3.295 GiB** = policy 0.00273 + DEVA 0.27691 + GroundingDINO 0.69400 + SAM-H 2.56455 GB | Not established | This subtotal excludes initialization/tokenizer assets. Original DEVA constructs pretrained ResNet-50/18 before loading DEVA weights; dependency closure and peak remain unverified |
| FAn original DINO profile | **≥0.462 GB / 0.430 GiB** SAM-B + DINO-S/8; DeAOT and optional branches extra | Not established | Author's 6–8 GB GPU figure is a deployment claim, not a new measured minimum; full weight acquisition still incomplete |
| USS / OA-VAT | USS policy unknown; OA-VAT **4.380 GB / 4.079 GiB** DP file only | Not established | Do not infer parameter count or inference memory from a training `.ckpt` that can also contain optimizer/EMA state |

These subtotals exclude the Python/CUDA runtime, activations, attention/KV cache,
temporal feature/mask memory, preprocessing, temporary load copies, compilation,
TensorRT/ONNX build artifacts, package environments, simulator, existing SAM/Cutie
workers and application storage. A standard full snapshot may also contain demos
or duplicate formats. No new precision, quantization or model substitution has
been approved or applied. No system RAM minimum, whole-host peak or simultaneous
feature budget was measured here.

Sources: [MiniCPM original release](https://huggingface.co/openbmb/MiniCPM-RobotTrack),
[VLX original release](https://huggingface.co/omlab/VLX-Go-1.0),
[SigLIP checkpoint](https://huggingface.co/google/siglip-so400m-patch14-384),
[DINOv3 checkpoint/access conditions](https://huggingface.co/facebook/dinov3-vits16-pretrain-lvd1689m),
[LightNav sizing guide](https://github.com/lightorigins/LightNav-0/blob/3015508b70fb6e30bbd66701e94c9b916dcb8df8/docs/CONFIGURATION.md),
[actual acquisition/calculation evidence](research/2026-11-06-follow-resources/report.md).

### 3.2 Checkpoint gate before applying any candidate

Paper references remain in the survey even when unavailable. They are **not
executable implementation candidates** until the complete required source,
trained task policy, dependent model checkpoints, configs/tokenizers/processors,
usage terms and authorized access are established. Backbone-only weights,
training scripts and a Drive preview page cannot substitute for a task checkpoint.

| Candidate | Rechecked policy/weight availability | Remaining gate before applying it |
| --- | --- | --- |
| LightNav | Original source and complete policy/RVQ assets listed publicly; actual main tensor/codebook byte ranges responded 206 | Full acquisition/hash verification, original example, paired adapter, runtime measurements and approved robot/target-binding design; **not implemented** |
| MiniCPM | Public planner header verified; DINOv3 and SigLIP checkpoints exist | **DINOv3 is gated; unauthenticated probe returned 401.** Authorized encoder acquisition, full hashes and original pipeline execution still required |
| VLX-Go | Public planner header verified; same released encoder dependencies | Gated DINOv3 plus unresolved model-weight terms; complete acquisition/load/example still required |
| OmTrackVLA | Public planner header verified; original source confirms same encoders | Gated DINOv3, code/model terms reconciliation and original execution |
| ReferTrack | Original trained `.pt` actual byte range responded 206; required base Qwen/vision/YOLO files identified | Gated DINOv3; full trained checkpoint/base-model/config acquisition and original execution. Never use only stage-1 file/backbone |
| Offline EVT | Original policy already acquired; DEVA/GroundingDINO release files identified; original SAM-H actual range responded 206 | Policy usage terms, complete bootstrap/model assets and original execution. **Not an integration-ready 2.73 MB model** |
| FAn | SAM-B/DINO actual ranges responded 206; required R50-DeAOT-L link exists | Inspected download script points to a Drive **HTML preview**, whose probe returned `text/html`; original DeAOT tensor acquisition not verified. Full checkpoint gate OPEN |
| OA-VAT | Original diffusion `.ckpt` actual range responded 206 | Weight license undecided; full YOLOE/ORTrack/DINOv3/Pose2ID branch assets/profile not qualified. DP release alone cannot pass the complete method gate |
| USS | Fresh source still shows disabled Code soon; scoped repo search returned no policy release | **BLOCKED / FAIL: original task policy and prompt-compatible checkpoint not verified. Do not apply a guessed USS implementation** |

Range/header success proves limited asset access, not a valid full checksum,
strict state-dict load, useful inference or legal clearance for every dependency.
This audit does not accept Hugging Face terms on the user's behalf or test an
existing authenticated account. A failed unauthenticated probe does not prove the
user lacks access; the supported acquisition path must establish it explicitly.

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

### 5.1 Sorted benchmark views

The following ranks sort **published values within the collected candidate
set**, not every model ever reported on EVT-Bench. They are descriptive
cross-paper ordering, not a common-checkpoint reproduction or a universal SOTA
certificate. Missing results are unranked, not zero. Do not average SR/TR/CR or
different tasks into an invented overall score.

For the app's target-among-distractors scenario, **DT SR is the most relevant
first comparison**, with collision rate shown alongside it. This is an
evaluation-priority recommendation, not a change to the selected method.

| Published-result rank | Monocular language-conditioned profile | DT SR ↑ | DT CR ↓ | Release/evidence qualification |
| --- | --- | ---: | ---: | --- |
| 1 | **LightNav-0** | **82.60** | **4.62** | Released policy; no local benchmark reproduction |
| 2 | **ReferTrack** | **73.30** | **7.60** | Released policy; complete dependency/access gates remain |
| 3 | VLX-Go **three-stage + DAgger**, paper profile | 58.22 | 10.11 | Exact mapping from released HF checkpoint to this paper profile **unverified** |
| 4 | VLX-Go **three-stage**, paper profile | 55.80 | 12.10 | Different trained profile; release mapping also unverified |
| 5 | MiniCPM-RobotTrack | 53.20 | 13.60 | Official reported row; full encoder/acquisition gates remain |
| 6 | OmTrackVLA baseline, as reported in VLX-Go paper | 41.54 | 11.31 | Historical baseline result; correspondence to current public export not established |

LightNav/ReferTrack values come from
[LightNav Table VIII](https://arxiv.org/html/2608.30935v2#S6.T8) and
[ReferTrack's own report](https://arxiv.org/html/2607.20061v1).
VLX-Go profile values and the precise OmTrackVLA baseline come from
[VLX-Go Tables 3–4](https://arxiv.org/html/2610.19361v2).
MiniCPM's [official table](https://github.com/OpenBMB/MiniCPM-Robot) reports the
same DT values used in the VLX-Go paper. Reusing a comparison row does not
establish that the authors independently reran every external method.

**STT: an isolated target, sorted by published episode success.** VLX-Go's row
below is its README snapshot, not the DAgger profile silently combined with it.

| Rank | Monocular language-conditioned reported profile | STT SR ↑ | STT TR ↑ | STT CR ↓ |
| --- | --- | ---: | ---: | ---: |
| 1 | **LightNav-0** | **91.70** | 87.70 | 1.87 |
| 2 | ReferTrack | 89.40 | 92.50 | **1.60** |
| 3 | VLX-Go, README snapshot | 85.42 | **94.08** | 6.55 |
| 4 | MiniCPM-RobotTrack | 84.10 | 89.80 | 3.00 |
| 5 | OmTrackVLA, MiniCPM comparison row | 81.40 | 82.80 | 5.10 |

Sources: [LightNav Table VIII](https://arxiv.org/html/2608.30935v2#S6.T8),
[ReferTrack](https://arxiv.org/html/2607.20061v1),
[VLX-Go README](https://github.com/om-ai-lab/VLX-Go),
[MiniCPM's official table](https://github.com/OpenBMB/MiniCPM-Robot).
SR-first ranking differs from TR-first: VLX-Go leads this collected STT TR
column but also has the highest CR in these rows. It is not consequently the
best episode-success or lowest-collision method.

**AT: ambiguous target selection, sorted separately.** LightNav has no AT entry
in its cited table, so no AT placement can be assigned to it.

| Published-result rank | Reported profile | AT SR ↑ | AT CR ↓ |
| --- | --- | ---: | ---: |
| 1 | **ReferTrack** | **74.10** | 7.70 |
| 2 | VLX-Go three-stage + DAgger, paper profile | 60.93 | 10.39 |
| 3 | VLX-Go three-stage, paper profile | 60.64 | 9.40 |
| 4 | OmTrackVLA baseline in VLX-Go paper | 60.04 | **7.60** |
| 5 | MiniCPM-RobotTrack | 58.00 | 9.00 |

Sources: [ReferTrack](https://arxiv.org/html/2607.20061v1),
[VLX-Go Tables 3–4](https://arxiv.org/html/2610.19361v2),
[MiniCPM](https://github.com/OpenBMB/MiniCPM-Robot).
The VLX-Go release/profile caveat applies to both its DT and AT rows.
Small differences such as 60.93 versus 60.64 lack a reproduced multi-seed
uncertainty estimate here and should not be advertised as robust superiority.

### 5.2 Why USS and the remaining candidates have no common rank

USS box reports DT SR **83.6% with three views** and **78.1% in its single-view
ablation**. Both spatial-prompt cases start with a visible resolved target;
language grounding solves a different initialization problem. These numbers
must not be inserted between LightNav and ReferTrack as an equivalent ranking.
USS mask/point variants and its language policy also require their own camera,
prompt and checkpoint conditions. No executable USS release has been verified.
[USS source of results](https://arxiv.org/html/2606.25880v2).

CoMaTrack's published STT SR 92.1% is a multi-view result and cannot displace
LightNav in this monocular table. FAn, Offline EVT and OA-VAT have no qualified
same-condition rows in this comparison; they remain unranked rather than being
assigned last place. For original Offline EVT, external language-prompt
adaptation rows in later papers do not automatically qualify the exact original
policy/segmentation profile acquired here. Source/checkpoint availability and
all implementation/resource gates in Section 3 remain separate from these scores.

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
