# Selected-object following for PuppyPi and the phone console

Date: 2026-11-06. Status: **PROPOSED; not implemented or motion-qualified**.
The user requested this detailed proposal. That request authorizes documentation,
not activation of autonomous motion or removal of the stationary tracking guard.

## 1. Product outcome and decision

The requested outcome is: **select a visible physical instance in the phone
camera view, explicitly start Follow, and have PuppyPi move after that same
instance while exposing what the robot sees, commands and actually executes**.
Stopping, target loss, stale evidence and manual takeover must have observable,
bounded behavior. A moving overlay alone does not satisfy this requirement.

Recommended first integration to evaluate:

- Original **SAM 2.1 Hiera tiny** for operator-guided initialization.
- Original **Cutie base-mega** for future-frame instance-mask propagation on a
  separately allocated host GPU.
- Original **ViSP v3.7.0** visual-servo components in an isolated native C++
  process, after choosing a valid feature/depth model for PuppyPi geometry.
- A project-owned Follow coordinator for evidence admission, exclusive motion
  ownership, expiry, cancellation and UI state. It must not replace the original
  tracking or servo algorithms with a custom Python PID.
- The existing native Gazebo/PuppyPi adapter boundary for execution and local
  watchdogs, with explicitly reviewed additions for Follow authority/deadlines.

This is a **new composition of upstream components**, not an implementation of
the full Follow Anything, USS or LightNav method. It is a practical candidate
for the current selection UX; it is not established as the most accurate or
fastest embodied-following system.

**Important feasibility correction:** SAM/Cutie + ViSP is not yet a complete
method for arbitrary-object forward following with one RGB camera. ViSP still
needs a defensible feature interaction model and depth/scale assumptions.
Neither a mask centroid nor mask area automatically supplies those. Section 4
keeps this decision explicit instead of fabricating a meter distance or quietly
downgrading the original Follow requirement to camera centering.

![Proposed deployment and authority boundaries; not an executed trace](design/2026-11-06-selected-object-following/architecture.png)

## 2. What exists and what is missing

| Capability | Actual evidence | Missing for this proposal |
| --- | --- | --- |
| Exact camera-source registration and selection | Original SAM, operator approval, frozen-source lineage and Library workflows have native simulator/software evidence | New Follow transitions and real-phone acceptance |
| Future-frame segmentation | Original SAM/Cutie ran through the real app on GPU in a short stationary scene | Ego-motion, moving-target, distractor, occlusion and sustained quality |
| Visual-servo framework | Original ViSP Pioneer numerical example built and executed on CPU | Mask-to-feature adapter, valid ranging/geometry, app/native integration |
| Manual motion and Stop | Native Gazebo command/ACK/motion evidence; a phone movement/release subset | Autonomous owner, takeover races, qualified physical stopping |
| Full selected-instance Follow | No executed end-to-end pipeline | **OPEN: all required software, quality, timing and deployment gates below** |

The latest [GPU presentation experiment](research/2026-11-05-tracking-presentation/report.md)
reported: SAM preview 537 ms; Cutie step P50/P95 32.8/41.2 ms; steady published
outputs 5.05 FPS; browser paints 3.92 FPS; estimated same-host capture-to-paint
age P95 691 ms; sampled owned GPU use 1,486 MiB. The primary tracking run was
approximately 15 seconds. These are historical measurements of that configuration,
not a new result, a sizing guarantee or moving-robot acceptance.

The current application intentionally blocks Arm during active tracking with
`TRACKING_STATIONARY_ONLY` in `teach_and_find/mobile/runtime.py`. Leave it intact
until a separate Follow lifecycle replaces the relevant exclusion deliberately.
Existing manual drive, registration and stationary tracking keep their contracts.

## 3. Research basis, reuse and alternatives

### 3.1 Required direct implementation reuse

