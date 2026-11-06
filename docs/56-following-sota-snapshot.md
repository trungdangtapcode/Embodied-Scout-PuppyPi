# Visual robot following: SOTA and deployability snapshot

As of **2026-11-06**. Scope: a mobile robot follows a selected instance using
onboard RGB observations. This is embodied visual tracking (EVT), not a ranking
of passive box/mask trackers. Research/source inspection only: no weights loaded,
model inference, benchmark reproduction, GPU job or PuppyPi motion in this work.

**Later expanded collection:** [document 60](60-following-candidate-comparison.md)
adds MiniCPM-RobotTrack, VLX-Go, OmTrackVLA, Offline EVT and OA-VAT alongside
LightNav/USS/ReferTrack/FAn, with source/weight states, interfaces, hardware,
published quality and loss behavior kept separate. The older LightNav-first
benchmark recommendation below predates that collection. The user's later
USS-first selection remains unchanged; no substitute was implemented.

For the later app-specific architecture and method decisions, read
[the detailed Follow proposal](57-selected-object-following-proposal.md).
Its SAM/Cutie + ViSP candidate is distinct from a claim of highest SOTA benchmark
success and still has an unresolved generic range/feature-model gate.

Standalone method records: [LightNav-0](58-lightnav-research-and-puppypi-fit.md)
and [USS](59-uss-research-and-puppypi-fit.md). Each explains its own inputs,
learned components, output semantics, robot execution, training/transfer,
resource evidence and missing PuppyPi integration gates.

## Decision

**Prioritize LightNav-0 for a monocular learned-following benchmark**, with
ReferTrack as a released specialist comparison. This recommendation is based on
published STT/DT success rates, single-camera fit and inspected source/checkpoint
availability. It is not proof of universally best quality or a working PuppyPi
integration. The separate requirement **operator box/mask → follow that exact
instance** is still OPEN: the inspected LightNav/ReferTrack entry points take
language instructions, while the closest modern spatial-prompt paper, USS,
currently advertises its code as "soon" on the inspected author project page.

The earlier [FAn/source proposal](55-click-to-follow-research.md) remains useful
for the interaction and upstream baseline. FAn was not established as the current
SOTA, and its downward-camera drone controller is not a PuppyPi controller.

## LightNav-0 versus USS: chronology, deep learning and comparison limits

Checked as of **2026-11-06**. Initial publication and latest inspected revision
answer different questions about which method is newer:

