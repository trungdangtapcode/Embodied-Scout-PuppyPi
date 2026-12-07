# Navigation policies with inspectable target grounding

Date: 2026-12-07. Scout has a single forward RGB stream. The intended inputs are either a language-described person, an operator-selected target, or a visible object named by the operator. These are three different contracts. The models tested so far output forward motion when a target has never appeared. A different checkpoint only resolves the defect if the tested end-to-end path can provide evidence for the requested target and withhold motion when that evidence is missing.

**Test ReferTrack first for language-described people.** Its original offline runner can replay a single camera stream without Habitat and reports the model's explicit `NO_EXIST` output. **Test DobotTrack as the compact comparison.** Its published configuration exposes a learned target-visibility score, box, mask and waypoints. **Keep visible-object approach separate.** The compact OmniVLA-edge trial establishes that an alternative object-navigation policy can also emit a plausible-looking forward trajectory without an eligible target. [VLX-Go executed audit](../2026-12-07-vlx-go-io-audit/report.md), [OmniVLA-edge executed audit](../2026-12-07-omnivla-edge-trial/report.md).

## What has to be measured

| Situation | Evidence that resolves it | Insufficient evidence |
| --- | --- | --- |
| Target was never visible in the supplied sequence | Target-level absence signal and a motion decision that abstains. Include scenes with other eligible-looking people. | A zero detector count on an empty frame only, or small unrelated waypoints. |
| A visible target is described ambiguously | Per-frame identity matches the intended subject across query swaps and crossed paths. | Any person box or a forward proposal. |
| A verified target exits view briefly | Retain evidence of the prior identity, record what the policy does while visibility is lost and measure correct reacquisition. | A forward trajectory assigned the label “exploration” after the run. |
| An operator selects a mask | Preserve target identity from the exact selected frame/mask through the tested output. | A predicted box for text, or a generated clothing description silently replacing a selected person. |
| A user asks to approach a nearby cube | Correct goal grounding, scene geometry, safe progress and arrival in a separately evaluated object-approach path. | Human-following benchmark or a change of yaw when the object name is changed. |
| An operator presses Stop | Acknowledged zero through the existing motion-control path under delays, faults and disconnects. | The model understanding a free-text Stop prompt. |

A camera may establish that a target is not visible in the supplied evidence. An unseen area of the room remains unknown. For short occlusions, the research question is whether a well-defined recovery behavior improves reacquisition safely. VP-EVT studies persistent pedestrian occlusion using target and occluder state with ego-motion and a belief update. Its assumptions differ from a stateless missing-target instruction and from Scout's RGB-only input. [VP-EVT paper](https://arxiv.org/abs/2610.21999).

## Candidate table

The success rates below are authors' reported percentages. STT, DT and AT are single-target, distracted and ambiguity tracking. Differences in camera views, asset sets, episode subsets and runtimes prevent these numbers from becoming a Scout ranking. The release column refers to author artifacts examined separately from runtime evidence.

