# USS: method, spatial prompts, waypoint output and PuppyPi assessment

As of **2026-11-06**. Status: **PAPER / MATERIALS INSPECTED; IMPLEMENTATION AND
CHECKPOINT RELEASE NOT VERIFIED; NOT EXECUTED ON PUPPYPI**. The architecture and
experiments below are reported by the authors unless explicitly stated otherwise.
No source API or local model execution is inferred from a paper description.

**2026-11-12 refresh:** the [new detailed study](research/2026-11-12-follow-resolution/report.md)
inspected a fresh project-source checkout at
`cccfe98262f4542da585097811156d4e37494bc9`, retaining a disabled Code-soon
resource. The two live project URL fetches failed; the acquired repository is
still website source rather than a runnable policy/checkpoint. The published
visibility-dependent continuation rule is relevant research evidence, not
executed USS integration or a resolution of the acquisition gate.

**Latest implementation request:** the user selected USS first. A fresh
[public release/acquisition check](research/2026-11-06-uss-release-check/report.md)
cloned the author's project-page repo at `4940a092419266650c7162c7919d1a64f979244b`.
It contains website/media, with a disabled Code soon resource, not policy code
or weights. No usable checkpoint was verified in the checked public listings.
Original policy acquisition is **FAIL**; implementation has not started and
USS has not been silently replaced with another method.

The subsequent [expanded candidate comparison](60-following-candidate-comparison.md)
collects MiniCPM-RobotTrack, VLX-Go, OmTrackVLA, Offline EVT, OA-VAT and earlier
baselines against LightNav and USS. Source/checkpoint acquisition is recorded
separately from inference and app integration. This does not revise the selected
USS method or resolve its acquisition failure.

## 1. Identity, dates and sources

**USS: Unifying Spatial-Semantic Prompting for End to End Embodied Visual Tracking**.
First arXiv submission: **2026-06-24**; inspected paper: **v2, 2026-09-28**.

