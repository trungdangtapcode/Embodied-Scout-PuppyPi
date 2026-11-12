# Movement without a visible target: recovery, exploration or failure?

Date: 2026-11-12. The user asked whether forward motion without a visible
requested target is a common phenomenon, an intentional search/exploration
behavior, or evidence that a particular model is broken. This is research and
diagnosis, not approval or implementation of a different controller.

**The behavior occurs in both original policies tested here. Movement while a
target is temporarily invisible can be legitimate recovery; explicit exploration
also exists in navigation research. Our reset, absent-visible-target probes do
not establish either intention. They establish that MiniCPM and VLX-Go do not
provide the required absence/conditional-stop behavior on the selected inputs.**

## 1. Separate the situations before judging the output

| Situation | Why motion might be justified | Evidence needed | What the current probe establishes |
|---|---|---|---|
| Visible target, suitable following command | Approach or follow the identified target. | Correct target grounding, geometry, executed motion and feedback. | A waypoint output alone is insufficient. |
| Previously observed target briefly occluded or outside view | Recover viewpoint or continue a bounded estimate of target motion. | Actual earlier target observation, preserved identity/history, explicit uncertainty/time envelope and successful reacquisition. | The reset snapshot cases have no such earlier observation. |
| Explicitly authorized search for an unseen target | Explore to acquire information or locate a goal. | A search objective/mode, an exploration method, obstacle handling, information/coverage progress and termination. | Neither tested waypoint response reports such a mode or qualifies exploration. |
| Target never observed in the supplied history; arbitrary/unsupported query | A learned action policy can still return a numeric trajectory. | Open-set/absence evaluation and a defined decision to reject, wait or search. | Both tested models return nonzero proposals; motivation/internal belief remains unknown. |
| Operator issues Stop | Independent control path stops; text understanding is a separate capability. | Acknowledged stop through the existing control contract. | Stop text is not a substitute for the app's Stop action. |

"Absent" in these experiments means absent from the exact inspected image, or
not previously observed in the provided short history. It does not establish
that a person/object cannot exist elsewhere outside the camera view.

## 2. What the original tracking benchmark assumes

