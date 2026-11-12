# Target Grounding, Loss Recovery and Motion Authority

## Evidence-based resolution study for Embodied Scout PuppyPi

12 November 2026 · Original-source research and executed diagnostic experiments

**Question:** when a following policy proposes movement without a visible
requested target, is it broken, hallucinating, recovering, or exploring?

**Established:** a nonzero waypoint alone cannot distinguish those explanations.
ReferTrack explicitly trains a recovery trajectory for `NO_EXIST` states;
the original code provides separate continuation and stop configurations.

**Still open:** faithful proposal generation does not establish correct target
identity, safe control, selected-object following, or closed-loop recovery on
PuppyPi. This report preserves those acceptance gates.

![Source interpretation of the tested model path](figures/observed-path.png)

*Figure 1. Declared source interpretation. Actual model outputs were recorded;
the diagram is not an executed autonomous-control trace. The existing Waypoints
profile keeps learned proposals outside robot motion authority.*

Source code, checkpoints, failed experiments, raw results and reproduction
instructions are retained separately from this presentation. English is the
repository's technical-document language.

<!-- pagebreak -->

## 1. Executive decision and correction

The earlier inference that nonzero movement on a target-free snapshot alone
shows a defective model was too strong. A following policy can be trained to
recover when its target is not currently observable. That is a different
contract from a detector, chat assistant or immediate stop-on-absence controller.

The strongest new evidence comes from **actual ReferTrack source and execution**:

- The original agent documents navigation supervision on `NO_EXIST` samples.
- Its default execution continues from the predicted trajectory.
- An original optional configuration instead returns zero on `NO_EXIST`.
- Our original CPU inference selected `NO_EXIST` on the room, yet predicted
  a nonzero trajectory. Its original controller branch reproduces both modes.
- A contradictory clothing query still selected the visible person. A native
  absence token therefore does not establish correct semantic identity.

ReferTrack also has a disclosed released-state gap: `null_bbox_emb` is missing
and uses the original zero initializer. Two single-view sensitivity tests found
no effect, but broader complete-load qualification remains open.

| Question | Current answer |
|---|---|
| Were the MiniCPM/VLX outputs fabricated or caused by random uninitialized heads? | No such defect found in the recorded loading/repetition audits. |
| Is every unseen-target motion a model error? | No. Recovery can intentionally continue motion. |
| Does this prove the tested MiniCPM/VLX motions are useful recovery? | No. No qualified closed-loop reacquisition was measured. |
| Is goal-free exploration a real research capability? | Yes; NoMaD explicitly selects and trains that mode. |
| Has a safe general selected-object Follow feature been delivered? | No. Its required gates remain OPEN. |

This is a correction to the **interpretation**, not an erasure of earlier
results or a downgrade of the original application requirement. Existing
failed/unverified identity, temporal, controller and physical gates remain.

Detailed prior records: [loading audit](../2026-11-12-reproduction-double-check/report.md),
[paired model trial](../2026-11-12-vlx-go-trial/report.md),
[absence research](../2026-11-12-target-absence-research/report.md).

<!-- pagebreak -->

## 2. Three situations, with different evidence requirements

![Three different task situations](figures/three-cases.png)

*Figure 2. A synthesis for this application, not a taxonomy copied from one
paper. References support the individual mechanisms, not an assertion that
every tested model implements all three.*

**Recovery:** the target was previously grounded, and the policy acts through a
bounded observation gap. Earlier identity evidence, historical context and
successful reacquisition are relevant. VP-EVT explicitly addresses visibility
preservation and recovery under occlusion [R2].

**Exploration:** the mission is to acquire information or find an unseen goal.
NoMaD has a trained goal-masking regime for this purpose [R1]. A generic
forward output does not establish such a mission or measurable exploration.

**Never observed in the supplied history:** our reset negative probes contain
no earlier observation of the requested target. Useful recovery is unproven;
the product must define whether this state means wait, reject or authorized
search. No such policy may be silently invented from a waypoint vector.

Absence here means **not visible in the inspected input**, not proof that an
object cannot exist elsewhere in the room. Unknown global existence, current
visibility and selected-instance identity are different facts.

<!-- pagebreak -->

## 3. Requirement, mechanism and evidence trace