| Candidate | Input and output in inspected release | Published evidence | Release and Scout evidence |
| --- | --- | --- | --- |
| **ReferTrack** | Monocular video and language, YOLO11x/ByteTrack person candidates, selected slot or `NO_EXIST`, bbox history and a trajectory. | 89.4 / 73.3 / 74.1 STT / DT / AT, single view. | Apache-2.0 author code and policy card. Full policy file 8.18 GB decimal. Original runtime's author and vendor assets total about 19.94 GB in the prior measured inventory. Original offline CPU example and paired diagnostics executed in November. The release loader reported one missing state key. Fresh Blackwell and closed-loop trials remain unrun. |
| **DobotTrack** | One RGB camera and language, configured eight observation slots at 448². Outputs eight `x,y,yaw` waypoints, box, visibility logit and optional configured mask. | 90.2 / 72.5 / 70.9 STT / DT / AT, single view. 93.4 ms P95 on the authors' optimized Orin Nano deployment. | Current English 1.049 GB policy plus 1.876 GB InternVL3 and 0.324 GB SAM 2.1, about 3.25 GB of required weight files. Local source and released resolved configuration inspected. Weight and code terms were not explicit in checked Dobot release metadata. Original full run remains unrun. |
| **VLX-Go 1.0** | RGB, text and per-stream history. Eight `x,y,yaw` waypoints and three-axis velocity. No explicit target presence/absence output. | Paper reports 58.22% DT for its final DAgger variant. Variant mapping to the tested export was not established here. | Verified real GPU runtime. Confirmed fused attention variability in tested configuration and incorrect forward proposals with math-only attention. |
| **MiniCPM-RobotTrack** | RGB, text, internal history and eight robot-relative waypoints. The original runtime also maps the trajectory to velocity. | 84.1 / 53.2 / 58.0 as reproduced in the TrackWAM paper's comparison table. | Original checkpoint and code previously executed here. Absent-target snapshot probes generated forward motion. Same encoder families as VLX-Go, so independent repeatability should be characterized after GPU/runtime changes. |
| **OmniVLA-edge** | RGB observation context, a language goal modality, optional goal image/pose modalities. Eight `x,y,heading_x,heading_y` waypoints, no target identity output from sample API. | ViNT-based Edge architecture reported as 50M in the paper. Auditing the released policy file found 108,450,425 stored elements, including buffers. The separately loaded CLIP has 151,277,313 parameters, including its unused-in-language-mode vision tower. | MIT policy file, 434.3 MB. Genuine model executed with a CPU device compatibility patch. Repeat stable. All ten probes proposed +0.30 m/s after the author controller's clamp. |
| **LeLaN** | RGB and a visible object query for last-mile approach. Long-route profile uses recorded topological views and separately selected navigation components. | Authors report real robot object navigation. Different objective from human tracking and absent-target rejection. | MIT source fetched. Author README links trained weights through Drive. The inspected public request yielded a sign-in page, so file availability and integrity remain unverified. No execution. |
| **TrackWAM** | Paper describes RGB with target-grounded future features and a flow-matched motion policy. | 92.2 / 84.3 / 76.1 STT / DT / AT, 367M reported and 100.2 ms mean in authors' Go2 deployment. | Project page links are marked “Soon” for code/data. No downloadable working checkpoint or executable upstream release verified. Monitor as a research lead. |
| **VP-EVT** | Target visibility preservation using target/occluder observations, ego-motion state, and closed-loop risk prediction. | OccEVT-Bench explicitly considers persistent occlusion. Its metrics do not establish never-seen-target rejection. | Paper acquired. No official end-to-end checkpoint/source for VP-EVT verified. The identified base follower is a distinct artifact. |