| Component | Acquired upstream revision | Planned direct call / actual status |
| --- | --- | --- |
| [SAM 2](https://github.com/facebookresearch/sam2) | `2b90b9f5ceec907a1c18123530e92e794ad901a4` | Existing `SamImageModel` and original image predictor; required tiny checkpoint/hash stays frozen |
| [Cutie](https://github.com/hkchengrex/Cutie) | `ec5cdd4cf16f75c73ad785a2f96fb97dbad4125a` | Existing `TrackingModels` invokes original `CUTIE` / `InferenceCore.step`; required base-mega checkpoint/hash stays frozen |
| [ViSP](https://github.com/lagadic/visp) | `7ba10de1217603b0593f6aa8346fdbad738c7c4c` (`v3.7.0`) | Call original `vpServo` and applicable original feature/moment classes; only the original numerical tutorial has run |
| [Follow Anything](https://github.com/alaamaalouf/FollowAnything) | `6022cacb5c014817292c75046c923a0ae2743558` | Source/interface reference only; no FAn inference or drone controller integration |

Checkpoints, preprocessing, FP32 behavior, source integrity and the disabled SAM
postprocessing configuration remain as recorded in the existing adapters. Any
change to precision, internal resolution, memory cadence, temporal sampling or
checkpoint is a separate versioned experiment, not an automatic optimization.
Checkpoint hashes are already enforced in `teach_and_find/tracking_models.py`.

ViSP source is locally pinned under `.upstream/follow-visp/`. Relevant originals:

- `tutorial/robot/pioneer/tutorial-simu-pioneer.cpp`: two-axis control with an
  actual point, known depth, camera/base transforms and original `vpServo`.
- `example/servo-pioneer/servoPioneerPoint2DDepth.cpp`: calibrated blob-area depth
  approximation, not generic metric ranging for arbitrary selected objects.
- `modules/core/include/visp3/core/vpMomentAreaNormalized.h`: normalized-area
  feature depends on desired depth and desired surface.
- `modules/visual_features/include/visp3/visual_features/vpFeatureMomentAreaNormalized.h`:
  interaction model uses object-plane coefficients.
- `modules/visual_features/src/visual-feature/vpFeatureMomentGravityCenter.cpp`:
  mask centroid dynamics include area/moment/plane terms; a changing silhouette
  is not automatically a persistent 3D point.

These findings prevent copying the Pioneer point controller and simply replacing
its point with an arbitrary mask centroid. Paired original/adapted feature and
control-law outputs must be checked before any moving experiment. Hashes for
the additionally inspected files are in the [proposal source record](design/2026-11-06-selected-object-following/source-inspection.json).

The [original visual-servo tutorial](https://visp-doc.inria.fr/doxygen/visp-daily/tutorial-simu-robot-pioneer.html)
and [Chaumette/Hutchinson Part I](https://web.mit.edu/amcp/OldFiles/drg/Chaumette_Part_I.pdf)
are the control references. ViSP's GPL-2.0-or-later/professional licensing and each
model's licenses must remain recorded when deciding distribution. A separate
process is an architectural boundary, not an assertion that licensing obligations
disappear.

### 3.2 Why the current SOTA recommendation is a different decision

[LightNav-0](https://github.com/lightorigins/LightNav-0) is the first candidate
for a separate released monocular learned-following benchmark. Its inspected
interface takes RGB history and language, not the operator's arbitrary mask.
The upstream deployment describes a GPU host and a thin robot client, typically
four input frames per second; it does not prove our latency or exact-instance
binding. Its documented roughly 15 GB runtime allocation / 24 GB GPU recommendation
is materially different from the small SAM/Cutie trial.

[ReferTrack](https://github.com/MedlarTea/referTrack) has released source/model,
but its inspected video path builds a person catalog. [USS](https://arxiv.org/html/2606.25880v2)
directly supports point/box/mask designation; its inspected project page currently
advertises Code soon. Neither language substitution nor forced target-slot
injection is part of this proposal. Full details are in the
[dated SOTA audit](56-following-sota-snapshot.md).

Detailed independent candidate records are available for
[LightNav-0](58-lightnav-research-and-puppypi-fit.md) and
[USS](59-uss-research-and-puppypi-fit.md), including original waypoint semantics
and the distinction between model inference and robot execution requirements.

The [LightNav/USS comparison](56-following-sota-snapshot.md#lightnav-0-versus-uss-chronology-deep-learning-and-comparison-limits)
also records publication/revision dates, both deep-learning architectures and
the absence of a verified direct comparison. This does not select a replacement
method or change this proposal's acceptance gates.

### 3.3 Input compatibility: RGB inference is not the whole robot stack

The current user constraint is one streaming 2D RGB camera, without an external
world model. A prebuilt world model/map is not a universal requirement for visual
following. Learned policies can infer robot-relative waypoints from RGB history;
this does not turn their output into measured metric depth or prove transfer to
PuppyPi. Runtime sensor input, learned checkpoint priors and downstream execution
inputs must be distinguished.

| Path | Actual input boundary | Fit to the present camera-only constraint |
| --- | --- | --- |
| Existing SAM/Cutie perception | Exact RGB anchor + approved point/box/mask; later ordered RGB frames and internal tracker memory | Matches current selection data; outputs masks, not robot velocity or measured range |
| Proposed original ViSP control task | Visual features, selected interaction/range model, intrinsics and camera/base geometry | The missing feature/range assumptions remain Section 4's gate; raw video alone is not sufficient for the proposed full task |
| LightNav original inference server | Per-connection RGB history; request `seq`, JPEG image, language instruction | One RGB camera fits the model interface; operator-mask designation is still missing |
| LightNav original ROS2 MPC deployment | Model waypoints plus timestamped `odom` pose history at image capture | The original stack requires odometry; present Gazebo diagnostic ModelStates must not supply a hidden control substitute |
| ReferTrack inspected video runner | RGB video + language; its original online YOLO/ByteTrack person catalog and history | Source accepts ordinary video; not an arbitrary-object operator-mask interface or a demonstrated PuppyPi executor |
| USS single-view policy in the paper | RGB observation history + initial text/point/box/mask prompt, with a separately trained policy instance per interface | Fits the sensor/prompt concept; source/checkpoint release is unverified. Main simulation comparisons use multiple views |
| Nav2 Following Server | Timestamped target pose topic or tracked TF frame, plus the relevant robot transforms | A 2D mask/box is not this input; a valid pose producer is missing |

The additional inspected original LightNav files are
`robot_deploy/README.md` and `robot_deploy/src/vln_mpc/README.md` at the source
pin in document 56. They specify odom history, capture-time alignment and a
10 Hz CasADi MPC. The [original MPC interface](https://github.com/lightorigins/LightNav-0/blob/main/robot_deploy/src/vln_mpc/README.md)
cannot be described as camera-only execution merely because the model server
accepts JPEGs. Selecting another execution path would require separate design
and evaluation; it is not an implicit fallback.

[USS Section 4.1 and deployment appendix](https://arxiv.org/html/2606.25880v2)
describe a single-camera real-robot policy, while its benchmark configuration
uses three views. The latent world-model predictor/EMA branch is training-only
and removed at inference. We do not need to supply a separate room world model
to that described inference interface; this availability finding does not make
an unreleased policy executable or establish arbitrary-object quality.

### 3.4 What "position" means when the only sensor is RGB

Receiving an RGB frame does not mean the application already has a physical
target position. Three different quantities must not share an ambiguous
`position` label:

| Quantity | Example, illustrative only | Current project interpretation |
| --- | --- | --- |
| Image position | A mask centroid at pixel `(u, v)`, or a box covering part of the frame | Original SAM/Cutie can produce 2D regions; these are pixel coordinates, not meters |
| Target position relative to camera/robot | Target is 1 m ahead and 0.3 m to the left | No qualified generic selected-object metric position producer exists in this Follow path |
| Robot motion / odometry | Since capture, the robot moved 0.05 m and turned 4 degrees | No qualified producer has been integrated for the original LightNav MPC path; commanded motion or diagnostic simulator truth cannot stand in for measured/estimated motion |

A target's relative position does not require a global room coordinate or GPS.
It can be expressed in a local camera/robot frame. The coordinate frame, axis
convention, units, source time and uncertainty must accompany it. Camera optical
depth and robot-forward displacement are related by calibration; they are not
interchangeable field names. Odometry describes robot motion, not the target's
image position, and does not by itself locate the target.

For example, a smaller object nearby and a larger object farther away can occupy
the same image box. Even for one selected object, rotation or occlusion can
reduce its mask area without increasing its physical distance. Calibration can
relate pixels to viewing direction; it does not independently reveal the unknown
object's physical scale. See Section 4.3 for the preserved proposed counterexample.

This is **not a claim that RGB-only following is impossible or that additional
hardware is mandatory**. A released learned policy may predict actions/waypoints
directly from RGB history, using its trained priors, without exporting target
depth. A geometric estimator may recover useful position under explicit motion,
scale or scene assumptions. Either path needs its actual implementation and
evaluation; the existence of input images does not establish those missing stages.

The gaps in Section 3.3 are therefore different:

- SAM/Cutie already provides the image-region stage, not action generation.
- The proposed ViSP composition lacks a valid arbitrary-target feature/range
  model for translation. Nav2 instead lacks the target-pose/TF producer it expects.
- LightNav's model can consume our image modality, but exact operator-mask
  designation and its original MPC's odometry dependency remain unresolved.
- USS matches RGB plus initial spatial prompting in the described single-view
  policy; the presently unverified code/checkpoint release is the blocking gap.

Do not describe all of these as "missing a world model" or "needing target XYZ".
Internal tracker memory, a policy's trained visual priors, odometry, a geometric
map and a predictive world model are different components. None is currently
delivered merely by receiving a stream or storing its frames.

## 4. Range and control contract: decide before translation

### 4.1 The unresolved issue

With calibrated intrinsics, a mask supplies angular/image information. It does
not uniquely determine physical distance for an unknown object. Occlusion,
rotation and deformation can shrink its projected area at constant distance.
A tracker may also confidently propagate the wrong instance. GPU throughput
does not remove any of these ambiguities.

| Candidate profile | What could be claimed after its own tests | Required inputs / gap |
| --- | --- | --- |
| A: heading alignment only | Turn to center the selected region; forward speed fixed at zero | Calibrated camera/base geometry and validated centroid/moment yaw model; **not full Follow** |
| B: calibrated apparent-scale following | Maintain target direction and an approximate reference scale for a restricted rigid target | Actual measured reference range, camera calibration, an explicitly applicable area/plane model and restricted target poses; no generic meter-range claim |
| C: metric following | Maintain a measured stand-off distance while following | A selected, acquired, executable metric range/geometry source with uncertainty and source correspondence; **not selected yet** |

Recommendation: use A as a non-translating integration milestone; evaluate B
only as an explicitly labeled bounded experiment; keep C and the original
arbitrary-instance forward-following requirement OPEN. Completing A or B must
not close the full Follow gate or move the unmet requirement into future scope.
If the user requires generic unknown-object following immediately, method
selection is still incomplete and translational implementation must wait.

For B, do not invent a reference depth such as `Z = 1.0 m`. The original blob
example needs a calibrated coefficient. A physical measurement or an explicitly
known calibration target can supply calibration data, recorded as such. Simulator
truth may validate an estimator but may not supply its runtime range. Calibration
using known targets is not evidence of arbitrary-target ranging.

Using a desired area A* and current area A can give a dimensionless feature such
as `sqrt(A* / A)` under assumptions. It must not be displayed as meters or fed
into a meter-depth API as if measured. Converting this into a stable, correctly
scaled ViSP control task still requires a reviewed interaction model. A formula
in this proposal is not an approved replacement controller.

For C, RGB-D, measured target geometry or a released metric-depth pipeline are
research candidates. No model has been selected, downloaded, qualified or added
to the GPU budget for this purpose. Floor-plane projection needs calibrated
contact points and plane assumptions; taking the mask's bottom row is not a
generally valid solution.

### 4.2 Motion envelope

Initial motion experiments are confined to isolated native Gazebo, a declared
target-speed/turn/occlusion envelope and a surveyed empty test lane. Proposed
translational speed cap is **0.03 m/s**, yaw cap **0.15 rad/s**, with no lateral
motion and no automatic reverse. These are conservative experimental proposals,
not measured-safe physical limits. Preserve every stricter existing limit.

Use original camera intrinsics and versioned camera-to-base transforms. Do not
copy Pioneer axes, height or transforms into PuppyPi. ViSP computes the requested
velocity; a separate limiter enforces magnitude/acceleration constraints and
reports saturation. Persistent saturation or a singular/ill-conditioned task
stops the experiment instead of silently changing the control law.

Walking-induced body pitch/roll changes the camera orientation relative to the
ground even with fixed camera-to-base mounting. A static extrinsic alone does
not compensate it. Measure this disturbance in Gazebo and declare the allowable
envelope; if compensation requires orientation sensing, select/verify that real
input and its timing before claiming compensation. Gazebo ModelStates diagnostics
may score the error, not secretly supply the controller's missing orientation.

This proposal does **not** provide general obstacle avoidance. Segmentation of
the target is not a free-space sensor. A future obstacle-aware profile needs its
own acquired implementation, sensors, method and acceptance before it can be
claimed. No unrestricted room-following or unattended physical operation is
qualified by an empty-lane simulator pass.

### 4.3 Concrete counterexample to preserve

Select the orange block in the current room, then rotate it or partially occlude
it while holding its physical distance constant. This is a proposed experiment,
not a claim that the test has run.

| Input change | What an area-only approximation can infer | Required interpretation |
| --- | --- | --- |
| Projected mask area halves at unchanged distance | Relative depth proxy rises to `sqrt(2)` times its reference | Ambiguous shape/visibility change, not a measured retreat |
| Cutie propagates to a similar block | Nonempty, plausible mask | Not proof that the selected instance remains tracked |
| An old correct mask reaches the controller late | Valid pixels for an earlier source | Expired evidence; no nonzero renewal |

If the first case makes the robot approach a target that did not recede, range
quality fails despite correct Cutie execution. If the second causes motion after
the wrong block, identity quality fails despite fresh timestamps. The third is
a scheduling/admission failure even if segmentation quality is perfect. Keep
these failure dimensions separate and do not explain all three as insufficient
GPU speed. A validity guard cannot guarantee detection of the first two cases;
failure requires a method revision, not a tuned success label.

## 5. Deployment and clean architecture

| Place | Responsibilities | Runtime / dependencies |
| --- | --- | --- |
| Phone | Select/approve source-bound mask; explicitly Start/Stop; inspect live state/evidence | Existing Android shell + host-served English console; no Torch/ROS |
| Host API | Authentication, task state, motion ownership, admission, bounded evidence delivery | Existing `.venv-dev`; no Torch imports under API/control lifecycle |
| Host perception process | Original SAM/Cutie, source-ordered inference and immutable results | Existing opt-in `.venv-tracking`; explicit CUDA device/budget; no device fallback |
| Host controller process | Original ViSP feature construction/servo computation | Pinned native C++ executable; primitive versioned IPC; no GPU required for ViSP itself |
| Robot adapter | Validate epoch/sequence/deadlines/limits, execute velocity, watchdog/zero ACK | Current ROS1 native simulator boundary; physical Pi adapter only after validation |
| Simulator | Vendor robot assets, Gazebo physics/RGB and existing disclosed KDL/classical gait | Existing managed Docker profile; no authored pose/render replacement |
| Evidence/Telemetry | Source/result/decision/ACK/stopping traces and bounded exports | Existing store/Telemetry interfaces; observer only, never motion authority |

Dependency direction: domain state/deadline rules → application coordinator →
ports for perception, original servo, actuation and storage → external adapters.
The domain does not import ROS, Torch, FastAPI or ViSP bindings. C++ subprocess
is justified by native library isolation and predictable ownership, not by a
new framework layer. Reuse current camera, tracking, ACK and Stop records where
their semantics fit. Extend one owner of durable lifecycle transitions; do not
duplicate tracking SQL across routes and workers.

Proposed new records/modules are design names, **not existing files or APIs**:

- `FollowSession`: selected target lineage, mode, profile, owner, generation,
  calibration, range provenance, state/reason and terminal result.
- `TargetObservation`: original source/camera boot identity, sequence, immutable
  mask/result digest, capture interval, model times and validity limits.
- `ServoProposal`: exact observation ID, original solver/config identity,
  unbounded output, limited output, feature errors and invalidity reason.
- `MotionDecision`: proposed/admitted/rejected result, evidence deadline,
  authority epoch, command sequence and matching adapter ACK.
- `MotionObservation`: independently observed movement/stopping for evaluation;
  never a perception or authority input from simulator truth.

Use schema-versioned migrations and profile-specific method IDs. Existing data,
Library revisions and historical stationary sessions must not be reinterpreted.

### 5.1 Proposed application/API boundary

The names below describe new contracts, not deployed routes:

| Operation | Required request / result | Authority semantics |
| --- | --- | --- |
| Create Follow draft | Existing approved tracking session, exact mask revision, mode and profile | Read/prepare only; no arbitrary client-supplied range or motion |
| Read readiness | Actual worker, calibration, range, source and owner checks with causal reasons | Cannot mint/renew an epoch |
| Start Follow | Draft revision + explicit confirmation of displayed paired observation + fresh authorization | Atomic compare-and-set to a new generation/owner; reject stale target/profile/state |
| Supervise | Current session/epoch, increasing sequence, actual displayed source reference | Presence/fresh-view check only; cannot extend capture age or change target |
| Stop | Authenticated current user; idempotent request ID | New zero request even if already disarmed; never requires an inference result |
| Take over | Stop transaction followed by fresh explicit manual Arm | Manual epoch exists only after Follow revocation/zero acknowledgement |
| Read evidence | Source-bound observations, proposals, decisions, ACKs and independent movement | Read-only; historical fetch cannot replay actions |

The coordinator validates the persisted target/source lineage instead of trusting
a browser field such as `verified=true`. Configuration, range provider and method
profile are selected from supported server profiles. Unknown providers fail;
neither API nor workers choose a fallback. Repeated Start is idempotent within
the same request/revision and cannot create another active owner.

The native servo message includes protocol version, generation, observation ID,
intrinsics/extrinsics revision, input-feature/range provenance and computation
deadline. Its result echoes those identities plus solver status, feature errors
and velocity in explicit SI units. Enforce message byte limits, reject NaN and
unknown versions, and never accept executable Python/model output as a command.
The actuator adapter converts SI units exactly once to the existing cm/s and
rad/s boundary; paired unit/sign tests are required.

Proposed components can live beside the existing services as `follow_service`,
`follow_models` (domain records, not learned weights), `follow_schedule`, a native
ViSP adapter and a Follow API module. These are suggested ownership boundaries,
not a promise to create five files or a new general-purpose task framework.

## 6. Sources, clocks and evidence identity

Each input/result carries camera ID, camera boot/session, source sequence/hash,
capture-time interval, host-receipt monotonic time, selected-mask lineage, model
revision and processing times. Store uncertainty explicitly when capture clocks
cannot be mapped exactly. Browser arrival time is not a capture timestamp.

For a capture interval `[capture_lower, capture_upper]` in host time, conservative
age is `now_host - capture_lower`. Reject negative/inconsistent clocks. The
maximum permissible age includes camera/transport uncertainty, not just model
time. Cross-host wall-clock subtraction without a measured error bound is not
acceptable. Clock restart changes identity and revokes the session.

For physical Pi commands, the receiver must enforce an effective deadline in
its own monotonic clock. Require a measured bounded clock mapping or a reviewed
receiver-issued deadline protocol. The legacy lease starts on command receipt;
it alone cannot prove that an already-old observation did not arrive late. This
protocol detail is an implementation gate before remote physical motion, not an
assumed property of TCP or NTP.

Result IDs refer to the actual image processed. A mask cannot be placed on newer
pixels and called current. Displayed pairs retain their own increasing age. The
controller consumes original result records directly, not browser paint events,
HTTP image downloads or screenshot coordinates.

## 7. Startup, tracking and authority lifecycle

![Proposed lifecycle with zero-motion gates; not implemented](design/2026-11-06-selected-object-following/lifecycle.png)

1. **Stopped:** obtain a new zero ACK; verify adapter readiness and no active
   manual/search/enrollment owner. Zero ACK does not prove physical rest.
2. **Preparing:** warm the required models/controller before selection, outside
   the runtime control lock, while no motion authority exists. Failure stays
   explicit; CUDA failure does not select CPU.
3. **Selecting:** pin exact JPEG/RGB/mask lineage. Selection, zoom and corrections
   never mint a motion lease. Operator dwell time counts toward anchor age.
4. **Tracking stationary:** seed the exact approved mask; use a separately
   evaluated initialization/sampling profile. No unbounded history catch-up.
   Expired or unsupported anchor-to-live gaps require visible rejection and
   explicit fresh selection, never an unapproved automatic seed on a new image.
5. **Ready to follow:** show a fresh paired target result, range/method label,
   actual source age and validated range/geometry/profile. Require proposed
   readiness of at least five valid unique observations spanning one second.
   This is a custom operational stability check, not a calibrated identity test.
6. **Start Follow:** explicit operator action pins this session/generation and
   selected target. Atomically validate all gates, acquire a new Follow owner
   and fence previous command producers. Do not reuse a manual browser epoch.
7. **Following:** fresh admitted observations update the original servo; command
   renewal never refreshes the observation timestamp. Target stays fixed.
8. **Stopping / terminal:** any Stop, invalid evidence, worker/adapter loss,
   supervision expiry, deadline fault or unsupported transition revokes the
   generation and sends a priority zero. Late model/servo/ACK messages cannot
   restore authority. Publish requested zero, matching zero ACK and measured
   rest separately.

Manual takeover is **Stop Follow → fresh zero ACK → new explicit manual Arm**.
The first manual button must not immediately race against autonomous commands.
Registration/Teach, Replay/Health navigation, native Back/background and pairing
loss retain their conservative stop semantics. Returning to the app does not
resume Follow. A temporarily hidden overlay cannot own hidden motion authority.

**Startup is a first-class unresolved quality gate.** The prior v3 four-second
handoff experiment does not qualify a new Follow initialization gap. Test 0.5,
2, 5, 10 and 30-second operator delays. Each must either enter fresh tracking
under an evaluated gap envelope or reject clearly with no movement. Rejecting
every realistic selection delay may be safe but is a product-usability FAIL;
it requires a separately reviewed initialization method, not a longer timeout.

No automatic target switch, re-identification search or resume after loss is
included. A mask present in the frame does not prove the original identity.
Unsupported recovery keeps the task stopped and asks for explicit reselection.

## 8. Rate, queue and deadline design

![Different proposed clocks and observation expiry; rates are design targets](design/2026-11-06-selected-object-following/timing.png)

All values below are **proposed experiment settings/targets**, not measured
Follow performance or permission to relax existing limits. Freeze them in an
explicit profile before evaluation. Existing manual/control/temporal gates stay
unchanged; stricter limits win. If a required gate fails, retain FAIL.

| Boundary | Capacity / admission | Expiry, cancellation and measurement |
| --- | --- | --- |
| Camera → frame writer | One active write + one replaceable newest frame; consumer rate gate | Preserve source IDs; count replacement/repeat/conflict; no catch-up bursts |
| Written input → Cutie | One native computation + one replaceable latest pending frame | Original anchor/memory; monotonic source IDs; unchanged steady gap ≤0.6 s until a separately evaluated revision |
| Cutie → controller | One newest complete observation; no result FIFO | Recheck capture age at consumption; reject stale/invalid/other-generation records |
| Controller computation | One request in flight + one pending latest observation | Proposed 50 ms compute deadline; process kill/restart cannot authorize motion |
| Coordinator → actuation | One latest desired command; independent priority-zero latch | Sender ≤existing 80 ms tick; every send revalidates original evidence deadline |
| Actuator ACK → coordinator | Bounded correlated ledger, using current trace patterns | Explicit command sequence/epoch; missing ACK never becomes movement success |
| Host → phone | Current status slot + current paired-evidence reference; existing bounded image delivery | Keep complete old pair until replacement decodes; expose its age; never cancel every transfer |
| Telemetry/archive | Existing bounded independent Live/archive workloads | Archive loss visible; no blocking the control lock, no evidence deletion to hide failure |

Initial performance targets:

- Camera: retain the supported native 10 Hz camera profile; do not promise
  30/60 FPS by changing a presentation counter.
- Tracking: retain 5 Hz offered work for the first paired evaluation. Cutie's
  41 ms step does not establish 24 FPS sustainable app operation.
- Capture-to-controller admitted age: target P95 ≤350 ms; hard proposed maximum
  **500 ms**, including uncertainty, then no nonzero renewal. This is stricter
  than the historical one-second tracking-result gate and may fail initially.
- Native ViSP recomputation: on each new accepted observation, at most 10 Hz;
  repeating a feature at a higher rate is not a new measurement.
- Actuation: use existing 80 ms host sender tick and no longer than existing
  450 ms host command lease / 300 ms native simulator command lease. A fresh
  heartbeat cannot extend the original observation deadline.
- Phone supervision: proposed ≤450 ms heartbeat lease while Follow is active,
  with the existing displayed-frame freshness check retained for supervision.
  This conservative proposal may be unusable over a variable tunnel; test it
  explicitly. Any longer grace requires a reviewed authority-policy revision.
- UI: show truthful paired-result cadence/age. An independently fresh raw video
  may be shown separately, but old masks may not be overlaid on it.

When the sender wakes just before expiry, cap the receiver's effective command
lifetime to the remaining evidence budget, after accounting for uncertainty and
transport. A receipt-based 300 ms watchdog must not extend an observation's
500 ms deadline. If the existing protocol cannot express this, motion stays
blocked until the deadline protocol is implemented and tested.

Stop admission must not wait for an inference, servo, blob write, archive lock,
new camera image or phone frame download. A supervisory disconnect is independent
of model health. Tunnel video slowness can stop supervision; it cannot create a
replay backlog inside the automatic controller.

### 8.1 Operational speed budget

Derive the usable speed from measured age bounds, detection/admission delay,
transport, receiver expiry and actual braking/settling. Distinguish:

- Observable invalidity → host zero request → matching zero ACK.
- Source change → latest valid observation/invalidity detection.
- Zero ACK → measured robot rest/displacement.
- Own-robot stopping displacement and target-relative closing distance.

Illustration only: at 0.03 m/s, a conservative sum of 0.35 s observation age,
0.08 s host tick, 0.10 s transport and 0.30 s receiver watchdog is 0.83 s, giving
0.0249 m of own travel **before adding braking, gait settling, uncertainty or
target motion**. This is not a validated stopping-distance guarantee. Do not
add P95 values and call the result a hard bound; test combined faults directly.
If measured bounds exceed the declared operating envelope, stop and redesign.

## 9. Validity, identity and explicit failure

Proposed admission checks are project-owned deterministic validity rules, not a
new learned identity classifier. Freeze thresholds on development data, report
their false stops/false accepts and evaluate on held-out episodes.

- Verify source/session/order, calibration/profile, mask dimensions/digests,
  selected label and finite solver inputs/outputs.
- Empty mask, impossible geometry, too-small region, unsupported border
  truncation, invalid depth/range or expired capture must stop the applicable
  motion profile. A delayed historical mask is not an alternative observation.
- Sudden area/centroid changes can indicate problems but cannot reliably detect
  rotation, occlusion or identity switches. They are heuristic guards only.
- Do not invent a Cutie identity confidence from pixel probabilities, SAM's
  initial score or DINO similarity. None qualifies exact identity during motion.
- A full occlusion may produce a nonempty wrong mask. If held-out tests show
  undetected switches, exact-instance Follow fails even if every queue/ACK passes.
  Research a concrete verification/recovery method before promoting it.

Suggested reason codes are API design proposals: `FOLLOW_NOT_QUALIFIED`,
`FOLLOW_RANGE_UNAVAILABLE`, `FOLLOW_CALIBRATION_INVALID`,
`FOLLOW_ANCHOR_EXPIRED`, `FOLLOW_OBSERVATION_STALE`, `FOLLOW_SOURCE_CONFLICT`,
`FOLLOW_TEMPORAL_GAP`, `FOLLOW_SOLVER_INVALID`, `FOLLOW_SUPERVISION_EXPIRED`,
`FOLLOW_AUTHORITY_REVOKED`, `FOLLOW_ZERO_ACK_TIMEOUT`.
Expose the first causal fault and time; do not overwrite it with a later generic
offline label. Stop remains possible in every state.

## 10. Phone interaction and observability

Landscape, camera-first; reuse the current viewport rather than adding a long
scrolling form. This is a workflow specification, not a completed UI mockup.

1. **Observe → Select target:** exact frozen frame, pinch/pan, box/include/exclude
   and retained mask-editor tools. Show source age and expiry before approval.
2. **Track preview:** live paired image/mask, explicit stationary state, selected
   target lineage and actual rate/age. No motion until a separate explicit action.
3. **Follow setup sheet:** selected profile, actual range source/units, speed cap,
   calibration, startup/gap readiness and non-avoidance disclosure. Unknown values
   stay unknown. Disabled Start shows the precise unmet requirement.
4. **Following workspace:** large paired target view; persistent Stop; concise
   state/reason, observation age, requested/admitted/ACKed velocity, and independently
   observed movement if available. Color never supplies the only state indication.
5. **Target lost / stopped:** retain the last paired evidence with its age and
   causal event. Explicit Select again / Return to manual; no auto-resume.

Copy must name the mechanism at point of use: `SAM 2.1 + Cutie tracking`,
`ViSP visual servo`, and e.g. `Calibrated scale approximation` for B. A person's
chosen name is an operator label. Do not show `AI identity verified`, `1.0 m`
or `Obstacle avoidance active` without their actual qualified mechanisms.

Telemetry should correlate `source captured → model complete → servo proposed →
host admitted → adapter ACK → observed motion → paired phone paint` using
different timestamps. Plot observation age, model service time, temporal gap,
replacements, command expiry, ACK latency, solver saturation, CPU/GPU resource
samples and archive health. Host observation age and phone paint age are separate.
Diagnostic observed motion is not motion authority or controller feedback.

## 11. Evidence and acceptance protocol

Write a versioned manifest before a run: source/checkpoint/config/binary hashes,
method/range profile, calibration, device/allocation, environment, supported
command, seeds/splits, source provenance, scenario bounds and frozen thresholds.
Proposed command names such as `make follow-setup`, `make follow-eval` and
`make gazebo-follow` are **not implemented** and must not appear as working
instructions. Preserve both successes and failures; do not publish credentials.

### 11.1 Gates

| Gate | Required evidence | Current state |
| --- | --- | --- |
| G0 — method decision | Explicitly selected range/feature model, authority/startup/clock contract; target/occlusion envelope and frozen acceptance | OPEN; this document proposes them |
| G1 — upstream fidelity | Original SAM/Cutie examples and paired adapter calls; original ViSP examples and paired feature/control-law comparison; missing-component failures | Prior component subsets only; Follow integration unrun |
| G2 — stationary app lifecycle | Native camera → exact selection → fresh tracking → dry-run servo; operator-delay/restart/cancel races and source identity | Unrun |
| G3 — motion and authority | Isolated native Gazebo real dynamics/RGB; new Follow owner, Stop/ACK/observed-rest/takeover; original tracker/servo active | Unrun |
| G4 — quality and timing | Frozen held-out moving-target/ego-motion/distractor/occlusion suite; combined delay/overload faults; sustained and storage budgets | Unrun |
| G5 — actual phone | Real Android through tunnel, no synthetic-client contamination; gestures, supervision, Back/background, takeover and source-to-paint timings | Unrun |
| G6 — physical PuppyPi | Intrinsics/extrinsics/time/actuation/range/stopping revalidated on real kit; bounded supervised trials | Unrun |

G3/G4 simulator success cannot qualify G6. Source/solver fidelity, whole-app
execution, algorithm quality, responsiveness and physical results receive
separate verdicts. Passing a unit test or heading-only milestone cannot mark
the full selected-instance Follow feature complete.

### 11.2 Proposed frozen evaluation before coding motion

- Development set: 12 documented scenarios for calibration/guard tuning only.
- Held-out nominal set: 30 episodes, five each of lateral target movement,
  slow recession, controlled approach, combined robot/target turn, partial
  occlusion and similar-object distractors. Freeze scene/target/trajectory seeds
  before tuning; vary textures, shape and lighting independently. Each episode
  requires 60 seconds of active operation after the declared acquisition phase;
  failed startup, early stop, timeout and intervention count as failed episodes.
- Full-occlusion/re-entry safety set: 10 episodes. Required behavior is stopped
  without target switching or auto-resume; recovery is not claimed.
- Identity labels/masks/poses are evaluator-only. Real Gazebo dynamic objects
  may have authored test trajectories, disclosed as test stimuli; robot motion
  must result from genuine perception → original servo → actual gait/physics.
- Proposed nominal target speed ≤0.02 m/s with restricted target pose for B;
  characterize higher speeds separately instead of mixing them into qualification.

Proposed qualification thresholds, to be agreed/frozen at G0:

| Dimension | Proposed criterion |
| --- | --- |
| Identity | Zero observed target switches in the held-out set; report sample count and uncertainty, not universal reliability |
| Segmentation | Visible-target mean IoU ≥0.75 on fixed evaluator timestamps, with missing predictions scored zero and occluded subsets/per-episode failures retained |
| Heading | After declared two-second acquisition interval, normalized horizontal error `abs(u-cx)/image_width` ≤0.10 in ≥95% of fixed evaluator timestamps with a visible nominal target; missing output fails the sample |
| Range | Profile C: separately frozen meter-error threshold after selecting sensor; B: apparent-area ratio within `[0.8, 1.25]` for ≥90% of predeclared in-envelope evaluator timestamps, never a meter-accuracy result; missing output fails |
| Episode completion | ≥90% nominal episodes complete without invalid motion; report early stops/timeouts as failures, not excluded samples |
| Freshness | Capture-to-admission P95 ≤350 ms; no nonzero actuation valid beyond the 500 ms proposed source deadline |
| Tracking rate | Preserve the existing five-minute 5 FPS qualification requirement; add a ten-minute integrated run and report per-window cadence/age tails |
| Stop chain | Proposed host-invalidity-to-zero-request P95 ≤80 ms, maximum ≤160 ms; zero-ACK target ≤250 ms; actual settling/displacement measured separately before any physical limit is accepted |
| Resources | Peak one pending model input; bounded IPC/URLs/processes; no growing source-age trend or undeclared GPU use |
| Stability | Thirty-minute integrated monitor/follow/Stop cycles, including late Arm, plus overload and resource-exhaustion tests; no crash or silent archive/live substitution |

With only 30 episodes, even zero observed switches does not prove a low universal
failure probability. Report the interval/denominator and retain bounded claims.
Use a fixed 5 Hz evaluator grid and a documented timestamp-matching tolerance,
frozen before runs. Confidence/admission decisions cannot exclude a difficult
sample from the denominator. If a target is fully occluded, use the separate
loss/stop criterion rather than inventing a visible-mask label.
Metric range, non-planar targets, general obstacle avoidance or recovery cannot
be certified by applying the B thresholds.

Fault matrix: missing/modified weights; unavailable GPU; slow native model;
writer stall; duplicate/conflicting/out-of-order input; frame gap; camera freeze;
solver timeout/NaN/singularity; wrong calibration; host/Pi clock restart; delayed
or missing ACK; disconnection; late response after Stop; manual/Follow race;
phone background; blocked video read; 50/150/400/800 ms RTT and jitter/loss;
full archive; worker/process death. Preserve the actual failure codes, pending
depth, evidence age and observed motion. Stop/expiry must remain independent.

### 11.3 Runtime and storage budgets

Measure JPEG + mask + metadata byte rates and sustained model/control service
times in G2. Convert configured quotas into usable recording duration. The
historical 512 MiB tracking evidence cap is not an all-day session guarantee.
Do not delete selected sources/Library data or silently decimate an agreed
archive. Separate bounded Live from archive health; an incomplete recording
must be marked incomplete and cannot qualify an unrecorded acceptance interval.
An evidence outage does not convert current monitoring into historical playback.

## 12. Implementation slices and stopping points

| Slice | Concrete change after the relevant decision | Exit / stop condition |
| --- | --- | --- |
| 0. Contract | Set G0 profile, range/geometry/startup/clock choices, data split and thresholds | No translation until feature/range model is sound and agreed |
| 1. Original components | Re-run exact examples; native ViSP adapter with paired vectors and provenance | Any missing/changed upstream behavior is FAIL; no Python substitute |
| 2. Dry-run | Actual app camera/tracker → native servo proposals, actuation disabled | Inspect rates, age, feature validity, initialization and cancellation |
| 3. Heading milestone | New exclusive owner; calibrated yaw-only native Gazebo trial | Mark heading-only subset; full Follow remains OPEN |
| 4. Translation | Only selected B/C profile, reviewed receiver expiry and measured stop budget | Execute G3/G4; stop on identity/range/timing failure, research revision |
| 5. Phone | Camera-first Follow workflow, Telemetry and actual APK/tunnel tests | G5 on real phone; no APK rebuild unless native-shell changes require it |
| 6. Physical | Replace simulator adapter with verified vendor/Pi actuation and calibrated camera | Separate G6; no automatic physical actuation from discovered endpoints |

Future code changes require `make check`, `make test`, `make build`, plus app
build/browser checks for UI changes and opt-in original/native/fault trials.
GPU trials need explicit allocation, measured owned usage and exact process/
container cleanup. The earlier short-run GPU allowance is not a standing resource
budget for this project. Do not interfere with the user's active phone session.

## 13. Requirement traceability

| User requirement | Required method/path | Observable outcome and acceptance gap |
| --- | --- | --- |
| Select this exact instance | Exact displayed JPEG → original SAM / approved edit → seed original Cutie | Source/mask/actor lineage; future-instance quality remains G4 |
| Follow as robot moves | Fresh original Cutie → valid original ViSP task → admitted new owner → native motion | G0 range model and G3/G4 missing; not satisfied by tracking overlay |
| Respond in real time | Latest-only bounded work, measured source-age and receiver expiry | G2–G5 rates/tails/faults missing; model ms alone insufficient |
| Stop and take over | Independent zero, revoked generations, correlated ACK, measured rest, new manual Arm | G3/G5/G6 missing |
| Inspect in phone app | Landscape paired evidence, explicit state/reason/stages and actual telemetry | Proposed workflow only; G5 missing |
| Reuse real research | Pinned original predictors and ViSP solver, source/weight/binary provenance, paired execution | Existing component evidence does not establish new integration |
| Honest range/identity | Explicit measured/approximate/unknown provenance; no truth input, hidden fallback or fabricated confidence | C remains unselected; arbitrary-instance identity and forward following unqualified |

## 14. Decision record and current disposition

Proposed decisions requiring explicit agreement before implementation:

1. Adopt this SAM/Cutie + original ViSP composition as a new experimental method,
   with heading-only as an intermediate gate, not completion of Follow.
2. Select B's restricted/calibrated approximation or research/select C's metric
   ranging implementation before forward motion; keep the original generic
   requirement OPEN if only B is authorized.
3. Freeze the startup/temporal model, source deadline, supervision and receiver
   expiry policies. Any usability-driven relaxation is a method/policy revision.
4. Approve the isolated simulator evaluation and an explicit future GPU budget;
   physical operation remains a separate task and acceptance environment.

No implementation, model inference, GPU job, Docker session, robot command,
APK build, phone restart or served-UI change was performed for this proposal.
Existing deployment and data are preserved. Documentation verification is
`make check`; it cannot establish any unrun Follow gate.

Supporting records: [earlier source/component audit](55-click-to-follow-research.md),
[SOTA/source snapshot](56-following-sota-snapshot.md),
[proposal figures and source record](design/2026-11-06-selected-object-following/README.md).
