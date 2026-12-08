# Released alternatives to VLX-Go for Scout

[Follow-up GPU execution and query counterexamples](../2026-12-08-lightnav05-gpu-trial/report.md).

Assessment date: 2026-12-08. **First candidate for language-described person
following: LightNav-0. First generalist challenger: LightNav-0.5.** Keep
ReferTrack as the transparent target-selection comparison. Retain VLX-Go as
the reproduced failure case. No new policy was selected for Scout Drive.

The VLX-Go conclusion is scoped to the audited input and checkpoint. Exact
RGB, tokens and model files were verified. The learned waypoint tensor still
proposed forward movement on Stop and never-visible-target conditions on
CPU and CUDA. Use those same inputs when screening a replacement. A benchmark
following score measures pursuit in its episode format. Scout separately
requires the system to withhold motion when it lacks evidence of the target.
[VLX-Go evidence](../2026-12-07-vlx-go-io-audit/report.md).

## Person following on Scout's single forward RGB camera

STT means single-target tracking, DT adds visually similar distractors,
and AT introduces target ambiguity. SR and CR are success and collision rates
reported by the source. Cross-paper results may use different episode artifacts.
These entries are author measurements to reproduce, rather than Scout metrics.

| Candidate | STT SR | DT SR / CR | AT SR | Public release and why it matters |
| --- | ---: | ---: | ---: | --- |
| **LightNav-0, one camera** | **91.7%** | **82.6% / 4.62%** | — | Original code, 4B-class model, weights and RVQ action tokenizer. All model tensor files total 9.70 GB. Best reported DT SR among the checked released single-camera language-following options. |
| **LightNav-0.5, pinhole** | 90.6% | 81.7% / **2.99%** | — | Original code, 4B-class BF16 model, tensors 9.10 GB, separate tracking and navigation RVQ manifests. Newer generalist gains and lower reported DT CR. Custom Light License. |
| **ReferTrack, one camera** | 89.4% | 73.3% / 7.6% | 74.1% | Public checkpoint and original video runner, selected person box or `NO_EXIST`. Previous Scout CPU diagnostic observed the right rejection in one scene and a wrong-person selection in another. |
| **DobotTrack, one camera** | 90.2% | 72.5% / 8.3% | 70.9% | Public 0.8B policy release with visibility, bbox, mask and trajectory. Includes explicit author dependencies, about 3.25 GB of weights overall. License clarification and local model execution pending. |
| **VLX-Go** | — | 58.22% / 10.11% | 60.93% | Paper's final DAgger variant. Mapping from this reported variant to the released model export is unverified. The tested export failed the independent Scout absence and Stop diagnostic. |