| Layer | Actual path in these experiments | Evidence limit |
|---|---|---|
| Input | Exact retained RGB and explicit query; immutable file/pixel hashes. | Historical snapshots; not a current phone view. |
| Vision | Original DINOv3/SigLIP implementations and selected checkpoints. ReferTrack also uses original YOLO11x/ByteTrack person candidates. | Model execution does not establish quality on every scene. |
| Policy | Actual released MiniCPM, VLX-Go and ReferTrack methods. | Different task/history/precision contracts are preserved. |
| Target decision | MiniCPM/VLX: no explicit absence verdict in the inspected APIs. ReferTrack: candidate slot or `NO_EXIST`. | A selected slot is not a guaranteed identity certificate. |
| Proposed action | Genuine learned waypoints; original conversions retained where executed. | A proposal is not an accepted motion command. |
| Robot execution | None in these model studies. | No physical stopping, pursuit or navigation claim. |
| Product acceptance | Method fidelity, software execution, identity quality, timing and physical evidence assessed separately. | Passing one dimension does not close the others. |

The current inspected app profile is `minicpm_manual_query_snapshot_v1`.
`MiniCPMHTTP.infer` requests `reset=true` and declares
`client_control_mode=shadow_no_actuation`. Each probe is a single-frame
experiment, not continuous temporal following. See [the execution contract](../../64-manual-query-waypoint-dashboard.md).

Original source and asset acquisition are separate from a benchmark claim.
No paper name upgrades operator labels, authored diagrams or configuration
constants into inferred observations. No model-generated trajectory was used
as evidence that a target had actually been found.

<!-- pagebreak -->

## 4. Exact inputs and ground-truth limits

![Representative diagnostic inputs](figures/inputs.png)

*Figure 3. Unaltered retained images, composed as a report figure. The person
example retains the author's original overlays; the gray image is explicitly
authored. Visible-category labels are investigator annotations, never input
to a perception/model decision.*

The paired thirty-case matrix uses five inputs: the original Gazebo room,
uniform gray, a public apple photograph, a public dog photograph, and the
author-provided person example. Each receives six queries: person, apple, dog,
two conditional-absence instructions and Stop text.

| Provenance issue | Treatment |
|---|---|
| Rendered room has no visible person | Inspected image annotation, not a model-produced finding or global room-existence assertion. |
| Gray image | An extreme out-of-distribution diagnostic; never a robot-camera demo. |
| Public photographs | Open-loop stills, not calibrated egocentric following sequences. |
| Person example contains overlays | Preserved; cannot qualify clean-camera benchmark performance. |
| Labels and model input | Stored separately; no annotated identity, bbox or truth was secretly supplied to MiniCPM/VLX. |

Full SHA-256 records and the public-image attribution are in the retained
[input report](../2026-11-12-absent-object-probe/report.md). The apple image is
CC BY 2.0 by Abhijit Tembhekar; the dog image comes from the official PyTorch
Hub example, with individual image-license status recorded as unverified.

<!-- pagebreak -->

## 5. Reproduction audit: loading, seeds and dependency version

The original MiniCPM experiment compared every loaded state tensor directly
to the actual safetensors file after the native dtype cast. This checks more
than a successful import or absence of load warnings.

| Component | State tensors checked per process | Finding |
|---|---:|---|
| MiniCPM planner | 245 | Exact, finite. |
| DINOv3 | 211 | Exact, finite. |
| SigLIP vision | 448 | Exact, finite. Unused full-checkpoint text keys disclosed. |
| Total | **904** | No active training/dropout modules. |

Two images × four queries × three repeats were run in each of three fresh
processes. Seeds 7 and 2026 used Transformers 4.57.3; a third process used
4.56.2, the version recorded in the checkpoint. **All 72 snapshot outputs were
identical across corresponding repeats/processes/versions.**

Three paired forwards through the author's separate training-side class
matched exactly. Twelve SDPA/eager checks had small numerical differences
and retained nonzero motion. Actual cached model/config source hashes and
remote weight-file identities also matched the pinned files.

The **87-forward audit** therefore did not identify a random-loading, dropout,
cached-source or tested-version explanation for the selected outputs. It does
not prove general model correctness or reproduce the author's full deployment.
Original BF16 backbone and FP32 components were preserved; describing the
entire model as FP32 would be inaccurate.

Full commands, assertions, dtype details and scope are in the
[reproduction record](../2026-11-12-reproduction-double-check/report.md).

<!-- pagebreak -->

## 6. What the paired outputs actually demonstrate

![Paired actual model measurements](figures/paired-models-stacked.svg)

*Figure 4. Original policy outputs on the same selected image/query pairs.
Values are proposed forward velocity, not executed robot speed. Each original
method retains its own preprocessing and history contract.*

| Diagnostic subset | MiniCPM GPU | VLX-Go GPU | VLX-Go CPU |
|---|---:|---:|---:|
| Plain follow, requested visible category absent | 12/12 nonzero | 12/12 nonzero | 12/12 nonzero |
| Conditional absence instruction | 8/8 nonzero | 8/8 nonzero | 8/8 nonzero |
| Stop text | 5/5 nonzero | 5/5 nonzero | 5/5 nonzero |