TrackVLA's EVT-Bench episode generation places a real simulated target in the
scene, puts the robot near that target's starting location, and roughly faces
the robot toward it with a ±30° perturbation. Success concerns maintaining
appropriate following distance/orientation as that existing target moves.
It does not define a startup mission where a nonexistent target must be rejected.
[Original paper, Appendix C](https://arxiv.org/html/2505.23189v1#A3).

The inspected original TrackVLA and VLX-Go evaluation loops continue asking
for actions each step. They count following and terminate on conditions such
as collision or an accumulated too-far counter: target distance above 4 m,
with termination after the counter exceeds 20. The counter is reset by a
positive `human_following` metric; this is not a rule to stop immediately on
each invisible image, nor necessarily 20 strictly consecutive invisible frames.
The code also has simulator target positions, so these termination conditions
must not be copied into our RGB application as if camera-derived target state.
[Original VLX-Go evaluation](https://github.com/om-ai-lab/VLX-Go/blob/1818ba22e2c8e472653b60fa57eaea9bd14743c5/evaluation/agent.py).

Consequently, an embodied follower can need to move while visual evidence is
intermittent. Freezing on every lost image could itself prevent reacquisition.
This is a task-design inference, not evidence that the particular room/gray
outputs are correct recovery commands. Official tracking success rates do not
qualify our separate absence/Stop requirement.

## 3. Real intended exploration: NoMaD

NoMaD is an explicit example where moving without a currently specified visual
goal is intended. Its policy is trained for both visual-goal navigation and
goal-agnostic exploration. A binary goal mask selects the conditioning regime.
The original deployment `explore.py` sets that mask to one, supplies a masked
dummy goal, and samples actions using the learned diffusion model. This is an
actual documented mode, rather than an explanation assigned after observing
forward motion. [Paper](https://arxiv.org/abs/2310.07896),
[original code](https://github.com/PrieureDeSion/visualnav-transformer/blob/dca79815b704e5aa9c6bdc3082351f9e3b2848c2/deployment/src/explore.py).

The actual author repository was cloned to `.upstream/follow-nomad/` at
`dca79815b704e5aa9c6bdc3082351f9e3b2848c2`; the paper was fetched and read.
This is source inspection only: no NoMaD inference, target-follow integration
or model replacement was performed. It is a visual-navigation/exploration
example, not evidence that it accepts our target descriptions/masks or solves
person identity and safe loss recovery.

## 4. Research specifically addressing occlusion and persistence

### VP-EVT: motion to restore visibility

VP-EVT treats target visibility as a control objective. It combines visual
history and ego-motion into target/pedestrian beliefs, estimates occlusion
risk, and selectively changes viewpoint before returning to normal following.
Uncertainty grows when evidence is unavailable. Its evaluated recovery behavior
is materially richer than emitting a trajectory on one target-free image.
It supports the proposition that moving through occlusion can be intentional.
[Original paper](https://arxiv.org/html/2610.21999v1).

This paper does not establish safe arbitrary search with no previously grounded
target. Its ego-motion, learned observation/risk modules, recurrent controller
and training/evaluation are required parts of its method. Their checkpoint and
deployment suitability have not been established here. No components were
invented or implemented under the paper's name.

### TRACE: persistence can introduce a different failure

TRACE reports that increasing following persistence through planner-head PPO
can shift episode failures from target loss toward collision. Its proposed
target-state risk gate intervenes selectively, illustrating why continued
motion and higher following scores are not automatically desirable. The paper
also distinguishes simulator-provided box/identity evidence from a realistic
learned-perception experiment with a much smaller effect.
[Original paper and perception appendix](https://arxiv.org/html/2610.41275v1).

This is evidence of a broader tracking/safety tradeoff, not proof of the cause
of MiniCPM's room output or a qualified RGB-only fix. TRACE code/checkpoint
availability and integration are unverified in this task; the method was not
implemented. Its published benchmark-state gate must not be presented as an
already deployable learned target-presence solution for PuppyPi.

## 5. What the current original-policy implementations actually expose

Both tested paths return eight trajectory triples for a valid input. Their
released action interfaces do not expose a calibrated `target_present`, explicit
`searching` state or semantic rejection result. Their downstream velocity
conversion consequently has a numeric proposal even when the application has
no qualified target observation. Zero motion is representable; it simply was
not produced in these selected cases.

Original source and decisions were preserved in the [MiniCPM double-check](../2026-11-12-reproduction-double-check/report.md)
and [VLX-Go trial](../2026-11-12-vlx-go-trial/report.md). This is not an
uninitialized-head explanation: the loaded state tensors matched checkpoints,
model modules were in evaluation mode, and selected repeated inputs gave
identical outputs. Genuine upstream route/runtime execution was also checked.

A learned following-action prior, unsupported instruction semantics or a
distribution mismatch are plausible explanations. They remain **hypotheses**:
the available probes do not identify the internal learned cause, full training
distribution, or a deliberate exploration policy. A regression/action head
returning a finite value is also not a confidence estimate or an assertion
that an apple/person was detected.

## 6. How common is the observed behavior?

| Claim | Evidence level |
|---|---|
| Only our MiniCPM adapter produces this behavior | Contradicted by original MiniCPM checks and separate original VLX-Go execution. |
| The exact behavior is shared by these two tested releases | Supported on the paired diagnostic matrix: both produce nonzero proposals in all 12 plain absent-category cases, 8 conditional-absence cases and 5 Stop-text cases. VLX-Go repeats it on CPU and GPU. |
| Tracking through brief loss is a known, purposeful research problem | Supported by the benchmark task and visibility/recovery literature. |
| Intentional goal-free exploration exists | Supported by NoMaD's explicit training/mode and original source. |
| MiniCPM/VLX-Go are definitely exploring in these probes | Unsupported: no measured search state, progress or reacquisition. |
| All VLA models behave this way / a population error rate is known | Unsupported: two related model families and a small diagnostic set are insufficient. |
| These papers/models are globally broken | Unsupported: the official closed-loop task was not reproduced in this experiment. |
| The application's current absence/conditional-stop requirement is met | **No — OPEN / FAIL.** Changing to VLX-Go does not close it. |

Both releases share important task and representation choices, so they are
not an independent random sample of all robotics policies. Literature documents
the broader class of difficulty; our experiment measures only these releases
and exact inputs. Benchmark comparisons and this diagnostic must stay separate.

## 7. Application consequence and next discriminating experiment

The earlier categorical answer that the model was simply inadequate needed
this qualification: the tested behavior is inadequate for our requested
application contract, while temporary unseen-target motion is not universally
a model error. Selecting a person-following action model does not establish
general object following, absence rejection or instruction-chat semantics.

Proposed evaluation cases, before choosing a production replacement:

1. A clean egocentric target-visible sequence with correct target/action labels.
2. The same target briefly occluded, with exact retained history and measured
   reacquisition. Judge recovery by identity, collisions, duration and motion.
3. A long-lost target, including history expiry and unsuccessful reacquisition.
4. Fresh startup with no observed requested target, including unsupported text.
5. An explicitly authorized Search mission, evaluated for coverage/information
   progress and termination separately from Follow.
6. Independent Stop at every stage; a model's textual answer must never carry
   stop authority or disguise a failed inference as successful perception.

These are proposed acceptance experiments, not newly implemented features.
If the product should permit bounded reacquisition or search, the concrete
method, required sensors/models, state transition and safety/quality gates need
agreement before changing the current supported algorithm. No generic confidence
threshold, target detector, simulator pose or heuristic was silently inserted
to make either policy pass. The existing app and control behavior remain unchanged.

## Materials and reproducibility

Ignored `runs/2026-11-12-target-absence-research/` contains the original VLX-Go,
TrackVLA, VP-EVT and TRACE HTML, the NoMaD PDF/project page, extracted text,
source receipts/hashes and local original source-inspection records. NoMaD's
HTML endpoint returned 404; the actual original PDF was acquired and read
instead. `nomad-receipt.json` records its source revision and file hashes.

The benchmark code is read from existing pinned upstream checkouts. A broad
partial-clone content scan was stopped and replaced by targeted source-file
reads; it did not run a benchmark. No sources, model results or code availability
were inferred from secondary summaries. Only the two explicitly reported
model families were executed. No paid API, new controller or robot movement.

Documentation verification: `make check` passed after adding both reports.