[LightNav-0 Table VIII](https://arxiv.org/html/2608.30935v2#S6.T8),
[LightNav-0.5 camera-specific results](https://github.com/lightorigins/LightNav-0.5#embodied-visual-tracking-evt-bench),
[ReferTrack paper](https://arxiv.org/abs/2607.20061),
[DobotTrack paper](https://arxiv.org/abs/2611.09041),
[VLX-Go paper](https://arxiv.org/abs/2610.19361).

The published **82.8%** LightNav-0.5 DT value uses the panoramic profile.
Scout's initial target is the pinhole **81.7%** profile. Its unseen
HM3D-OVON object-goal success rate improves from **47.0%** for LightNav-0
to **53.8%** for the new model with pinhole RGB in the authors' table.
That makes the new model relevant when object navigation and person following
both matter. The two in-house evaluation suites are independently documented
as unavailable for reproduction through the checked release. Use the public
EVT-Bench and HM3D harnesses for acceptance.
[LightNav-0.5 benchmarks and evaluation scope](https://github.com/lightorigins/LightNav-0.5#benchmarks).

## Adoption snapshot

GitHub stars, Hugging Face model downloads reported by its API, and OpenAlex
citation counts for the indexed paper are snapshots on the assessment date.
They indicate adoption and research visibility. Citation coverage and project
age differ. A missing verified model download is left blank.

| Project | GitHub stars | HF downloads | OpenAlex cites | Release constraint |
| --- | ---: | ---: | ---: | --- |
| LightNav-0 | 840 | 2,391 | 28 | Apache-2.0 policy and code |
| LightNav-0.5 | 143 | 431 | — | Custom Light License for code and model |
| VLX-Go | 170 | 161 | 1 | Weights accessible, license terms were unconfirmed in the inspected card |
| ReferTrack | 53 | 44 | 6 | Apache-2.0 policy card, other dependencies carry their own terms |
| DobotTrack | 22 | 139 | 0 | Public code and weight files, checked releases did not declare clear license terms |
| TrackVLA | 443 | — | 91 | CoRL paper and public EVT-Bench. Author repo lists Uni-NaVid weights, not its own TrackVLA policy weights |
| Qwen-RobotNav | 213 | — | 49 | Author repo explicitly states there is currently no plan to release its weights |

[TrackVLA proceedings](https://proceedings.mlr.press/v305/wang25f.html),
[TrackVLA repository](https://github.com/wsakobe/TrackVLA),
[Qwen-RobotNav release note](https://github.com/QwenLM/Qwen-RobotNav),
[LightNav-0 weights](https://huggingface.co/LightOriginsHQ/LightNav-0),
[LightNav-0.5 weights](https://huggingface.co/LightOriginsHQ/LightNav-0.5).
The recorded API metadata and indexed paper identifiers are in
[source-inventory.json](source-inventory.json). LightNav-0.5's [license](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/LICENSE)
and separate benchmark asset terms must be carried forward with any release.

The pinned weight URLs for both LightNav models, ReferTrack, DobotTrack, and
the two StopWatch models returned all requested 64-byte samples with HTTP 206
and the expected full file sizes. Full neural weights were not transferred
or run in this research round. The current public VLX-Go export has a newer
revision than the audited one. Its model tensor SHA-256 and the three checked
config/planner Python files match the audited export.
[Weight and revision receipts](source-inventory.json).

## What the successor can expose inside Scout

The checked LightNav-0.5 source exposes `stop`, `visible` (true, false, or
unknown), an optional target point, raw generated tokens, and ten
`[forward_m, lateral_m, yaw_rad]` waypoints on its original WebSocket
interface. LightNav-0 also has parsed target/visibility output for its
tracking profiles. The fields make it possible to evaluate motion and target
evidence independently. Neither field is established as a reliable stop
criterion for Scout's absent and wrong-person cases.
[LightNav-0.5 response source](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/src/lightnav/serving/protocol.py#L96-L134),
[LightNav-0 tracking source](https://github.com/lightorigins/LightNav-0/blob/3015508b70fb6e30bbd66701e94c9b916dcb8df8/src/lightnav/tracking.py).

The original LightNav-0.5 RVQ loader, prediction decoder and response
serializer ran on CPU using the downloaded tracking codebook and manifest.
Supplying the manifest's special Stop tuple directly returned ten exact-zero
waypoints and `stop=true`, while visibility was unknown without a visibility
token. An adjacent tuple sharing the coarse level did not classify as Stop.
This tests the released codec and protocol. The language model's choice of
tokens from real video remains untested. [Component execution receipt](lightnav05-codec.json).

The published LightNav-0.5 tracking profile uses RGB history, a ten-waypoint
chunk with 0.1 s spacing and an embodiment prior. The default profile
defines a quadruped with a maximum nominal linear speed of 3.75 m/s. These
are decoding and benchmark defaults, not measured PuppyPi limits. The
released environment pins Python 3.11 and Transformers 5.9.0 and requires
PyTorch >=2.10. Stage in a separate GPU runtime before comparing with the
existing VLX-Go stack. Do not swap field names into the existing planar
motion adapter or treat the release's nominal maximum as a drive setting.
[Original runtimes and robot profiles](https://github.com/lightorigins/LightNav-0.5#quick-start).

## Other research paths with distinct inputs

**Operator selects a person in the image.** TrackWAM reports 92.2% /
84.3% / 76.1% on STT / DT / AT with the target box of the first frame
derived from simulator ground truth. Appendix B.2 explicitly documents this.
The comparison is relevant to Scout's click-to-select path, where the operator
provides the initial region. It cannot be counted as an equivalent
language-only result. Appendix C.4 reports 96.37% first-frame grounding at
IoU >=0.5 for Qwen3-VL-4B on DT and a 3.06% wrong-person selection rate
before tracking. Author project artifacts still list code and dataset as
coming soon. No released executable checkpoint was verified.
[TrackWAM paper, Appendices B.2 and C.4](https://arxiv.org/abs/2611.39292),
[author release page](https://zeying-gong.github.io/TrackWAM-Web/).

**Navigate to an object and stop near it.** Amazon FAR's StopWatch is a
useful task-matched comparison. Its 4B perception model exposes goal
visibility and distance, and a 2B policy picks STOP/FORWARD/LEFT/RIGHT.
Both public weight sets total 13.13 GB and the author source targets
a separate CUDA 13 stack. The paper reports 69.6% SR in its cleaned
HM3D-OVON val-unseen split. Its search contract permits exploration
while the named category is out of view. Scout's Follow hold condition
requires that motion decision to be evaluated separately.
[StopWatch paper](https://arxiv.org/abs/2610.23841),
[original code and release](https://github.com/amazon-far/stopwatch).

## Required comparison before choosing a motion profile

Run the author example and the identical Scout negative cases with both
LightNav variants in shadow mode. Record the same frozen input bytes,
instruction, camera, warm-up and actual history. Retain raw visibility,
pointing, stop, complete trajectory and timing. Include a present person,
an empty frame with a nonexistent target, a distractor, changed clothing
descriptions, a brief occlusion and a permanent exit. Separate a wrong but
moving proposal from the app admitting it. Verify the existing stop path and
closed-loop displacement in Gazebo before claiming useful person following.
The inspectable outputs and published results establish trial priority only.