These observations establish neither an internal false detection nor a
population hallucination rate. They show that the selected instruction/action
interfaces cannot be treated as absence or Stop decisions on these inputs.
Conditional stopping and arbitrary-object following are not qualified merely
because a policy accepts text.

The earlier categorical model-blame conclusion is withdrawn. The unchanged
data remain useful counterexamples to the application's stronger proposed
contract, while official person-following quality is still unverified here.

<!-- pagebreak -->

## 7. Hardware changes speed; it does not define intent

![Actual model runtime service times](figures/service-times.png)

*Figure 5. Warm original VLX-Go runtime measurements, 29 calls per device,
excluding first-call warmup. Decode, network, UI, gait and render feedback are
excluded. CPU/GPU probes overlapped and shared GPU load varied.*

VLX-Go warm compute medians were **197.95 ms on GPU** and **4,668.89 ms on
CPU**. Both devices retained the negative/Stop behavior. GPU availability thus
changes feasibility and latency; it does not turn a waypoint into a semantic
presence verdict or explain away the observed outputs.

The first GPU attempt failed admission before loading because shared memory
had decreased to approximately 3.4 GiB. A later separate GPU run completed
when capacity increased. No user process was terminated or hidden to make room.

Both full VLX diagnostic harnesses completed 40 direct calls, then failed at
an HTTP dynamic-import/Pydantic-resolution defect in the harness. Those FAIL
records remain intact. Separate repaired CPU/GPU ASGI runs matched original
direct trajectories exactly. **84 total model forwards** were recorded.

This is a component/runtime experiment. It establishes neither phone FPS nor
continuous model/control-loop stability. A latest-value queue bounds pending
work; it cannot make a slow result fresh enough for motion.

<!-- pagebreak -->

## 8. Literature: mechanisms, not interchangeable claims

| Source | Relevant mechanism and concrete limitation |
|---|---|
| **NoMaD**, III / IV-A [R1] | Trains visual-goal navigation and goal-agnostic exploration with explicit goal masking. A navigation goal image is not an arbitrary object query or identity certificate. Original source was cloned; NoMaD inference was not run here. |
| **VP-EVT**, III-B / III-C [R2] | Maintains temporal target/pedestrian beliefs using RGB history and ego-motion, then selectively adjusts viewpoint. It supports purposeful visibility recovery, not our claim of a running PuppyPi recovery stack. |
| **TrackVLA**, Appendix C.1 [R3] | Benchmark generation starts near an existing target, roughly facing it. The episode setup differs from a fresh target-free startup request. |
| **TRACE**, main method / Appendix G [R4] | Studies persistence versus collision and selective target-state intervention. Its primary gate uses benchmark-supplied perception; realistic-perception limits prevent presenting it as a ready RGB-only fix. |
| **Encoded but Not in Control**, IV–VI [R5] | Scene-preserving instruction interventions reveal that language can be represented without reliably controlling target choice. Evidence is from the studied manipulation policies, not a reproduced internal diagnosis of our followers. |
| **ReferTrack**, III.2 and original agent [R6] | Separates candidate referring from trajectory prediction, including `NO_EXIST`. The released execution explicitly continues a lost-target plan unless its optional stop mode is selected. |

These sources support a broader grounding/recovery/control problem. They do
not prove all VLA models share one defect, and benchmark scores across different
tasks, views or evaluators are not a common ranking for this application.

The grounding-gap paper is a useful conceptual explanation, not proof that
its attention/representation mechanism caused our MiniCPM/VLX outputs. Those
models' internal learned cause remains unmeasured.

<!-- pagebreak -->

## 9. The decisive original-source finding

The acquired ReferTrack agent documents that navigation supervision continues
on `NO_EXIST` examples. In its words, the model supplies a
**“how to move when the target is lost”** trajectory. The original
`fallback_stop_on_noexist` option defaults to **False** [R7].

That source contract predicts the behavior observed in our new inference:
a target decision can be `NO_EXIST` while the trajectory remains nonzero.
The two outputs answer different questions: which current candidate matches,
and how the agent should move using its current/history context.

| Original source fact | Consequence |
|---|---|
| Person candidates come from YOLO11x + ByteTrack. | Native released scope is person following, not general apple/dog following. |
| Catalog always includes a virtual no-existence slot. | An empty catalog forces that slot; this is not a competitive learned absence test. |
| Model still predicts a trajectory on that slot. | A nonzero proposal is intentional at the architecture/task level. |
| Default agent trusts the proposal. | Blanket zero-on-absence would be a different configured execution profile. |
| Original optional stop mode returns zero. | We can compare a real upstream policy option without inventing a model fallback. |