- [Paper and version history](https://arxiv.org/abs/2606.25880).
- [Full paper v2](https://arxiv.org/html/2606.25880v2).
- [Author-linked project URL](https://arescheah.github.io/uss-project-page/).
- [Resolved author project page inspected](https://aresxie.top/uss-project-page/).

USS was introduced before [LightNav-0](58-lightnav-research-and-puppypi-fit.md),
but has the later inspected paper revision. No verified direct LightNav/USS
comparison was found. Refer to the [comparison snapshot](56-following-sota-snapshot.md)
for dates and camera/prompt/protocol limits.

The project page is client-rendered. The acquired same-origin JavaScript bundle
contains a disabled **Code soon** button; no reusable code/checkpoint release
was verified there. This does not prove that private or alternate distribution
cannot exist. There is no original policy checkout/revision, trained-weight hash,
execution command or source license verified for integration. Paper access or
an open project page is not a license to redistribute an unverified implementation.

## 2. What problem it addresses

USS is an end-to-end learned policy for **embodied visual tracking**: the robot
moves to follow a designated target. It addresses the target-selection interface
explicitly, allowing an initial language description, point, bounding box or mask.
This is closer to the current app's desired "select this visible instance, then
Follow" interaction than a language-only model interface.

The evidence is principally for following human targets. Support for an arbitrary
prompt format does not establish successful following of an arbitrary orange
box, animal or handheld object. Those remain separate quality tests.

![USS architecture interpreted from the paper; not a runnable integration or app screenshot](design/2026-11-06-following-methods/uss.png)

## 3. Input: what the operator, camera and policy supply

| Input / state | Description in the paper | Fit / limit for the current app |
| --- | --- | --- |
| RGB observation history | Egocentric frames and a temporal memory bank | Matches camera modality; source order, timing and new gait/camera distribution still need evaluation |
| Initial target prompt | Text, point, box or mask supplied once when target is visible | Conceptually matches explicit source-bound selection; do not recompute prompts on later images silently |
| Prompt-specific policy | One policy instance trained per interface under the same recipe | Do not claim one checkpoint supports all four modes interchangeably |
| View configuration | Three views in main simulation evaluation, one in the reported physical deployment | Use the correct single-view trained policy; dropping camera inputs from a multi-view checkpoint is not established equivalence |
| Optional calibrated geometric encoding | Camera-aware 3D positional encoding for visual tokens | It is not an external target-depth map; the paper also describes using fused tokens when camera poses are unavailable |
| Trained weights and inference implementation | Required to instantiate the described network | Not verified as released; actual loader/preprocessing/API cannot yet be inspected |

The prompt identifies the first-frame instance and is held fixed thereafter.
For a mask, the paper describes an initial SAM2-generated region used as an
anchor. Our app's operator-approved SAM result is a plausible boundary input,
but source/decoder/coordinate equivalence cannot be claimed without the original
USS implementation and a paired test.

No external room map, target XYZ or separately provided predictive world model
is listed as a policy inference input. The paper's simulator/training pipeline
does use privileged geometry; do not mistake that for required physical runtime
input or feed such truth into our perception/control path.

## 4. It uses deep learning even though it is not an MLLM tracker

The paper describes pretrained **PE-Spatial-B16-512** visual encoding; the language
policy additionally uses a frozen **PE-Core-B16-224** text encoder. Attention-based
prompt fusion, temporal memory and a learned waypoint head turn observations
into action proposals. The last two visual-transformer blocks are fine-tuned
during the authors' training, with the rest frozen.

Reported configuration includes 10 abstraction queries per view, a 16-frame
memory bank and 10 future waypoints. A region pooling interface encodes box/point
prompts, while the mask condition enters through its memory anchor. These are
paper-described operations, not a verified local API or a reason to reconstruct
the method from scratch in Python.

**Non-MLLM does not mean non-neural, non-learned or heuristic.** The method needs
trained policy weights. A generic vision model plus a few handcrafted control
rules is not the original USS implementation.

## 5. Training world model versus inference memory

During training, USS uses a waypoint/visibility objective and an auxiliary
action-conditioned latent predictor with an EMA target encoder. It predicts
future internal features rather than reconstructing a complete room video.

The auxiliary predictor and EMA branch are **removed at inference**. Temporal
memory remains part of the deployed perception/policy. Therefore the app does
not need to build a room world model before using the described policy, and
running USS would not establish that the app has a learned room world model.
Its memory bank also does not replace the app's persistent observation history
or Mind Palace recorded-memory component.

The authors train on simulator observations and teacher waypoint/visibility
labels, followed by a DAgger-style stage. Training supervision and evaluation
truth are not physical runtime sensors. No training source, dataset package,
weights or reproduction of this recipe has been acquired/executed here.

## 6. Output: future ground-plane waypoints and presence

The reported policy predicts a sequence of **10 waypoints in a robot-relative
ground-plane frame**, plus per-view target-presence logits. Unlike LightNav's
explicit `(x, y, yaw)` pose decoder, the USS hardware description derives heading
from the trajectory direction. Do not assume the two return identical tensors,
coordinate signs, time bases or action APIs.

These waypoints describe proposed **robot travel**, not the target's measured
3D location. Presence logits are model visibility predictions, not calibrated
exact-instance identity verification, free-space clearance or execution ACKs.
The policy output is not a set of servo angles or torques.

The paper provides the method description, but an implementation has not been
verified. Do not invent a `uss.predict(...)` signature, numeric velocity horizon,
coordinate-unit conversion, checkpoint format or wire protocol.

## 7. How the authors describe real robot execution

The reported deployment uses a **Unitree G1**, one chest-mounted RealSense D455
camera supplying RGB, an Ethernet link and a remote **RTX 4090** server. The
presence of an RGB-D-capable camera does not establish that depth is a policy
input; the described observations are RGB.

```text
RGB history + initial spatial/language prompt
                    ↓
              USS policy on GPU
                    ↓
          robot-relative waypoint trajectory
                    ↓
       waypoint-to-velocity conversion on server
                    ↓
          G1's existing locomotion controller
```

Appendix D describes converting the **first waypoint displacement** over a fixed
time horizon into linear velocity `(vx, vy)`, and the direction to the **final
waypoint** over that horizon into yaw rate. The resulting `(vx, vy, yaw_rate)`
goes to the low-level controller. This is the described hardware execution,
not LightNav's odometry-aligned MPC stack and not direct joint-level control.

Do not infer from this description that every robot can track those velocities,
that no feedback/clock/limits are needed, or that we know all original constants.
Source-level execution details remain unverified until the code is acquired.

## 8. Simulator execution, loss handling and method conflicts

The paper's simulation evaluation transforms the first predicted waypoint into
world coordinates, snaps it to Habitat's navigation mesh and executes through
its tracker-motion routine. Simulator world pose/navmesh are part of that
evaluation machinery; they cannot be silently used as our robot's perception
or substituted for genuine Gazebo dynamics/gait.

It also describes optional use of the next preceding waypoint when all views
have low target presence. This is a declared historical-trajectory reuse policy,
not proof that a new target observation exists. It differs from the current
PuppyPi proposal's stop-on-loss/no-auto-resume contract.

Before integration, explicitly decide and evaluate this conflict. Do not silently
enable historical reuse, silently remove it and claim unchanged USS behavior,
or confuse an independent emergency Stop with a model-failure fallback. The
project's original-component fidelity and motion-acceptance gates still apply.

### 8.1 A person leaving the image: what can and cannot be claimed

The policy predicts target presence, and its memory/history can condition future
actions. Presence is an estimate, not certainty that the designated person is
absent or correctly identified. When the person is outside all camera views,
the current image supplies no direct observation of that person's new position.
Continuing a previously predicted trajectory is an attempt to bridge missing
evidence; it is not continuous visual observation or measured hidden location.

The paper's real-robot failure criterion includes switching to another person,
or turning away and then losing the target for more than five seconds or failing
to recover heading. That is an evaluator criterion, **not a guaranteed five-second
recovery capacity or a safe five-second motion timeout for PuppyPi**. The aggregate
320-trial result does not isolate a long-gap, same-person re-entry guarantee.

For this app, separately evaluate: brief exits at the left/right image edge,
occlusion without exit, a doorway/long absence, and reappearance beside a similar
person. Report switches, false presence, time unseen, recovery time and robot
motion while unseen. Returning to a plausible person is not automatically a
successful reacquisition of the designated instance. Original source/weights
are still required before any of these become project execution evidence.

## 9. Does it require retraining for PuppyPi?

The paper reports deploying its simulation-trained single-view policy on G1
without real-world fine-tuning. This supports trying a released pretrained
policy first **if it becomes available**; it is not a guarantee about PuppyPi.

Different platform adaptation and model adaptation are separate work:

| Work | Model training? | Current issue |
| --- | --- | --- |
| Match frame/prompt preprocessing and policy variant | No | Need original source/checkpoint to verify |
| Translate waypoint/velocity into supported robot motion | No, but can change the algorithm/contract | Need explicit adaptation and paired/closed-loop evaluation |
| Add timestamp, authority, limits and independent Stop | No | Application integration, not a replacement learned policy |
| Fine-tune on PuppyPi observations/actions | Yes | No selected original training entry point or dataset; not authorized/planned by merely citing the paper |

The current simulator rejects nonzero lateral velocity and supports forward/yaw.
USS's described output includes `vy`. **Silently setting `vy = 0` is not a proven
adaptation.** A reachable-trajectory/control design must be agreed and tested,
or the affected execution gate stays FAIL. Physical PuppyPi movement capabilities
must be verified separately from the current simulator interface.

## 10. Published performance and what it cannot establish

The main language-prompt benchmark reports **57 FPS on RTX 4090**. This is an
author-reported model rate, not source-to-action latency, an APK measurement or
a prediction of CPU performance. The paper lists separate prompt-variant rates;
do not assign the language rate to every mode or infer usable phone latency
by taking its reciprocal.

Main EVT-Bench results use three views. The single-view ablation uses box prompts
and reports DT SR 78.1%; this is not a same-condition comparison with LightNav's
language-prompt result. Spatial-prompt runs start with a visible resolved target,
whereas language must ground a description. Different initialization changes
what a higher success rate means.

The reported physical evaluation has 320 trials: four scenes × four prompt
types × 20 trials. Targets are people; the similar-person scene supports the
motivation for explicit selection. It does not qualify arbitrary object classes,
PuppyPi camera/gait, target-range precision or our app's safety/stop policy.
The paper reports a single trained instance/run per prompt modality rather
than a multi-seed uncertainty study. None of these results was reproduced here.

## 11. Integration opportunities and unresolved dependencies

| Current app capability / requirement | Potential use | Required missing evidence |
| --- | --- | --- |
| Exact frozen frame and mask approval | Initial spatial target prompt | Original prompt preprocessing, coordinates and paired output |
| Existing RGB source with identity/timing | Single-view observation stream | Correct released single-view policy and validated sampling |
| Original SAM registration | Explicit initial region | No automatic replacement of operator target with a new current-frame mask |
| Host inference worker boundary | Optional original USS process | Actual source/license/checkpoint/runtime and measured resource budget |
| Native gait/relay and Stop | Robot execution after approved adaptation | Planar/lateral compatibility, expiry, ownership and stopping evidence |
| Phone camera/Telemetry | Observe target, proposals, admitted commands and ACKs | New lifecycle/UI and real-phone qualification |

An original USS policy would supply its own learned target-conditioned waypoint
method. Do not bolt it onto Cutie/ViSP and claim the entire new hybrid is unchanged
USS. Such a composition would be another explicit research/design decision.

## 12. Acquisition and execution gates

1. Locate an actual author implementation and pretrained **single-view,
   prompt-specific** checkpoint; verify licensing and exact revision/weight hashes.
2. Clone it under ignored `.upstream/`, acquire original examples/materials and
   inspect preprocessing, prompt encoding, temporal memory, decoder, execution
   and target-loss policy. Missing source/weights remain FAIL, not a guessed API.
3. Run the original example, then paired project-adapter inputs without motion.
   Preserve original outputs and every patch/configuration difference.
4. Review model/execution compatibility with forward/yaw-only Gazebo and the
   existing stop-on-loss contract before enabling an autonomous owner.
5. Evaluate held-out target identity, moving camera, occlusion, latency/overload,
   missing model/source and cancellation; qualify simulator, phone and physical
   environments separately under the [Follow proposal](57-selected-object-following-proposal.md).

No original USS CLI, setup command or app entry point has been verified. There is
no supported PuppyPi `make uss-*` command, trained local model or completed Follow
integration. Do not replace a missing release with an independently re-created
network, generic GPT call, handcrafted planner or a scripted robot trajectory.

## 13. Local material provenance and evidence verdict

| Material / evidence | Actual state |
| --- | --- |
| Paper HTML | Fetched at `runs/2026-11-06-follow-sota/uss.html`; SHA-256 `9adb4858a8e93ea0cffccb2d84cb7360970e6d1925db9977ae5c0fa02b233614` |
| Author project HTML and same-origin JS | Fetched; disabled Code soon resource observed |
| Author project website source | Cloned and inspected at `4940a092419266650c7162c7919d1a64f979244b`; website only, no original policy/weights |
| Public release checkout/license | Not verified |
| Trained policy checkpoint/hash | Not verified |
| Original inference or training example | Not run |
| Project adapter, GPU inference, robot or phone | Not implemented / not run |

The [acquisition report](research/2026-11-06-follow-sota/report.md) and
[material inventory](research/2026-11-06-follow-sota/source-inventory.json)
preserve URLs, local paths and hashes, including the project JavaScript bundle.
The [standalone inspection record](design/2026-11-06-following-methods/source-inspection.json)
also retains the actual acquired paper hash. The
[schematic renderer](design/2026-11-06-following-methods/render_schematics.py)
creates the PNG/SVG architecture illustration without model/controller execution.
The diagram in this document is an authored paper interpretation, not a model
execution, screenshot or motion result. No deployment or method changed.
The user's current documentation changes remain uncommitted for a later batch.