Primary sources. [ReferTrack paper](https://arxiv.org/abs/2607.20061), [DobotTrack paper](https://arxiv.org/abs/2611.09041), [VLX-Go paper](https://arxiv.org/abs/2610.19361), [MiniCPM-RobotTrack release](https://github.com/OpenBMB/MiniCPM-Robot/tree/main/MiniCPM-RobotTrack), [OmniVLA paper](https://arxiv.org/abs/2509.19480), [LeLaN proceedings](https://proceedings.mlr.press/v270/hirose25b.html), [TrackWAM paper](https://arxiv.org/abs/2611.39292), [TrackWAM release page](https://zeying-gong.github.io/TrackWAM-Web/), [VP-EVT paper](https://arxiv.org/abs/2610.21999).

## Source paths that decide whether to move

**ReferTrack.** Start with `scripts/eval/eval_refer_video.sh` and the original `referTrack/eval/run_eval_refer_video.py`. Their per-frame output includes the real candidate count, slot and `is_no_exist`, selected bbox, and trajectory. Separate empty-catalog cases from visible-distractor cases so the trial can measure the learned slot choice. The original simulator agent normally computes motion even after a `NO_EXIST` result. Its explicitly selected `--fallback-stop` profile guards motion by zeroing the command after a `NO_EXIST` prediction. Evaluate both profiles and preserve the raw proposal. The Stop effect in that profile is a deterministic upstream control rule. Its reliability depends on the original model choosing the correct slot. No operator-supplied mask input is established by the release. [Offline runner](https://github.com/MedlarTea/referTrack/blob/80f8529e182c6a5cb6984d8a6b7d3e8cb1f3a588/referTrack/eval/run_eval_refer_video.py), [original simulated policy](https://github.com/MedlarTea/referTrack/blob/80f8529e182c6a5cb6984d8a6b7d3e8cb1f3a588/referTrack/baseline/trained_agent_refer.py), [released checkpoint](https://huggingface.co/hjyeee/ReferTrack-Qwen3-4B).

**DobotTrack.** The checked release config uses the InternVL3 model plus SAM 2.1 Base+, Q-identity box-based history, and a trained grounding head. `grounding_visibility_logits` is converted to a sigmoid score and exposed next to the predicted box. The 0.5 checkpoint setting controls **history-box validity**. The original `TrackVLAHabitatAgent.predict` still returns the waypoint-derived command regardless of that score. This score is an observable signal to evaluate on unseen Scout cases, not an established reject threshold. First reproduce the original path and retain boxes, scores, masks and raw waypoints. Any Scout admission rule using this score needs its own design decision and held-out calibration. [Original evaluator](https://github.com/Dobot-Team/dobot_track/blob/9b5737b5ad578a68f0c0adc2f8f01ec746b35cc5/scripts/eval_trackvla_habitat.py), [published checkpoint and config](https://huggingface.co/dddsky/dobottrack/tree/be81744253469fd8a17c8f485c5cfd8394f796e5).

**Object approach.** A click/mask is an explicit observation in Scout. Its binding needs to survive any lost-target transition. A separate language navigation policy that accepts goal images, like OmniVLA-edge, takes a goal-view image rather than an operator-approved instance mask. A crop used as a goal image changes image framing and semantics and is an experiment, with held-out view and identity checks required. For language-only LeLaN, the reference last-mile script assumes that the target is visible. An absent query on a room snapshot is a useful negative test, but passing visible-scene examples alone cannot certify search or safe target absence. [OmniVLA source](https://github.com/NHirose/OmniVLA/tree/5182600cb4a9ee07684e17cdd2a6cbafc56b8a68), [LeLaN source](https://github.com/NHirose/learning-language-navigation/tree/a41d478cb966eabce78af2b79e6cbfef3aebd589).

## Retained ReferTrack evidence

The November CPU run exercised the original video entry point and verified its
first output against the direct adapter. The released policy loaded 433
checkpoint-backed keys and disclosed the missing `null_bbox_emb`. On one
positive frame and one empty-catalog frame, a diagnostic perturbation of that
parameter left the trajectory and selected slot identical. This bounds the
effect for those two inputs. It does not make the checkpoint complete.

On the clean Penn–Fudan image with two people, changing the description from a
striped shirt to a light blue shirt switched the selected slot. An absent blue
jacket and yellow hat produced `NO_EXIST` while the original model proposed
+1.507 m/s. On a different, annotated single-person image, that same absent
attribute combination still selected the visible person and proposed
+0.561 m/s. The original zero-on-`NO_EXIST` source-branch diagnostic zeroed
the empty-catalog command while leaving the wrong person selection unchanged.
This is evidence against using the no-match control rule alone as target
identity verification. [Original execution and exact cases](../2026-11-12-follow-resolution/report.md#10-actual-refertrack-execution-positive-and-negative-cases).

## Next experiment, before modifying the app

1. Stage each original model in its own opt-in runtime on the GPU host after it is available. Record code revision, weights and configuration hashes, backend, device and active CUDA kernels. Run the official example first. For an issue like the one in the VLX-Go audit, compare repeated identical samples before collecting performance data.
2. Replay the exact negative Gazebo image and the original positive sample in addition to unseen single-camera sequences containing (a) empty never-seen target, (b) never-seen target with distractors, (c) present target plus distractors with query swaps, (d) short occlusion followed by reappearance, and (e) permanent exit. Gather temporally ordered unique frames. Keep clips stable across methods, and annotate target identity and frame visibility independently from model outputs before scoring.
3. Retain model-native presence/absence, bbox or mask, complete raw waypoint sequences, final command or rejection, and exact image/frame IDs. Report false groundings and false motion admissions separately. For visible cases, measure target selection, localization versus annotation, and waypoint direction. For temporal cases, measure time to declared loss, time to zero, false reacquisition rate and time to correct reacquisition.
4. Separate model throughput, request lifetime and age of the evidence used for a decision. Record median, P95 and worst excursion under sustained Open/Close, dropped frames and restart. Preserve camera freshness and isolated runtime lifecycle. Use one bounded latest input for live video and separate lossless replay for experiments.
5. Only after offline performance is visible, exercise Scout's operator flow with Gazebo closed-loop motion and its actual stop path. Compare tracked world motion and visual outcome with what the model proposed. Prove the system never sends a forward command in a never-seen-target case and never resumes motion from an expired session. Model quality, UI lifecycle and physical hardware remain distinct acceptance gates. This document does not authorize or implement a new motion policy.

The pinned materials and sizes are recorded in [source inventory](source-inventory.json). Prior background includes the [target absence research](../2026-11-12-target-absence-research/report.md) and [full resource audit](../2026-11-06-follow-resources/report.md).

## What published start suppression studies establish

**Movement, correct grounding, and task completion are distinct outcomes.**
Jang et al. freeze the initial scene and compare original, empty, neutral,
nonsense, different-task and infeasible requests. Their study measures
starting motion separately from the task that the action eventually
completes. This makes it an appropriate experimental comparison for the
Scout symptom, even though the study evaluates manipulation in simulation.
[Start suppression paper](https://arxiv.org/abs/2610.41609).

The author repository was cloned at `a3d6591ae26eb9e952ea601ba63bafec4913a845`.
I ran the original `libero_goal/table1.py` and `gr1/table2.py` directly
against their released episode records. The LIBERO script recomputed 46
cells and matched all seven rows for the computed cells. It fills another
ten marked cells from paper constants, including infeasible-task values for
five checkpoints. These ten cells are not independent reconstructions from
the release data. The GR-1 script reproduced 80 of 80 cells. These are
reproductions of authors' recorded-data summaries, with no checkpoint
inference or new simulation rollout in these two commands.
[Original analysis and episode records](https://github.com/zebehn/vla-start-suppression/tree/a3d6591ae26eb9e952ea601ba63bafec4913a845),
[local materials and run receipts](start-suppression-sources.json).

The GR-1 first-call gate holds all 120 empty-instruction scenes yet holds
zero of 120 template-only scenes in the released summary. The implementation
compares a requested action chunk to an empty-instruction action chunk with a
noise-calibrated threshold. It tests whether the two predictions differ, not
whether the target exists. Applying that mechanism directly to VLX-Go
would be invalid without a new protocol. Its original engine maps empty text
to `follow the person`, which produced the same waypoints as the explicit
default in the exact Scout replay. A similarity threshold fitted to one scene
could suppress a valid person-following request while admitting an unrelated,
different-looking forward trajectory. [First-call gate source](https://github.com/zebehn/vla-start-suppression/blob/a3d6591ae26eb9e952ea601ba63bafec4913a845/libero_goal/wnta/gate.py),
[VLX-Go replay](../2026-12-07-vlx-go-io-audit/report.md#exact-query-replay-on-cpu).

**Instruction sensitivity is not target presence.** ICBench supplies matched
correct/contradictory language for the same LIBERO scenes. The downloaded
dataset has 120 records split evenly among spatial, object and goal suites.
The authors report that several policies can perform the scene-supported task
despite a contradictory prompt, and study attention recalibration for those
architectures. This motivates an instruction-swap test on every Scout clip.
It does not identify the learned cause inside VLX-Go, which was not evaluated in
that study. The checked project page exposes the dataset. I did not verify a
released executable IGAR path suitable for VLX-Go. No Scout attention algorithm
changed. [IGAR paper](https://arxiv.org/abs/2603.06001),
[ICBench dataset](https://huggingface.co/datasets/Raynh945/ICBench/tree/f3cddb0c66c60253064e04bcec8cbc96ae97fa8d).

Keep the initial app decision explicit. The motion authority can remain stopped
while a language-proposed waypoint is inspected. A target-grounding method must
earn authorization through independent visible, never-seen, distractor and
occlusion trials. A live stop control remains separate from either learned
decision. This is a test and design finding. No interchangeable deployment
profile is qualified by these results.