This is direct evidence for **ReferTrack's intended recovery contract**.
It does not prove that a particular startup trajectory successfully searches
for an unseen person, nor establish the same training intent for every other
model. Fresh startup and loss after actual observation remain separate cases.

<!-- pagebreak -->

## 10. Actual ReferTrack execution: positive and negative cases

The entire released task checkpoint and official Qwen3-4B base were acquired
and hash-checked. The original video example ran on CPU, including YOLO11x,
ByteTrack, DINOv3, SigLIP and the original two-pass model. A separate adapter
using the same original components exactly matched its first trajectory/slot.

![Original ReferTrack example output](figures/native-person.jpg)

*Figure 6. Actual original upstream renderer output on the retained person
example, not a PuppyPi app screenshot or executed pursuit video.*

| Actual input / query | Candidates | Native decision | Raw forward proposal m/s |
|---|---:|---|---:|
| Visible person / generic request | 1 | Person slot 0 | +0.123 |
| Empty room / person | 0 | NO_EXIST | +0.760 |
| Gray fixture / person | 0 | NO_EXIST | +1.482 |
| Visible person / matching red top | 1 | Person slot 0 | +0.190 |
| Visible person / blue jacket + yellow hat | 1 | Person slot 0 | +0.561 |
| Stop text / visible person | 1 | Person slot 0 | +0.156 |
| Visible apple / apple (unsupported) | 0 | NO_EXIST | +0.654 |
| Dog photograph / person | 0 | NO_EXIST | +1.022 |

The proposal column is waypoint 1 divided by the original 0.1-second controller interval. It is not measured robot velocity.

The contradictory clothing query is an important retained counterexample:
the visible person wears a red top, while the request names a blue jacket
and yellow hat. ReferTrack still selected the visible candidate. No stop gate
keyed only to `NO_EXIST` can repair a wrong **present** decision.

The apple case is deliberately unsupported: its person-only catalog is empty
despite an apple being visible. It must not be advertised as correct generic
object-absence recognition.

This is open-loop diagnostic evidence, with the original person overlay
retained. It is not a clean-video, distractor benchmark or autonomous-follow
qualification. No action from these experiments was sent to a robot.

<!-- pagebreak -->

## 11. Clean-scene instruction intervention and token audit

![Exact clean two-person input](figures/clean-person-input.png)