| Method | First arXiv submission | Latest inspected paper revision |
| --- | --- | --- |
| [LightNav-0](https://arxiv.org/abs/2608.30935) | **2026-08-31** | 2026-09-09, v2 |
| [USS](https://arxiv.org/abs/2606.25880) | 2026-06-24 | **2026-09-28, v2** |

LightNav was introduced later; USS has the later inspected paper revision.
Neither date establishes better quality, runtime performance or deployability.

**Both methods use deep learning.** Their learned policies are distinct from
deterministic waypoint execution, watchdogs and conventional servo control:

| Dimension | LightNav-0 | USS |
| --- | --- | --- |
| Learned architecture | Qwen3-VL-4B backbone, temporally compressed RGB history, learned pointing/action tokens and an RVQ trajectory decoder | Visual/prompt encoding, attention fusion, temporal memory and a learned waypoint head; one trained policy instance per prompt interface |
| Target input | Language instruction with RGB history in the inspected released server | Text, point, box or mask with RGB history in the paper |
| Output | Robot-relative SE(2) waypoints decoded from action tokens | Egocentric waypoints |
| External room world model required as an inference input? | Not in the inspected model-server interface | Not in the described inference interface; the auxiliary latent world-model predictor/EMA branch is training-only and removed for inference |
| Acquired implementation status | Original source cloned and inspected; public checkpoint/config manifests verified, but model not loaded or run here | Paper/materials inspected; reusable code/checkpoint release not verified |

The label **non-MLLM** in the USS paper does not mean non-neural or non-deep-
learning. It distinguishes that policy from the large multimodal language-model
trackers in its comparison. These architectures require actual trained weights;
neither can be replaced by a few handcrafted tracking/control rules or a generic
GPT API prompt while preserving the claimed research method.

Sources: [LightNav architecture/training](https://arxiv.org/html/2608.30935v2),
[USS architecture/training and deployment](https://arxiv.org/html/2606.25880v2).

**No direct LightNav-versus-USS evaluation was verified.** LightNav's Table VIII
does not include USS; USS's Table 2 does not include LightNav. The targeted
public-source search did not establish an independent paired evaluation either.
This is a scoped finding, not a claim that no such experiment can exist.

Both report EVT-Bench results, but a shared benchmark name is insufficient for
a fair ranking: LightNav's relevant result is monocular, whereas USS's main
simulation table uses three views. USS separately describes a single-camera
real-robot policy. Prompt modality, policy/checkpoint, camera configuration,
hardware, sampling and evaluator must match before a new head-to-head claim.
Author FPS values on different hardware/configurations cannot establish which
would have lower phone-to-PuppyPi latency.

Application disposition: LightNav is the released-model candidate to benchmark;
USS is the closer paper interface for operator box/mask designation. Neither
has run as a complete PuppyPi Follow feature, and this comparison does not
resolve LightNav's target-binding/robot-execution dependencies or USS's release
availability gap. See document 57 Sections 3.3–3.4 for input and position semantics.

## Published benchmark comparison

Source: [LightNav-0 v2, Table VIII](https://arxiv.org/html/2608.30935v2#S6.T8),
cross-checked against the original [ReferTrack paper](https://arxiv.org/abs/2607.20061)
and its pinned README. These are **author-reported/cross-paper numbers**, not
measurements made by this project under one independently reproduced evaluator.

STT = single-target tracking; DT = distracted tracking. SR is episode success,
TR tracking rate, CR collision rate under the stated benchmark protocol; these
are not segmentation accuracy or physical PuppyPi success probabilities.

| Single-forward-camera method | STT SR ↑ | STT TR ↑ | STT CR ↓ | DT SR ↑ | DT TR ↑ | DT CR ↓ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| TrackVLA | 85.1 | 78.6 | 1.65 | 57.6 | 63.2 | 5.80 |
| VLingNav | 88.4 | 81.2 | 2.07 | 67.6 | 73.5 | 5.51 |
| ReferTrack | 89.4 | **92.5** | **1.60** | 73.3 | **81.8** | 7.60 |
| LightNav-0 | **91.7** | 87.7 | 1.87 | **82.6** | 80.1 | **4.62** |

All values are percentages. LightNav leads reported success on these two splits;
ReferTrack retains higher tracking rates and lower STT collision rate. LightNav's
Table VIII does not report AT, so no AT win over ReferTrack can be inferred.
ReferTrack reports AT SR/TR/CR = 74.1/85.7/7.7 on its own benchmark table.

CoMaTrack reports STT SR 92.1 and DT SR 74.2, with lower collision rates than
LightNav. Its [paper](https://arxiv.org/html/2603.22846) describes broader-view
inputs and a four-camera Go2 deployment. It is not an equal single-camera
comparison. LightNav's table also labels some TrackVLA++ rows differently from
ReferTrack's single-/multi-view breakdown; do not silently merge those rows or
rank their sensing configurations as identical.

## Why LightNav-0 is the leading implementation candidate

[Paper](https://arxiv.org/abs/2608.30935),
[official repository](https://github.com/lightorigins/LightNav-0),
[official checkpoint](https://huggingface.co/LightOriginsHQ/LightNav-0).

Original code was cloned to `.upstream/follow-lightnav0/`, pinned at
`3015508b70fb6e30bbd66701e94c9b916dcb8df8` (commit 2026-09-17).
Static inspection covers the actual HF model loader, generation engine, RVQ
waypoint decoder, WebSocket protocol and robot deployment boundary. These are
real source paths, not a README-only availability judgment.

The public model manifest at revision
`826dc5fbfa37afa8293d2e336d329b6ffc0bfb64` lists a **9,695,744,034-byte** BF16
weight file and the original RVQ decoder/codebooks. Small config/eval/decoder
manifests were fetched and hashed; the large weight file was not downloaded or
its contents independently verified. Source and model card declare Apache-2.0.

It uses Qwen3-VL-4B, RGB history + language instruction, and emits learned pointing
and action tokens decoded into ten SE(2) waypoints. Original code includes remote
GPU serving and a ROS2 robot deployment stack with MPC/platform adapters. None
is a drop-in replacement for PuppyPi's existing ROS1/gait/authority stack.

In particular, `robot_deploy/src/vln_mpc/README.md` requires timestamped odometry
history to align predicted waypoints at image-capture time. The original model
server's RGB-only observation interface is not proof that its full deployed
robot stack needs only a camera. No qualified odometry producer was added here;
simulator ModelStates diagnostics cannot silently fill that control dependency.

The inspected upstream configuration guide estimates roughly **15 GB runtime
VRAM** for its released 4B vLLM configuration and recommends a 24 GB GPU. That is
an upstream operational estimate, not this machine's measured requirement.
Checkpoint bytes alone are not runtime memory, and a generic "4B fits in 8 GB"
claim would omit vision, history, KV cache and CUDA graphs. No quantization or
backend substitution has been selected/evaluated here. Pi would remain a camera/
control endpoint, not the demonstrated inference host. The old 4 GiB SAM/Cutie
test allocation is not sufficient authorization/capacity for this different job.

## ReferTrack: stronger tracking persistence, released but narrower entry point

[Paper](https://arxiv.org/abs/2607.20061),
[official source](https://github.com/MedlarTea/referTrack),
[checkpoint](https://huggingface.co/hjyeee/ReferTrack-Qwen3-4B).

Source pin: `80f8529e182c6a5cb6984d8a6b7d3e8cb1f3a588` (2026-10-08), under
`.upstream/follow-refertrack/`. The README now announces a full release, unlike
older July audits that found only a project page. Actual model, checkpoint
loader and offline evaluation source were inspected. HF manifest revision
`998f50e032aab64083fadf51e1cefa2663012b75` lists an **8,183,138,030-byte** main
checkpoint; the backbone/vision/detector dependencies are additional resources.
No `.pt` was downloaded or deserialized in this research.

The released video path builds an online YOLO/ByteTrack **person** catalog
(`classes: [0]`) and uses learned language grounding/target-slot selection before
waypoint prediction. A candidate bbox catalog is not an API that accepts an
operator's arbitrary-object mask. Nor may the included oracle/GT baseline be
substituted for online learned target selection. Removing the person filter,
forcing a chosen slot or injecting our mask would require an explicit method
revision and new evaluation. Source/checkpoint availability does not establish
that the current PuppyPi box/brick case is supported.

## Other recent papers checked

### USS output and robot execution

The [USS paper, Sections 3.3/4.1 and Appendix D](https://arxiv.org/html/2606.25880v2)
specifies **10 predicted waypoints in the robot-relative ground-plane frame**,
plus view-wise target-presence logits. These waypoints are proposed robot motion,
not target pixel boxes, measured target XYZ or joint/servo angles. Presence logits
must not be relabeled as independently verified target-identity confidence.

In the described real-robot deployment, the server converts the first waypoint's
displacement over a fixed horizon into planar velocity `(vx, vy)`, and the heading
toward the final waypoint over that horizon into yaw rate. The resulting
`(vx, vy, yaw_rate)` goes to the robot's existing low-level locomotion controller.
Thus the paper's hardware path is RGB + initial prompt → original USS policy →
waypoints → velocity conversion → robot gait, not direct neural servo commands.
The described velocity conversion is distinct from LightNav's odometry-based MPC
stack; do not assume the two have identical execution inputs.

The current native PuppyPi simulator accepts forward velocity and yaw and rejects
nonzero lateral velocity. Dropping USS's `vy` output or copying its G1 command
mapping would change the method and requires an explicit adaptation design and
evaluation. A paper deployment on G1 is not PuppyPi compatibility evidence.
No original USS code/checkpoint execution or velocity adapter has been verified.

The paper's simulation runner also uses Habitat world/navmesh execution and
describes optional reuse of a preceding waypoint when target presence is low.
Those are separate from physical robot inputs and this project's stop-on-loss
proposal. Do not feed simulator truth into production, silently inherit the
waypoint reuse, or claim unchanged upstream execution after modifying it.

### Additional candidates

| Work | Reason to read it | Limit on a "best currently" claim |
| --- | --- | --- |
| [USS v2](https://arxiv.org/html/2606.25880v2) | Direct text/point/box/mask prompting into robot waypoints; closest modern interface match | Claims best non-MLLM SR and 57 FPS on its stated GPU test, not overall dominance over VLA methods; separate policy instance per prompt interface. The author project redirects to `aresxie.top`; its actual JS bundle renders a disabled **Code soon** button. No reusable model/code release verified |
| [CoMaTrack](https://arxiv.org/abs/2603.22846) | Strong STT and adversarial/multi-agent evaluation | Broader-view sensing; benchmark/code availability cannot automatically establish released policy/checkpoint or PuppyPi compatibility |
| [CST-WM v2](https://arxiv.org/abs/2609.06302v2) | Action-conditioned world model for recovery and occlusion | STT SR 88.7 is below LightNav's reported 91.7, and its experiments use different comparisons. The author's linked repo explicitly contains a project page only, no code/weights |
| [VP-EVT](https://arxiv.org/abs/2610.21999) | Proactive visibility preservation under pedestrian occlusion | Its new OccEVT-Bench/risk-split improvement is not a head-to-head EVT-Bench STT/DT ranking; implementation release not verified |
| [TRACE v2](https://arxiv.org/html/2610.41275v2) | Very recent compact-policy execution/risk study, updated 2026-11-02 | Reports a corrected evaluator and paired safety improvements; explicitly separates its own protocol from published external rows. Do not sort those raw values into a common SOTA leaderboard |

For all of these, broad "follows anything" behavior, human-target benchmark
success, exact operator-selected instance identity and pixel mask quality are
separate evidence dimensions. A high SR does not establish low collisions on
PuppyPi, meter-accurate range, sustained closed-loop latency or reacquisition
of the operator's particular object.

## Next application decision

Run original LightNav and ReferTrack offline prediction examples in their own
pinned environments before deciding on integration. Measure real model loading,
source-to-plan age, throughput, memory and failure behavior; model-generated
waypoints on a video still do not prove closed-loop following. Follow with the
original supported simulator benchmark and then our genuine moving/ego-motion
Gazebo tests. Any changes to the existing stationary tracking contract, control
ownership or box-to-policy interface require an agreed design, not a renamed
FAn/SAM/Cutie feature or a scripted motion substitute.

[Source/material/model-release audit](research/2026-11-06-follow-sota/report.md)
records what was fetched and inspected. No model, benchmark or robot completion
is claimed. The running phone app, APK, model profiles and store are unchanged.