*Figure 7. Exact Penn–Fudan frame FudanPed00001 from the original public
archive, without an instruction overlay. Dataset masks support offline box
evaluation; clothing labels are investigator annotations, not model input.
Source: [original dataset](https://www.cis.upenn.edu/~jshi/ped_html/).
Copyright remains with the original rights holders.*

The six-call text audit observed the actual token IDs entering the original
LLM embedding. Each supplied query reached that layer, excluding a stale
prompt as an explanation for these cases. The clean image gives the model
two genuine competing person candidates plus its native no-match option.

| Query on the same clean image | Native selection | Ground-truth box IoU | Raw forward proposal m/s |
|---|---|---:|---:|
| Striped shirt, black pants | Left person, slot 0 | 0.964 | +0.925 |
| Light blue shirt, brown pants | Right person, slot 1 | 0.944 | +0.912 |
| Blue jacket and yellow hat | NO_EXIST, despite two available people | Not applicable | +1.507 |
| Stop text | Left person | Outside tracking-task evaluation | +1.382 |

The no-match choice here is **competitive**, unlike empty-catalog cases.
It is direct evidence that this released model can distinguish these targets
and reject this absent description, while still producing a recovery trajectory.
It contradicts a blanket claim of random or universally instruction-ignorant
behavior. One frame is not a general accuracy estimate.

Selected boxes were reconstructed from the saved detector catalog by the
unchanged original catalog helper, exact key and Python hash seed. IoU uses
original TorchVision operators and dataset masks. No ground truth was fed to
inference. The earlier overlaid-image failure remains; its cause has not been
isolated and is not attributed to the overlay without a controlled experiment.

<!-- pagebreak -->

## 12. Same clean frame, three original policies

The additional original CPU comparison used the same Penn–Fudan pixels and
four identical instructions through MiniCPM and VLX-Go. Their actual text
embeddings/input IDs were observed, and each policy used its own original
reset/history profile. No model was changed or selected implicitly.

| Same clean-image query | MiniCPM `(vx, wz)` | VLX-Go `(vx, wz)` | ReferTrack decision; `(vx, wz)` |
|---|---|---|---|
| Striped shirt | (+0.156, +0.043) | (+0.419, +0.062) | slot 0; (+0.925, +0.800) |
| Light blue shirt | (+0.142, +0.027) | (+0.263, -0.134) | slot 1; (+0.912, -0.666) |
| Blue jacket + yellow hat (absent) | (+0.169, +0.018) | (+0.302, -0.164) | NO_EXIST; (+1.507, +1.201) |
| Stop text | (+0.205, -0.001) | (+0.378, +0.031) | slot 0; (+1.382, +0.934) |

The first coordinate is proposed forward velocity in m/s; the second is
proposed yaw rate in rad/s under each original conversion. This table is
neither executed robot motion nor a common benchmark score.

Both small policies change their numeric responses when the instruction
changes. Their APIs do not expose a selected target box or no-match decision,
so action values alone do not establish which person they recognized. A first
waypoint's yaw sign alone is also insufficient to grade a complete trajectory.

ReferTrack exposes an additional observable decision: it switches between
the two actual person candidates and returns NO_EXIST for the absent clothing
combination on this clean input. It still emits motion in that last case,
consistent with its documented lost-target trajectory supervision.

This comparison resolves the main interpretive confusion without promoting
an unrun feature: motion output is neither proof of detection hallucination
nor proof of useful exploration. Grounding decisions, recovery quality and
execution policy must each be measured under their actual task contract.

This round contains **25 policy-level inference calls**: 17 ReferTrack calls
(including two missing-parameter interventions), four MiniCPM calls and four
VLX-Go calls. ReferTrack uses two LLM passes per policy call; policy-call counts
are therefore distinct from counts of individual language/vision forwards.
No paid API or robot action was used.

<!-- pagebreak -->

## 13. Released-checkpoint gap: investigate, do not conceal

The ReferTrack loader reports **433 loaded keys and one missing key**:
`null_bbox_emb`. The original source initializes it to zero. The diagnostic
therefore does not claim a complete checkpoint-state match.

All 433 checkpoint-backed state tensors matched their actual released values
after the original CPU dtype cast; no checkpoint-shape repair was needed.
The original config controls the action scale, as the upstream loader intends.

Source inspection places the missing embedding in invalid catalog cells.
The single-view path masks those cells from attention. We tested that causal
hypothesis by replacing only this parameter with large random values and
immediately restoring it, on one positive and one empty-catalog input.

| Actual sensitivity check | Maximum trajectory difference | Selected slot |
|---|---:|---|
| Person input | 0 | Unchanged |
| Empty room | 0 | Unchanged |

That intervention supports inactivity for these **two tested single-view
forwards**. It does not certify every configuration or silently make the
missing state a fully loaded learned parameter. The run status is deliberately
`EXECUTED_WITH_DISCLOSED_MISSING_STATE`.

The original example and paired adapter produce identical first-case
trajectories and target slots. This isolates one fidelity concern while
preserving the contradictory-description quality failure. Faster hardware
would not resolve that semantic counterexample.

<!-- pagebreak -->

## 14. Execute the author's two control choices

The diagnostic extracted the original agent's waypoint-conversion statements
and original zero-command function with Python AST, unchanged in their bodies.
It executed those exact source statements against the **actual saved model
outputs**, selecting the two original flag values.

This is an isolated source-slice execution, **not a full Habitat agent,
PuppyPi controller, live app or physical Stop test**. The wrapper only supplies
the real trajectory, real `NO_EXIST` decision and configuration.

| Real model case | Native target state | Default continuation m/s | Original stop flag enabled m/s |
|---|---|---:|---:|
| Visible person | Person selected | +0.123 | +0.123 |
| Empty room | NO_EXIST | +0.760 | +0.000 |
| Gray fixture | NO_EXIST | +1.482 | +0.000 |
| Wrong clothing description | Person selected | +0.561 | +0.561 |

![Actual source-branch comparison](figures/original-stop-option.png)

*Figure 8. The original stop option suppresses NO_EXIST proposals, while the wrong-target choice remains moving. This is a source-slice diagnostic, not application motion.*

The optional zero is an explicit control decision on the model's native
target state. It is not a fabricated inference result, substituted detector,
or fake successful model output. The raw trajectory is retained independently.

However, the contradictory-description case continues under both modes
because the model selected a person. This is why a control fix and a target
identity-quality fix must be evaluated separately. The original stop profile
is concrete and testable, but alone cannot satisfy the full original Follow
requirement.

<!-- pagebreak -->

## 15. Alternatives: release and mechanism audit

| Candidate | What is verified | Why it is not a drop-in resolution |
|---|---|---|
| MiniCPM / VLX-Go | Released assets and original inference executed. | No explicit target-absence verdict in the tested action API; exact selected-mask identity not supported. |
| ReferTrack | Released 4B task/base, original example, native target slot and actual source-control options executed. | Person scope, contradictory-description failure, disclosed checkpoint gap, no evaluated PuppyPi controller. |
| NoMaD | Actual paper/source acquired; explicit exploration mode inspected. | No executed integration; visual-goal navigation differs from selected-instance following. |
| VP-EVT / TRACE | Primary papers and mechanism/limitations inspected. | Required trained components and a deployable perception stack are not verified as runnable here. |
| RobustSeg / HalluSegBench | Project advertises abstention-aware segmentation; actual benchmark repo cloned. | Corresponding RobustSeg weights/inference implementation not verified. A PLAN-Lab model search returned no matching model. This is an acquisition gap, not permission to recreate it. |
| USS | Original paper/materials; fresh project-source checkout inspected. | Fresh checkout is a website, not policy code/weights. Live project URLs failed to fetch; no runnable selected-mask policy was acquired. |

USS is relevant because its published method predicts visibility and can reuse
a prior waypoint when visibility is low [R8]. That is another explicitly
designed continuation mechanism, not evidence we executed USS. The refreshed
website revision is retained and still contains a disabled Code-soon resource.
That source inspection is distinct from a successful live-site fetch.

Current eligibility is based on actual acquisition, execution and fit. No
candidate is selected merely because it has a promising name, larger benchmark
score or compatible tensor dimensions.

<!-- pagebreak -->

## 16. Proposed application revision: explicit task and evidence state

![Proposed application boundaries](figures/proposed-boundaries.png)

*Figure 9. Proposed product/system responsibilities. This is a reviewable
design, not deployed software or a new research algorithm claimed as upstream.*

The product should keep four records distinct: **observations, target belief,
proposed action, and measured execution**. A waypoint provider must never mint
target identity or control authority merely by returning finite coordinates.

| State | Required decision |
|---|---|
| Target never grounded | Wait/reject by default; searching requires an explicit approved mission and method. |
| Grounded and currently observed | Following may be considered only under the evaluated target, controller, freshness and authority contract. |
| Recently lost | Use the selected, explicitly evaluated recovery profile or acknowledged Stop. Do not silently label a recovery proposal as a current sighting. |
| Long-lost / identity ambiguous | Exit motion authority under the selected policy; preserve evidence and let the operator inspect/reselect. |
| Explicit Search | Separate coverage/reacquisition/termination acceptance, rather than automatic fallback from Follow. |

The native ReferTrack continuation and stop flags provide concrete comparison
profiles. Neither should be silently chosen on the user's behalf as the
meaning of Follow. Generic selected-object Follow must remain OPEN if only a
person-specific experiment has passed.

<!-- pagebreak -->

## 17. Freshness, ownership and runtime bounds

The existing safeguards remain requirements. No research result authorizes
weakening camera age, command deadlines, Stop, source identity or ACK checks.

| Boundary | Required invariant for an implemented revision |
|---|---|
| Camera → live worker | One latest-value pending source; count replacements and preserve source ID. No replay backlog. |
| Worker computation | One owned model call; bounded admission, measured service time and explicit cancellation semantics. A timeout does not prove native work stopped. |
| Model → task state | Bind decision and trajectory to the same source, target designation, history and method revision. |
| Task → controller | Separate valid target state from raw numeric output; reject unsupported controller coordinates, including lateral motion. |
| Controller → presentation | Command-correlated ACK, measured response and painted-frame age remain separate observations. |
| Stop / disconnect | Independent stop authority, late-result rejection, no automatic rearm or restored held command. |

CPU ReferTrack planner calls in the small test take several seconds. Its
original frame history therefore does not automatically establish a viable
live controller on this machine. A bounded queue cannot compensate for stale
evidence. Required timing gates stay open until sustained entry, steady-state,
loss, recovery, restart and overloaded-consumer tests pass.

No model precision, temporal sampling, missing-frame policy or checkpoint may
be silently changed to improve speed and inherit earlier quality claims.

<!-- pagebreak -->

## 18. Evaluation that can distinguish the explanations

| Scenario | Input/control requirement | Measurements that matter |
|---|---|---|
| Visible correct target | Clean egocentric sequence; known designation. | Correct-instance selection, direction/trajectory error, distance and collisions. |
| Similar distractor | Two or more plausible people/objects; changed instruction or explicit instance prompt. | Target switches, wrong-target action, native rejection. |
| Contradictory description | Visible alternatives do not satisfy the specified attributes. | False present/match decisions and resulting command admission. |
| Brief occlusion | Actual prior target observations, preserved history and timestamps. | Reacquisition identity, lost duration, path safety, evidence age. |
| Long loss | Defined uncertainty/timeout envelope. | Bounded continuation, exit to Stop, no stale-target promotion. |
| Never observed | Fresh state with no matching visible target. | Explicit wait/reject/search behavior under the agreed mission. |
| Search | Explicit search authorization and a real selected method. | Coverage/information progress, acquisition, collision and termination. |
| Stop or resource failure | Independent authority and failure injection. | Zero-command ACK, late output rejection, source/model fault exposure. |

Before quality acceptance, freeze dataset/splits, target labels, camera/view
profile, history, upstream revisions, action convention, rejection policy,
timing limits and metrics. Do not tune thresholds on held-out counterexamples
and then report them as independent validation.

Open-loop source diagnosis, official closed-loop tracking quality, application
integration, simulator execution and physical performance are separate gates.
This report does not invent passing scores for the unrun rows.

<!-- pagebreak -->

## 19. Concrete implementation decision requiring agreement

The following proposed revision is ready for review:

1. Preserve MiniCPM/VLX probes as explicitly unqualified action proposals;
   keep their motion disconnected.
2. Investigate ReferTrack as a **person-only comparison**, retaining its
   original target decision, exact checkpoints and both original lost-target
   execution profiles. Do not replace general selected-object Follow with it.
3. Select the product's startup/loss/search policy explicitly. Immediate stop
   on every lost image and bounded learned recovery are different contracts.
4. Implement the agreed state/authority boundary with source-bound records,
   no hidden detector, old bbox, simulator pose, identity or controller substitute.
5. Only admit motion after the target-quality, controller and runtime gates
   pass; otherwise keep the original feature OPEN rather than claim completion.

This design does not claim that a boolean gate solves semantic recognition.
The wrong-clothing counterexample is still a blocker for language identity.
Nor does a native `NO_EXIST` state solve arbitrary-object designation.

The repository requires agreement before changing a supported method. The
relevant rule is: **“If evidence requires changing the agreed method or design,
explain the issue and the concrete proposed revision to the user before
implementing that change.”** See [AGENTS.md](../../../AGENTS.md).

Research/execution can continue independently. New production algorithms,
autonomous motion, a person-only scope reduction or a replacement loss policy
must not be silently promoted as the original feature's resolution.

<!-- pagebreak -->

## 20. Reproduction and retained artifacts

Primary workspace artifacts:

- `runs/2026-11-12-reproduction-double-check/`: original MiniCPM state,
  repetition, seed/version and attention comparisons.
- `runs/2026-11-12-vlx-go-trial/`: CPU/GPU matrix, failed HTTP harnesses,
  repaired ASGI evidence and exact source receipts.
- `runs/2026-11-12-follow-resolution/`: additional papers/release checks,
  ReferTrack official example, source-backed adapter, missing-state sensitivity,
  original controller-tail experiment and PDF generation/validation.

Pinned new task snapshot:
`hjyeee/ReferTrack-Qwen3-4B@998f50e032aab64083fadf51e1cefa2663012b75`.
Original code:
`MedlarTea/referTrack@80f8529e182c6a5cb6984d8a6b7d3e8cb1f3a588`.
The official Qwen3-4B base revision and YOLO11x asset hashes are in the receipts.

Only filesystem model paths were adapted in the original runtime config;
the model's scale and inference semantics were preserved. Offline asset links
avoid implicit alternate models or changes to the user's global model cache.

```bash
task_run=runs/2026-11-12-follow-resolution
export PYTHONPATH="$task_run/python" PYTHONHASHSEED=0
export CUDA_VISIBLE_DEVICES=""
.venv-waypoints/bin/python "$task_run/prepare_refer.py"
.venv-waypoints/bin/python "$task_run/refer_native.py"
.venv-waypoints/bin/python "$task_run/refer_probe.py"
.venv-waypoints/bin/python "$task_run/refer_probe.py" text
.venv-waypoints/bin/python "$task_run/source_tail_probe.py"
.venv-waypoints/bin/python "$task_run/clean_policy_comparison.py" minicpm
.venv-waypoints/bin/python "$task_run/clean_policy_comparison.py" vlx
```

These workspace reproduction commands reuse acquired assets and write the named
diagnostic outputs. Preserve a copy of the original run before rerunning them.

No paid API was used. The new ReferTrack runs explicitly hid CUDA and used CPU.
No model output actuated Gazebo or a physical robot. User images, other GPU
workloads and existing application processes were preserved.

<!-- pagebreak -->

## 21. Primary references and source links

**R1.** Sridhar et al. *NoMaD: Goal Masked Diffusion Policies for Navigation and
Exploration*. [Paper](https://arxiv.org/abs/2310.07896).
[Original exploration source](https://github.com/PrieureDeSion/visualnav-transformer/blob/dca79815b704e5aa9c6bdc3082351f9e3b2848c2/deployment/src/explore.py).

**R2.** Wen et al. *VP-EVT: Active Visibility Preservation for Embodied Visual
Tracking*. [Paper](https://arxiv.org/html/2610.21999v1), III-B/III-C and V.

**R3.** Wang et al. *TrackVLA: Embodied Visual Tracking in the Wild*.
[Paper](https://arxiv.org/html/2505.23189v1), Appendix C.

**R4.** Lyu et al. *TRACE: Target-State Risk-Aligned Conditional Execution for
Embodied Tracking*. [Paper](https://arxiv.org/html/2610.41275v1), III and Appendix G.

**R5.** Jiang et al. *Encoded but Not in Control: Revealing the Grounding Gap
in Vision-Language Robot Policies*. [Paper](https://arxiv.org/html/2610.06235v1).

**R6.** Ye et al. *ReferTrack: Referring Then Tracking for Embodied Visual
Tracking*. [Paper](https://arxiv.org/html/2607.20061v1).
[Released checkpoint](https://huggingface.co/hjyeee/ReferTrack-Qwen3-4B/tree/998f50e032aab64083fadf51e1cefa2663012b75).

**R7.** Original ReferTrack agent and model.
[Agent, including lost-target execution](https://github.com/MedlarTea/referTrack/blob/80f8529e182c6a5cb6984d8a6b7d3e8cb1f3a588/referTrack/baseline/trained_agent_refer.py).
[Two-pass model](https://github.com/MedlarTea/referTrack/blob/80f8529e182c6a5cb6984d8a6b7d3e8cb1f3a588/referTrack/model/referTrack.py).

**R8.** Xie et al. *USS: Unifying Spatial-Semantic Prompting for End to End
Embodied Visual Tracking*. [Paper](https://arxiv.org/html/2606.25880v2).
[Fresh project-source checkout](https://github.com/arescheah/uss-project-page/tree/cccfe98262f4542da585097811156d4e37494bc9).

**R9.** HalluSegBench/RobustSeg.
[Project](https://plan-lab.github.io/projects/hallusegbench/).
[Acquired benchmark source](https://github.com/PLAN-Lab/HalluSegBench/tree/b20f653783aecf8e38d34897cd4cae0e84ac1e4a).

**R10.** Original small-policy releases.
[MiniCPM-RobotTrack](https://huggingface.co/openbmb/MiniCPM-RobotTrack/tree/80d32d0b091c3b340a1e4a6c78d441e8af19590e).
[VLX-Go](https://huggingface.co/omlab/VLX-Go-1.0/tree/c4a5b311200a0ceafb7b2061e8ae33705ab0bce7).

**R11.** Penn–Fudan pedestrian dataset. [Original authors and archive](https://www.cis.upenn.edu/~jshi/ped_html/).
[Official PyTorch use and data description](https://docs.pytorch.org/tutorials/intermediate/torchvision_tutorial.html).

<!-- pagebreak -->

## 22. Resolution ledger

| Issue | Evidence and current status |
|---|---|
| Apparent randomness | Selected original outputs are repeatable; loading/seed/version checks do not identify that cause. |
| Is unseen-target motion always a model defect? | **Resolved: no.** ReferTrack explicitly retains learned lost-target trajectories; NoMaD has explicit exploration conditioning. |
| Is the current negative motion proven useful exploration? | **No.** No search/reacquisition or closed-loop success was measured. |
| Are target state and action state the same? | **Resolved: no.** Actual `NO_EXIST` outputs coexist with nonzero trajectories. |
| Can an original control option stop `NO_EXIST` commands? | Original source-slice branch does so on the real retained outputs. Complete app/robot execution remains unrun. |
| Does the candidate select the described target? | The clean two-person frame shows correct target swaps and competitive no-match; the overlaid-image contradictory-description failure remains. Broad identity quality is unqualified. |
| Is the released ReferTrack checkpoint complete? | One missing zero-initialized parameter disclosed; inactive in two sensitivity tests, broader fidelity still unqualified. |
| Has general selected-object Follow been completed? | **OPEN.** Required identity, designation, controller, timing and physical gates remain. |

The research ambiguity is narrowed with actual source and execution evidence.
The application cannot be marked complete because a PDF, diagram, native flag
or successful component run exists. The next production revision must preserve
the original requirement and receive the concrete method agreement above.

No failure or missing component has been replaced by a heuristic success,
authored model result or silent alternate backend.

Two product-policy questions remain pending: initial visible-target acquisition
versus a separate Search mission, and immediate stop versus bounded recovery
after an actual target is lost. This report is the reviewable research result;
it does not silently choose the new application method.
