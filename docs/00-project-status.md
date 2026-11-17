# PuppyPi capability and evidence status

Status date: 2026-11-17. This is the current entry point for interpreting the
original prototype documents and the expanded R&D roadmap.

**2026-11-17 geometry follow-up: researched candidate, no deployed correction.**
The [actual SDK/KDL study](research/2026-11-17-sdk-geometry/report.md) isolates a
folded-knee discrepancy in the original manufacturer's approximate conversion
and separately records actual SDK saturation/original board clipping. An actual
SciPy PCHIP experiment on unchanged vendor geometry improves the unsaturated
component maximum to 1.789 mm (old pose split) and 1.493 mm (fresh-angle sweep).
These are reference-space diagnostics, not complete acceptance: actual accepted
pulse cases still include 5.788 mm and 20.938 mm errors. The original full gate
remains **FAIL**; physical stepping-in-place is still unresolved. The
[versioned conversion proposal](73-sdk-transmission-calibration-proposal.md)
requires a method decision before integration. No runtime code, live process,
URDF, deadline or supported profile changed; CPU-only research containers were
cleaned up. The [PDF](research/2026-11-17-sdk-geometry/report.pdf) includes all
five figures and the proposed contract.

**2026-11-16 continuation: source-bound simulation alignment, not physical acceptance.**
The [Claude continuation and measured report](research/2026-11-16-claude-continuation/report.md)
implements the approved original board pulse path, backed-up camera K/D and
[offline measurement/calibration tools](72-simulation-calibration.md). Actual
isolated CPU SDK/Gazebo trials ran; a final guarded two-case process exited 0.
Geometry fitting still **FAILS** its held-out maximum-error gate and is not
applied. No physical fit, physical locomotion confirmation, phone retry or
live-app migration occurred. Current fresh-start code uses the earlier approved
joystick-autogait default; the still-running November 13 app remains its old
Slow profile. Camera/servo dynamics and physical quality remain unqualified.
The older deployment/direction records below retain their historical scope.

**Current deployed simulation: original SDK Slow and adapted original vendor launch.**
The [approved alignment](70-vendor-simulation-alignment.md) is implemented and
[actually executed](research/2026-11-13-vendor-alignment/report.md). Normal Gazebo
startup on November 13 required SDK Slow; KDL was explicit comparison only. Original vendor package
hashes and worker profile identity are checked, and the launch retains the original
node/controller graph. The selected app/public 60% direction and failure subsets
pass, but **complete control quality is still FAIL**: 20% Forward ends backward
after Stop, turn-in-place translation and requested speed accuracy remain
unqualified. Full original hardware ROS workflow, native x64 compilation, phone
and physical locomotion are not established. The existing URL/Library are preserved.

**SDK/Gazebo directional correction:** the recorded positive Forward request
produced approximately 3.368 cm backward travel and 6.397 degrees of right yaw.
Forward control is **FAIL**. The earlier 3.369 cm number is displacement magnitude
only; the browser gate did not check direction. See the
[directional audit](research/2026-11-13-original-sdk/report.md#directional-audit-forward-is-fail).
Original SDK execution is established; correct locomotion and its root cause are not.

**Subsequent isolated direction research:** the
[source/experiment study](research/2026-11-13-sdk-direction/report.md) reproduces
low-speed backward motion with Fast at both 50 and 100 Hz. Raising the velocity
limit alone does not fix it. The unchanged original Slow profile moves forward
in three +2.16 cm/s observations, with smaller measured joint errors; the original
adaptive callback also improves direction in one sequence. Slow remains a proposed
method revision, not the deployed profile. Distance error, turn translation,
contact fidelity and physical travel remain unqualified.

**Current live experiment uses the actual Hiwonder SDK through QEMU.** The user
approved this alternative after a native x64 source/build was not found.
[Actual execution](research/2026-11-13-original-sdk/report.md) includes unchanged
SDK hash checks, exact parity of 592 joint values, explicit worker-failure handling
and 3.369 cm measured Gazebo displacement through the public app. It is no longer
the KDL gait in this selected session. Native x64 recompilation, full original
ROS driver parity, actual phone acceptance and real body translation remain
unqualified/FAIL. See the [profile and commands](69-vendor-sdk-gazebo-experiment.md).

**2026-11-13 physical validation audit:** the user has no robot available now.
The [offline comparison and failed validation review](review/2026-11-13-physical-locomotion-validation-failure.md)
establish that the prior native trials did not reproduce the complete original
pose/gait/velocity demo. Physical stepping-in-place remains FAIL with root cause
undetermined. Simulation and transport evidence cannot qualify real locomotion.

**Earlier KDL session, following the user's physical power-off.**
The physical host is stopped. The CPU-only furnished-room simulation reuses
the phone tunnel on app port 18082 with explicit 2.5 s acceptance windows.
An actual public-browser Arm/Forward/release/Stop run measured 2.01 cm displacement
from Gazebo ModelStates, received zero ACK and ended unarmed without a backend
fault. This is simulation evidence using the project KDL gait and vendor robot
model, not resolution of physical stepping-in-place. Two older owned Gazebo
containers were stopped/removed; historical artifacts and other containers remain.

**Physical transport recovery:** the phone timeout recurred after split SSH.
The first recovery phone retry also failed on stale status/displayed evidence.
The user subsequently approved a 2–3 second tolerance; the current physical
profile advertises 2.5 seconds, with short motion lease/watchdog unchanged.
[Actual zero-only recovery and retained-camera execution](68-physical-transport-recovery.md)
now exercise the real Pi through the app after deliberate socket failure.
Recovery confirms zero and stays unarmed; offline monitoring retains the last
image. Nonzero deadlines are unchanged. Actual-phone retry and body translation
remain OPEN / FAIL; the earlier short Stop pass is not sustained acceptance.

**Physical PuppyPi: relay deployed; body translation still FAIL.**
The [ROS 1 control guide](65-physical-pi-control.md) records actual SSH access to
a Pi 4/Noetic kit, source-hash-verified relay startup and genuine camera frames.
The real app reached Arm but later failed on camera transport timeouts. Direct
vendor ROS commands produced stepping legs, but the user reported no meaningful
body translation in both short trials. A nominal 5 cm command is not measured
travel. [Backup of onboard source/SDK/configuration](66-onboard-backup.md) is now
downloaded and hash-verified, with a [ten-file model inventory](67-onboard-model-inventory.md).
A subsequent CPU-only relay restart and real app gesture produced two nonzero
publications to the vendor driver. The first phone tunnel failed for the user.
The replacement uses the existing HTTP/2/IPv4 profile. A public Stop failure
occurred while image and command shared SSH; distinct command/camera SSH masters
subsequently passed a real public zero/ACK subset without changing deadlines.
The subsequent physical phone retry still failed; the current live profile is
the SDK/Gazebo experiment above. Physical phone acceptance and meaningful body
translation remain OPEN / FAIL. No host GPU or
AI worker is used. Single-threaded OpenCV is a new runtime configuration, not
proof of the cause of the earlier timeout.

**Recovery-contract correction and detailed PDF.** The [new source/execution study](research/2026-11-12-follow-resolution/report.md)
and [PDF](research/2026-11-12-follow-resolution/report.pdf) establish that nonzero
motion on unseen-target input is not by itself evidence of a defective model.
Original ReferTrack explicitly supervises lost-target trajectories on NO_EXIST
samples and defaults to continuation, with a separate original stop option.
Actual CPU execution reproduces both the target decision and nonzero proposal.
A clean two-person input changes the selected person with the instruction and
competitively rejects an absent description; an earlier overlaid-image failure
remains. One released-state key is missing and is explicitly investigated,
not hidden. Source-slice stop checks are not an app/robot control qualification.
No production model, motion or deployment changed; startup/loss policy choices
and the general selected-object Follow acceptance remain open.

**VLX-Go trial and unseen-target behavior research.** The [original CPU/GPU trial](research/2026-11-12-vlx-go-trial/report.md)
ran the released checkpoint and original vision/runtime. It reproduced nonzero
proposals on the paired absent-target/conditional-stop cases, so replacing
MiniCPM with VLX-Go does not qualify the requested Follow behavior. Both initial
full harnesses failed after their 40 direct calls at an HTTP dynamic-import
defect; separate repaired original-ASGI checks pass with exact trajectory parity.
The [primary-source research](research/2026-11-12-target-absence-research/report.md)
distinguishes intentional occlusion recovery/exploration from unsupported
attribution of those intentions to the observed outputs. App/model defaults,
motion and deployment remain unchanged; Follow stays OPEN / FAIL.

**Reproduction and randomness double-check.** The [87-forward audit](research/2026-11-12-reproduction-double-check/report.md)
compared all 904 loaded state tensors per process to the actual checkpoints,
with exact matches and no active training modules. Repeated images/queries,
independent seeds and Transformers 4.56.2 versus 4.57.3 yielded identical
waypoints on the selected cases. Original training-class and attention probes
do not identify a reproduction defect explaining the absent-target behavior.
This does not establish general model failure: arbitrary-object/conditional-stop
queries are outside the qualified person-following contract; official closed-loop
quality reproduction remains open. Application Follow remains OPEN / FAIL.

**Apple/dog absent-target probe.** The [30-case original CUDA experiment](research/2026-11-12-absent-object-probe/report.md)
includes a room, gray fixture and public present-target photos. All twelve
plain follow queries to absent categories produced nonzero motion proposals.
All eight explicit stop-if-absent cases also produced nonzero proposals.
This establishes ungrounded action generation on the tested inputs, with
general object-follow quality and semantic hallucination mechanisms unqualified.

**GPU absent-target diagnosis.** The user reauthorized GPU testing. The
[new paired source/HTTP audit](research/2026-11-12-waypoint-audit/report.md)
ran original CUDA, SigLIP INT8 and original evaluation profiles. All returned
forward proposals on a no-person frame. Original route/model-card parity was
exact on the paired inputs. The supported original worker now completes an HTTP
request with 8,244 MiB available VRAM. Target-presence/loss and Follow acceptance
remain OPEN / FAIL. See the [new handoff](handoffs/2026-11-12-handoff.md).

The [2026-11-11 takeover handoff](handoffs/2026-11-11-handoff.md) records the
current UI implementation, evidence, runtime state and next improvement tasks.

**Controller UX/UI research.** The [DJI Fly and QGroundControl study](design/2026-11-11-controller-ux/report.md)
collects 22 attributed figures and a PDF edition, compares documented interaction
patterns and proposes observable PuppyPi design acceptance. Vendor screens are
published documentation images. Physical DJI/QGC usability remains untested.

**Waypoints camera-first interface.** [App recording and execution evidence](design/2026-11-11-waypoint-camera/report.md)
show the live camera continuing through real snapshot inference and optional
still inspection. A subsequent CPU/UI pass locks landscape orientation, docks
`Mission tools` into `.topbar`, moves the capture/Drive bar into the right-hand
rail, uses corner-anchored perimeter HUD pills in both regular and expanded
modes, and replaces scrolling panels with fixed instrument cards, raising the
contained 4:3 camera image at `900×420` from `269×202` to `480×360` regular and
`400×300` to `496×372` expanded (`440×330` to `456×342` at `844×390`; `367×275`
to `436×327` at `667×375`) and adding a job-bound `Open result` notice (273
Python, 77 browser and 8 scheduler tests passing). The separate experimental
worker and Gazebo session were stopped at the user's request. The phone
deployment is unchanged.

**MiniCPM SigLIP INT8 in Waypoints: experimental local app PASS.**
[Chromium and live Gazebo evidence](research/2026-11-11-siglip-int8-app/report.md)
records six completed snapshots, exact JPEG identity through the real worker,
167 ms median warm model time and 1.02 s to the paired browser result. The
default worker still has its original capacity gate. The absent-target case
still proposed forward velocity. Follow and physical-phone acceptance stay open.

**MiniCPM SigLIP INT8 diagnostic: local inference PASS.** The
[paired execution record](research/2026-11-11-siglip-int8/report.md) shows eight
genuine waypoints per image on RTX 6000 Ada, with 177–180 ms median warm model
steps across two images and 321 MiB free VRAM before exit. The original CPU
reference and INT8 both proposed movement on the image without a target.
The experiment used a run-local loader patch. Supported dashboard inference,
target-loss safety and continuous Follow remain open.

**Manual-query waypoint dashboard: software subset, model gate still FAIL.**
The user explicitly excluded DAM for this profile. [Document 64](64-manual-query-waypoint-dashboard.md)
adds Missions → Waypoints, original MiniCPM HTTP transport, bounded source-bound
snapshot jobs and an optional isolated setup/worker launcher. The
[actual record](research/2026-11-11-query-dashboard/report.md) distinguishes
synthetic software/UI verification from genuine inference in the supported
profile: 2.77 GiB free is below the conservative 2.54 GiB nominal-weight + 512 MiB
reserve admission budget. That is not an observed OOM or measured peak. No
automatic motion, live temporal Follow, app deployment or APK change.
The subsequent original-model diagnostic now adds an **actual SigLIP CUDA OOM**:
complete pinned assets/environment were prepared and the mixed planner loaded,
but vision did not finish loading under the available allocation. No image
inference, waypoint, model FPS or model latency was produced; GPU memory returned
to its original levels after the probe exited.

**Requested DAM → MiniCPM GPU trial: admission FAIL.** The
[actual local probe](research/2026-11-11-region-waypoint-gpu/report.md) passes a
bounded CUDA FP16 math smoke and authenticates access to the pinned DINOv3 weight
URL. It does **not** run model inference: largest actual free VRAM is 2.77 GiB,
while parsed original DAM language tensors alone need 5.03 GiB at FP16, excluding
vision and runtime overhead. No caption, waypoint, app deployment or motion;
no full checkpoint download, CPU/quantization substitute or user-process cleanup.

**Region-to-description-to-waypoint proposal:** the user proposed a text bridge
from an approved mask/box. [Document 63](63-region-description-to-waypoints-proposal.md)
identifies genuine DAM regional captioning plus original text-conditioned
followers, with ReferTrack as an observable target-selection candidate. Actual
[source/material acquisition](research/2026-11-07-region-to-query/report.md)
includes a pinned original DAM checkout/paper/model manifest and static API
inspection. The composition has not run, can lose exact identity through
ambiguous descriptions and does not change the native MiniCPM/VLX prompt verdict.
No app, inference, GPU, paid call or motion change.

**Target-input/history audit:** [document 62](62-target-prompts-and-history-audit.md)
now resolves MiniCPM/VLX's earlier box/mask uncertainty: native spatial target
conditioning is unsupported in the inspected released paths. Original signatures,
full consumed-input traces and an isolated original-schema diagnostic distinguish
loss/history masks from segmentation prompts. Exact 31-slot startup/sliding
examples and an authored PNG/SVG explain the different history contracts. No
model inference or application change; selected-mask Follow remains FAIL.

**MiniCPM/VLX-Go shortlisted for investigation, no integration:** the
[standalone assessment](61-minicpm-vlx-go-puppypi-assessment.md) traces actual
released HF code, different temporal-history contracts, environments, control
semantics and proposed app boundaries. The fresh
[source-path record](research/2026-11-07-small-followers/report.md) preserves two
unchanged model revisions and 11 pinned original code/config fetches. MiniCPM is
recommended first for a future non-actuating benchmark; VLX is a comparison.
Exact mask designation, target-loss safety, full asset access/terms and model
execution remain unpassed. The comparison now includes a single consolidated
DT-ordered view. No worker, inference, phone deployment or motion changed.

**Following resources/checkpoints, research only:** the expanded
[comparison](60-following-candidate-comparison.md) now includes parameters/config,
whole-pipeline selected weight storage and qualified RAM/VRAM evidence. The
[fresh resource audit](research/2026-11-06-follow-resources/report.md) parses
original safetensors headers, verifies released dependency metadata and preserves
access failures. MiniCPM is ~0.900B including vision (~4.53 GB selected files);
VLX-Go is ~1.059B including vision (~4.84 GB). These are metadata/arithmetic,
not measured runtime. Gated DINOv3 access, incomplete weights/terms and missing
USS policy keep their affected implementation gates OPEN/FAIL. No new model
execution, app change or robot motion occurred.

**Expanded following collection, research only:** [document 60](60-following-candidate-comparison.md)
compares nine main candidates, including LightNav/USS and newly acquired original
MiniCPM-RobotTrack/VLX-Go/OmTrackVLA/Offline EVT/OA-VAT sources. Actual
[source/material evidence](research/2026-11-06-uss-alternatives/report.md)
separates release availability, interfaces, licenses, published quality and
hardware. Only the small Offline EVT policy was acquired as a tensor; large HF
weights remain metadata/config only. No new inference, adapter, app deployment
or motion ran. USS acquisition remains FAIL; no method substitution occurred.

**USS prioritized; original policy acquisition FAIL:** the user requested USS
implementation first. The fresh [release check](research/2026-11-06-uss-release-check/report.md)
cloned/inspected the author's website source and checked public repo/model
listings. No usable original policy/checkpoint was verified. No USS inference,
adapter, app deployment, training or implicit method substitution occurred.

Standalone research records now explain [LightNav-0](58-lightnav-research-and-puppypi-fit.md)
and [USS](59-uss-research-and-puppypi-fit.md) individually: RGB/prompt interfaces,
waypoint semantics, robot execution dependencies, transfer/training and actual
release/execution evidence. These are documentation, not new integrations.

**Selected-object Follow proposal, not implementation:** [the detailed design](57-selected-object-following-proposal.md)
specifies original SAM/Cutie plus original ViSP, host/Pi/phone placement, bounded
freshness/receiver expiry, exclusive authority, phone workflow and staged
acceptance, with three rendered architecture/lifecycle/timing figures. Arbitrary
RGB-mask translation still lacks a selected valid range/interaction model.
Heading-only and calibrated apparent-scale experiments cannot close that gap.
No runtime/guard/profile, app deployment, GPU job or motion changed for this work.

**Following SOTA snapshot, research only:** [the updated comparison](56-following-sota-snapshot.md)
prioritizes LightNav-0 for a released monocular STT/DT benchmark, with ReferTrack
as a specialist comparison. Original source paths and official checkpoint/config
metadata were inspected; weights/inference/benchmark/PuppyPi execution were not.
The operator box/mask → exact-instance Follow requirement remains OPEN because
the inspected inference interfaces are language-conditioned; USS matches that
prompt interface but its inspected project page says Code soon. No application,
stationary-motion contract or phone deployment changed.

**Selected-object following research only:** [the paper/source audit](55-click-to-follow-research.md)
identifies FAn as the closest released click/box → track → robot-follow reference,
with a materially different downward-facing drone controller. FAn, ViSP, Nav2 and
TrackVLA sources were acquired/inspected; an unmodified original ViSP numerical
simulation ran on CPU. No FAn inference or PuppyPi follow controller ran. Existing
stationary tracking/motion exclusion, phone deployment and feature gates remain
unchanged. Source acquisition and executable-component evidence are separate from
follow integration and quality.

**Tracking presentation repair is built and verified in isolation:** persistent
paired image/mask rendering removes per-result view resets; model-mask contour,
extent and session labels are visible in the [new actual GPU app recording](research/2026-11-05-tracking-presentation/report.md).
A fixed 12-second scan found 0/301 blank samples versus 34/301 in the old video.
252 Python, 69 browser and 8 scheduler tests pass. The requested 15-second primary
run completed (74 observations; 3.92 browser paints/s; estimated same-host paint-age
P95 691 ms). This is a presentation/short-run subset, not an FPS/identity/phone gate.
The keep-running phone CPU host, served bundle, APK and Library remain unchanged;
new UI static is isolated. GPU trial workers/containers were cleaned. See
[the repair contract](54-tracking-presentation-repair.md).

**Actual GPU app tracking short-run subset:** after explicit user confirmation,
native Gazebo → original SAM → original Cutie → actual UI ran on CUDA. A first
GPU run exposed a repeated-source admission bug; [the repair](53-tracking-source-identity-fix.md)
preserves that FAIL. Subsequent requested 15-second and final-code 5-second trials
completed: about 5.02 published outputs/s, 4.00 browser paints/s and 558 ms P95
estimated same-host source-to-paint age in the longer trial. [Actual app video and
scope](research/2026-11-05-app-gpu/report.md). GPU test workers/containers were
cleaned; the existing phone session remains CPU. Full five-minute stability,
motion/occlusion quality and physical-phone gates remain OPEN.

**Historical GPU component example:** a short original Cutie CUDA example completed
on four author frames with a supplied initial mask. The
[actual saved-output video and timings](research/2026-11-05-gpu-tracking/report.md)
are not a SAM/app GPU run, sustained FPS or quality pass. Further GPU work stopped
after allocation clarification; no GPU deployment or phone-session change.

**Registration refinement and editing are deployed:** the user-approved
[mask editor](51-registration-mask-editor.md) adds source-bound original SAM
parent-logit refinement, original candidate recommendations and explicit operator
Lasso/Brush/Color Wand, Undo and retained Library lineage. The
[actual execution](research/2026-11-05-mask-editor/report.md) passes paired original
masks/scores/logits, native Gazebo/API/Chromium Save/reload, 248 Python and 58
browser checks. The original phone counterexample is preserved and reproduced.
The new host/worker/UI are deployed together; existing Library data and APK
0.2.0 are preserved. Current private connection:
`runs/2026-11-05-mask-editor/phone-ready.json`. Physical-phone gestures/p50/P95,
held-out segmentation quality and recognition/search remain OPEN. Manual edits
are explicitly human corrections, not improved learned-model quality.

**Latest phone failure and replacement:** the supplied phone screenshot has a live
camera but disabled Arm because the native gait latched a 210 ms step violation
against its 80 ms limit. The generic UI hid that fault. The
[case and repair](review/2026-11-05-latched-gazebo-control-fault.md) preserve the FAIL.
The user authorized restart: fault disclosure and an explicit two-thread Mesa
rendering budget are deployed with the original durable store and unchanged APK.
Public Chromium Arm/move/release/Stop and the isolated 30-minute monitor/later
Arm subsets pass. The replacement actual-phone trial and unlimited recurrence
remain unverified. Current private connection
details are in `runs/2026-11-05-phone-unavailable/phone-ready.json`.

**Registration zoom is deployed:** [the frozen-image viewport](49-registration-image-viewport.md)
adds original Panzoom pinch/Move/zoom/Fit on the existing host. All 52 browser
scenarios and the native paired SAM mask comparison pass. Public asset hashes
match the tested build; the user must reopen the console. Same-phone gesture
acceptance remains pending. No APK/backend/tunnel or draft/store change.

**Dedicated console baseline:** the [dedicated phone console](48-console-release.md)
is integrated and running with native Gazebo, JPEG 50 and the separate original
SAM CPU registration worker. APK 0.2.0/code 2 adds native Back/resize handling.
233 Python, 42 browser, 8 scheduler and 5 Java tests pass; two normal native starts
and command/release/Stop subsets ran. Actual new-APK phone interaction remains
unverified. Current private connection details are in
`runs/2026-11-05-console-implementation/phone-ready.json`.

**Latest phone result:** the user confirms real Android movement and release-to-stop
on the explicit JPEG-50 remote-only profile. Logs corroborate adapter ACKs and
measured native Gazebo motion. The saved pilot also contains one `NOT_CONTROLLER`
with unresolved prior cause. Issue #1 stays OPEN. On 2026-11-05 the user explicitly
authorized restart; schema-v2 diagnostics and Telemetry are now deployed. New
phone workflow/ergonomic acceptance is still unverified. See
[the restart and controller/monitor UX audit](45-controller-monitor-ux-audit.md).

**Preserved operational failure:** the native Telemetry archive reached 64 MiB
and stopped recording. That recording failure remains. The later release restores
independent Live collection/transport and proves current updates against the full
store. Camera/control remain running; new retention policy is not approved. The
[preserved evidence and proposed repair](45-controller-monitor-ux-audit.md#newly-observed-deployed-failure-archive-quota-couples-back-into-live)
preserve the original failed isolation and ongoing recording **FAIL**; see document
48 for the separately repaired Live subset. No deletion or quota change hides it.
See [the actual phone pilot and follow-up](research/2026-11-04-teleoperation/report.md).

**Android packaging: build PASS; device workflow unverified.** The
[APK setup/build scripts](37-android-apk.md) produce a signed debug APK with a
local server selector, separate host-origin console, file-picker/export adapters
and explicit lifecycle handling. Java and browser checks pass; the attempted
software Android emulator did not reach usable package/activity services, so
that build stage did not verify installation, native file dialogs or real-phone
latency. The later phone-control pilot above is a separate executed subset;
file/dialog/lifecycle and full device acceptance remain incomplete. See the
[original build record](research/2026-11-03-android-apk/report.md).
No AI, simulation or physical-robot gate changes.

**User phone counterexample remains FAIL:** after restart, Arm succeeded but a
phone drive arrived with frame age 1.011 s and was rejected. The
[physical-phone follow-up](research/2026-11-03-phone-followup/report.md) preserves
that actual log and a separate, explicitly selected JPEG-50 bandwidth experiment.
Its smaller payload did not solve the failure: actual phone drive ages still
exceeded 1 second. The [next camera-transport revision](38-camera-stream-revision-proposal.md)
is proposed, not implemented or approved.

A [subsequent HTTP/control repair](research/2026-11-03-http-control-repair/report.md)
adds bounded parallel image reads and fresh-snapshot control admission. The user
still failed the first image-only repair; an intervening mixed-client/agent run
also FAILS and is preserved. A deterministic 400 ms RTT test exposed old nonce
reuse; new nonce issuance and fresh-status replies fix that test while 600 ms
remains explicitly rejected. Final-source Chromium touch moved real Gazebo
6.96 cm, Stop/Capture passed, and 189 Python / 24 browser / 4 scheduler tests pass.
The new host is deployed for a user-phone trial; **actual phone acceptance is
pending, not fixed by declaration**. [UI/UX issue #1](https://github.com/trungdangtapcode/Embodied-Scout-PuppyPi/issues/1)
tracks unclear state/feedback and native evaluation. No WebRTC/TURN/AI or APK
replacement is required by this repair.

The subsequent [issue #1 observability repair](42-teleoperation-observability.md)
adds correlated host/adapter command stages, persistent actionable phone errors,
read-only native Gazebo motion observations, source-linked post-motion image
timing and bounded diagnostic export. Two sustained public JPEG-80 browser runs
still FAIL on stale frames; the explicitly selected JPEG-50 profile passes 29
recorded cycles, a separate two-by-20-second held-input repeat and a final short
measurement-chain run. [Actual execution and preserved failures](research/2026-11-04-teleoperation/report.md)
do not qualify JPEG 80, physical stopping/speed accuracy, a new transport or the
actual phone. Issue #1 remains OPEN pending an isolated user-phone trial.
The subsequent pilot passes initial movement/release-to-stop only; its captured
rejection and the pending schema-v2 patch remain explicit in that report.

The approved [Telemetry Console implementation](44-telemetry-console-implementation.md)
now integrates original uPlot, MCAP and psutil into Health: Signals, Events,
Processes, Sessions and Connection. Actual native simulator execution records
movement, correlated commands, original event images and successful MCAP import.
Durable bounded history, explicit archive gaps and independent Stop have software
regressions. See [actual app evidence and limits](research/2026-11-05-telemetry-app/report.md).
The earlier [research specimen](43-telemetry-console-research.md) remains historical.
The user subsequently authorized a restart and the new host code is deployed;
actual Android telemetry interaction and same-phone off/on latency remain unverified.

The user then requested [WebRTC research before choosing a transport](39-webrtc-research-and-decision.md).
Pinned original aiortc CPU examples/codecs and recorded Gazebo replay run in
same-host Chromium. STUN gathering succeeds. Actual Android 12 / WebView 156 exposes both APIs,
but its captured state is ICE checking / DTLS new with zero received media;
TURN, completed phone connectivity, live source-to-RTP identity and Capture
semantics remain open. No production WebRTC path is delivered.

The [camera freshness follow-up](research/2026-11-03-camera-freshness/report.md)
repairs live selection at HTTP arrival and displayed-frame UI readiness. Short
actual Gazebo/public-tunnel Chromium checks pass 11 captures and a 4-second
movement with 6.6 cm measured simulator displacement. Physical-phone and sustained
Internet control remain unqualified; the earlier public failure is preserved.

**Simulation: local directional subset PASS; public-tunnel acceptance FAIL.**
The new [Gazebo profile](34-hiwonder-simulation-integration.md) executes actual
Hiwonder VM model/controllers, ROS Noetic/Gazebo dynamics/RGB, original KDL IK and
an explicitly authorized custom classical gait. Its [actual app report](research/2026-11-03-gazebo-app/report.md)
records joint-driven movement, Stop, pause/reload, source clocks and screenshots.
The public-tunnel probe disarms on stale displayed evidence and remains unqualified.
AI on this new imagery, exact speed tracking and physical operation are unqualified.
The old phone commands still use their custom Python/NumPy/OpenCV kinematic
renderer; their old metrics/certificates are not transferred. Read the original
[simulation-path audit correction](review/2026-11-01-code-integrity-audit.md#2026-11-02-simulation-path-acceptance-failure).
Existing transport/model results retain their stated synthetic scope only.

The default Gazebo scene now uses a [furnished room with actual upstream assets](research/2026-11-03-furnished-gazebo/report.md)
and 960×720 native camera output. Wood flooring, furniture and light are rendered
in Gazebo; the old sparse room remains an explicitly selected diagnostic scene.
The scene upgrade has separate local control/render evidence, not AI or physical
qualification, and does not repair the public-tunnel failure.

The [phone tunnel guide](33-phone-tunnel-and-latency.md) adds a prepared one-command
remote-only session with AI off. Its [actual public-tunnel measurement](research/2026-11-02-phone-tunnel/report.md)
records 5.00 host FPS, 3.92 painted FPS and input-to-image p50/p95 of 665/779 ms
over 60 seconds and 24 touches. Chromium touch emulation ran on the same host;
this path uses the kinematic renderer and has no ROS or physical phone/robot.
The browser now coalesces pending image requests and retains decoded images
until replacement, with a delayed-JPEG regression. No AI quality status changes.

The [Field Instrument mobile redesign](design/2026-11-03-field-instrument/report.md)
prioritizes uncropped video, landscape controls and explicit source disclosure.
Its UI tests and local Gazebo screenshots are separate from AI quality, physical
phone and public-tunnel acceptance.

The [Mission Console execution report](research/2026-11-03-mission-console/report.md)
adds five connected workspaces, proportional control, persistent captures,
bounded session recording/read-only replay, health and an independent phone-camera
mailbox. Actual Gazebo capture → original Mind Palace → cited answer passed with
8/10 authorized API attempts. Original SAM/Cutie produced model observations but
continuous Gazebo tracking FAILS with `TRACKING_CATCHUP_EXCEEDED`. Browser-camera
transport is tested with fake camera input; no physical-phone/fusion qualification.

The [tracking startup audit](35-tracking-bootstrap-audit-and-proposal.md) traced the
Gazebo failure to an uncompleted bootstrap bridge. The user subsequently authorized
[experimental v3 direct handoff](36-tracking-direct-handoff.md), now implemented
with exact original-image/mask initialization and latest-only pending work from
selection onward. All three [actual CPU/Gazebo attempts](research/2026-11-03-tracking-handoff/report.md)
reached live but then failed the preserved 0.6-second steady gap requirement.
Continuous tracking and the five-minute/5 FPS/quality gates remain **OPEN / FAIL**;
the explicit 4-second initial envelope is experimental, not quality-qualified.
Default v2 and its historical failures remain intact. The historical bootstrap
count is one seed plus 18 subsequent observations.

The user-approved [camera registration implementation](41-camera-object-registration.md)
now executes Freeze → original SAM 2.1 tiny → operator-approved crop → named
multi-view references → durable Library reload/append. The isolated CPU worker,
revision/ownership gates, appended provenance migration and full-viewport task
are integrated. Native Gazebo plus Chromium touch over public HTTPS passed a
recorded save/reload; paired upstream masks/scores/logits match on three prompts.
A sustained 600-second real-model offered-load run retained at most one running
and one pending prompt. [Actual evidence and open gates](research/2026-11-04-camera-registration/report.md)
separate these results from the unrun 20-scene quality set, 30-sequence latency
qualification and physical-phone acceptance. Registration does not qualify new
galleries for identity/search or resolve the prior phone-control/tracking FAIL.

## Mandatory critical review: OPEN / FAIL

Read the [FATAL / CRITICAL / LETHAL capability-integrity review](review/2026-10-31-fatal-critical-lethal-capability-integrity.md)
before using any capability claim below. Local app integration is implemented,
but the requested research-backed autonomous perception/room-understanding path
has not been delivered. No pretrained vision inference, upstream room-memory
pipeline, learned world model, or RL locomotion was demonstrated in the audited
default demos. Their absence is a failed acceptance condition for those claims,
not a reason to substitute heuristics, mocks, or manual labels.

Heuristics are acceptable when explicitly proposed as heuristics from the outset.
Claims of AI/model execution require actual inference; claims of integration from
a research repository require that implementation in the supported execution path.
These corrections govern progress reports and the interpretation of Integrated
labels, which describe only the stated local software subset. The incident remains
open until the promised paths run with evidence; adding this review does not fix code.

Subsequent [upstream execution evidence](20-room-memory-upstream-validation.md)
records a genuine Mind Palace + GPT-4o component replay on one public image,
repeated successfully with a committed reproducer. A subsequent user-selected
`gpt-6-luna` replay also passed with an explicit API adapter; all eight calls
returned that model. This is outside the app and
does not change default-demo claims or close the incident. The original benchmark
still fails on missing scene data (download quota); the tested ReMEmbR OpenAI
profile fails initialization. No robot or local GPU inference was used.

The subsequent [Mind Palace fix proposal](21-mind-palace-integration-fix-proposal.md)
reproduces four malformed-input/fallback boundary behaviors offline and verifies
Huey 3.5.3 SQLite queue/consumer mechanics in a separate process. It proposes
validated upstream adapters, durable episodes/jobs and app capture/question flows.
The user subsequently accepted that design. The [recorded-memory app integration](22-mind-palace-app.md)
now executes the actual pinned Mind Palace source with `gpt-6-luna` through a
separate Huey worker. The [app execution report](research/2026-11-01-mind-palace-app/report.md)
records real UI capture, three synthetic episodes/two regions, persisted answers,
validated image citations, cancellation/source-loss/occlusion and a paired baseline.
Both comparison questions answered; the missing-witness question was inconclusive.
The tiny direct-all-images baseline was faster/cheaper in reported tokens; no
research superiority, held-out real-room quality or physical capability is claimed.
The broader incident remains OPEN / FAIL and the user's delivery rating is unchanged.

## Current code-integrity follow-up

The [2026-11-01 audit](review/2026-11-01-code-integrity-audit.md) found additional
silent substitutes, authored success labels and misleading score/return semantics.
Corrections reject unsupported backends/empty evidence, remove central/overview
crop substitution, preserve unknown angles and distinguish logical HOME from
measured motion. The app now exposes an authenticated method/source inventory
and explicitly labels custom Python/OpenCV heuristics, human/script assertions
and actual optional Mind Palace reuse. New storyboards are permanently labeled;
historical artifacts are preserved with corrections. This does not deliver the
missing research models or close the original incident.

## Implemented baseline

### Station search: evaluated simulator flow now passes

The [native-geometry correction report](research/2026-11-02-geometry-fix/report.md)
records original YOLOE/DINOv2/ByteTrack/DISK/LightGlue and AnomalyDINO, native OpenCV
fundamental estimation, observed AprilTag localization and original PythonRobotics
in the bounded known-map kinematic simulator. Final repeated acceptance passes
**13/13** required cases. A separate fresh qualified run publishes a real model
sighting and passes browser reload, Library history and Room timeline/query.
Default publication remains disabled; an explicit flag requires the matching
source/environment/profile and evaluated-gallery certificate. Arbitrary new
objects, real rooms and physical PuppyPi operation are not qualified.

Earlier failures are preserved: [the original role/identity failure](review/2026-11-02-yoloe-identity-gate-case.md),
[the search-v3 11/13 repeat](research/2026-11-02-identity-fix/report.md), and v4's
first 12/13 batch. Project homography assumptions, camera cadence, unnecessary
fitting of unresolved regions, native no-model handling and mobile error/nav
bugs were corrected without changing identity thresholds or the frozen appearance
fit. The original unknown-object regression also executes the actual appearance
veto after the geometry repair. These are measured simulator subsets, not a
learned world model, physical navigation or a statistical real-room accuracy
claim. The critical incident remains OPEN and the user's rating is unchanged.

### Executed visual-prompt and descriptor-comparison subsets

The [YOLOE app profile](24-yoloe-vision.md) now invokes the pinned author source,
SAVPE checkpoint and the Ultralytics ByteTrack implementation in a separate CPU
worker. The [actual execution report](research/2026-11-01-yoloe-app/report.md)
records Library enrollment and camera-window inference through the browser on
58 renderer frames, persisted masks/boxes/crops/associations, actual upstream
call counts, desktop/phone screenshots and three artifact-failure jobs with null
results. No GPU, paid API, Pi or physical robot was used in this new experiment.

Execution is integrated; exact-identity quality is **FAIL / unverified**. Moving-
object precision/recall was 59.3%/97.2% in the tiny development fixture; empty-room
and decoy false positives remain, and changed-view recall was 72.2%. Do not count
model execution as automatic inspection, learned room/world modeling, navigation
or RL. F03 and the broader critical incident remain unpromoted. The separate
[DINOv2 comparison proposal](25-visual-identity-fix-proposal.md) has genuine CPU
probe evidence and was subsequently accepted and integrated as described below.

The subsequently accepted **combined YOLOE + DINOv2 + custom cosine/margin +
ByteTrack profile** now has [actual app evidence](research/2026-11-01-dual-vision-app/report.md):
103 rendered frames across nine conditions, genuine source/checkpoint execution
for both models, raw/rejected proposals, reference-image comparisons and eight
explicit required-component/profile/cache failures. New jobs require explicit
version 2; historic profiles are not upgraded implicitly. The worker remains CPU
only. 106 Python and eight Chromium tests plus check/frontend/package builds pass.

In the paired synthetic moving scene, candidate precision rises to 100% while
recall falls from 32/33 to 25/33 under the declared custom rule. Novel-angle recall
is only 15/36, and an unknown object with identical visible faces produces 11
false supported candidates. These development/limited condition-split results do
not establish calibrated rejection, verified exact identity or real-room quality.
The app retains candidate status, does not write verified sightings and does not
claim absence, navigation or a learned predictive world model. The critical
incident remains OPEN / FAIL; this is executed model reuse, not full-goal closure.

The Python package implements AprilTag pose estimation, foreground proposals,
multi-view appearance prototypes, distractor matching, station priors, search
planning, a mission state machine, and ROS 2/TCP adapters. Tests cover synthetic
perception, planning, verification, and the loopback relay watchdog.

The default visual encoder is a handcrafted spatial descriptor. A Torch Hub
adapter exists, but the inherited experiment scripts explicitly instantiate the
spatial encoder. Their results do not evaluate DINOv2, DINOv3, or YOLOE.

`ObjectLibrary` now persists object identities, reference crops/prototypes, and
timestamped assertions in a versioned SQLite/evidence store. It can restore the
existing `ObjectMemoryBank` with same-mode station counts. The legacy mission FSM
does not yet write observations to this store automatically.
`VerificationSession.confidence` and `MatchResult.calibrated_score` are heuristic
scores; their names do not establish statistical calibration.

## Integrated local operator workflows

`python -m teach_and_find` supports object enrollment, listing, rename, reference
replacement, archive, candidate ranking, observation recording, history,
last-seen lookup, persistent checklists, and HTML/JSON evidence export. Inspection
rules evaluate recorded presence/absence/placement assertions with freshness,
quality, provenance-mode, and contradiction handling. CLI assertions and quality
inputs are supplied by the operator; automatic checklist predicates from images remain pending.
The separate combined-model candidate profile above does not write asserted facts.

Run `make demo-assistant` for four synthetic objects and a portable report. It
reopens persisted state and yields one pass, two failures, and one unknown.
The [operator guide](10-operator-workflows.md) records entry points, limitations,
and feature-specific test evidence. No robot is contacted by this workflow.

## Integrated mobile operator console

The [field console](13-mobile-console.md) adds a responsive Preact/TypeScript PWA
served by optional FastAPI on the host. Monitor shows camera and connection state;
Control provides bounded hold-to-drive with an exclusive expiring lease; Inspect
records operator assertions against displayed fresh frames and evaluates saved
checklists; Library supports enrollment, rename, archive, and image history.
Reports download as HTML/JSON/image ZIP bundles. The CLI and app share the core
and versioned store. The default robot is an interactive synthetic renderer.
The interface defaults to English, with an explicitly selected Vietnamese locale
stored in the browser. Language changes disarm manual control.

Monitor now also offers **Room memory**: a recorded-region browser, an image-linked
timeline, three bounded historical questions and durable/exportable answer
snapshots. **Analyze a viewpoint** connects the existing foreground proposal and
appearance-matching baseline to the displayed frame. Ranked candidates require
explicit operator confirmation before becoming observations. No proposal does
not mean absence; finite sightings do not certify continuous presence. This
local workflow and its application-first delivery sequence are documented in
[the application plan](19-application-delivery-plan.md). SQLite v4 preserves
existing evidence and adds query/analysis/confirmation records.

Python tests cover leases, replay rejection, stale evidence, transport metadata,
API/storage workflows, and stopping during an in-flight send. Chromium browser
tests cover desktop/phone layouts, upload, evidence capture, report download,
hold/release, blur, stop, reconnect, and static-only offline caching. These are
software integration results; physical phone installation and robot execution
remain unverified. Search missions and third-person phone capture are not wired
into this UI.

## Evidence boundaries

| Evidence | What it supports | What it does not establish |
| --- | --- | --- |
| Unit and loopback tests | Tested software behavior on synthetic inputs and a local TCP connection | Physical walking, collision avoidance, Wi-Fi behavior on the robot |
| Persistent library / CLI / report tests | Restart, schema upgrades, image integrity, annotation-driven inspection, provenance separation | Automated absence detection, calibrated uncertainty, autonomous inspection patrol |
| Synthetic image benchmark | Search and verification decisions for the supplied rendered objects | Generalization to real objects or end-to-end physical control |
| MuJoCo images and animation | CAD scene assembly and rendered viewpoints | Closed-loop physics, learned gait control, sim-to-real transfer |
| Driver audit | Constraints inferred from the inspected vendor source | Validation on the user's specific robot/firmware |

The synthetic evaluator places the camera at selected station and object views.
It does not integrate every issued velocity through a physical locomotion model.
Reported travel is a simulation estimate, not measured hardware odometry.
Returning to `HOME` is represented in mission logic; successful physical return
still needs a navigation execution test.

The historical 100% result concerns 40 synthetic trials for the full-system
variant. It is neither a hardware success rate nor a guarantee on new objects.

## Deployment facts from the current code

The [visual deployment map](12-deployment-map.md) maps files to the development
host, Pi ROS environment, and vendor hardware. The current local application
runs in host `.venv-dev`. The optional [Gazebo integration](34-hiwonder-simulation-integration.md)
now adds a Dockerfile and thin C++ wrappers for original KDL and ROS camera
components. No project firmware or Compose stack is provided. The original
kinematic phone profile and its evidence remain separate.

The Pi relay is a ROS 2 prototype (`rclpy`), not a ROS 1 implementation. Its live
dependencies and the installed robot environment remain unverified. The host
connects to the Pi TCP server. The legacy `F` request remains bare JPEG; the new
`M` request carries camera/session identity, sequence, and relay-local frame age.
The host estimates capture UTC conservatively using frame age and round-trip
time; this is not synchronized multi-camera timing. A command ACK does not
measure executed motion. The relay watchdog
is a Python timeout callback publishing zero velocity, not a hardware-verified
stopping-time guarantee. The direct ROS node's timer implements only station
selection and alignment/recovery, not a complete live mission loop.

## Planned expansion

Memory Scout and Inspect and Explain have local persistence/reporting foundations.
Their autonomous robot flows, Look-or-Ask, Body-aware Active Vision,
speech interaction, and learned visual route following remain
planned. Feature-level status and acceptance criteria are recorded in
[the feature roadmap](06-feature-roadmap.md). A planning entry is not an
implemented feature.

The [interactive target-tracking design](26-interactive-target-tracking.md), dated
2026-11-02, adds planned F40: select a camera object with a point/box, preview its
actual SAM 2.1 mask, then propagate it on future frames through original Cutie.
Ten repositories were source-inspected; the proposed new models were not installed
or executed and no new app interaction was integrated. Design figures are authored
proposals. CPU live throughput and automatic identity recovery remain unverified;
the current recorded-window profile and its failed identity gate are unchanged.

A later [actual tracking-component probe](research/2026-11-02-tracking-execution/report.md)
now executes SAM 2.1 tiny and original Cutie base-mega on CPU over 12 synthetic
frames. With eight threads, the recorded mean Cutie step was 0.247 s (4.05
compute-step FPS); the separate CUDA trial failed on insufficient available VRAM.
The earlier source-audit-only statements describe the planning stage. No phone
target selection, live session or quality gate is delivered by this CLI probe.

A subsequent [full app execution](research/2026-11-02-stream-app/report.md) integrates
actual frozen-image SAM preview and future-frame Cutie tracking in Monitor.
Two requested-5-Hz sessions fail from accumulated lag; camera callbacks remain
about 3.9 FPS. Concurrent real vision, Mind Palace capture and QA complete using
8 of 15 authorized API attempts. A separate explicit 3 Hz/box-prompt diagnostic
processes 123 observations over one minute at about 2 callback FPS, then stops.
These are authored-render inputs and Chromium mobile/network emulation, not a
physical phone or robot. The [operating guide](27-live-tracking-app.md) lists
missing Find-again/recovery, export and quality work. The full F40 feature,
5 FPS release gate and critical incident remain unfinished/FAIL.

The user subsequently required a scheduling redesign rather than treating overload
as a hardware-only issue. The [v2 scheduling contract](28-live-stream-scheduling.md)
now uses a latest-value mailbox, separate bootstrap/live inbox policies and
observable replacement counts. [Actual correction evidence](research/2026-11-02-tracking-freshness/report.md)
records 292 observations over 120 seconds with one concurrent real vision job,
peak live pending 1 and no catch-up failure. Mask callbacks are about 2.41 FPS;
quality, physical tests and the full 5 FPS/five-minute gate remain unpassed.
The [critical scheduling review](review/2026-11-02-live-stream-overload.md) and
AGENTS.md record the engineering lesson. Original failures are preserved.

The [Room Patrol proposal](16-room-patrol-world-model-proposal.md) adds planned
F38 bounded patrol and F39 temporal room-model queries, extending the same memory,
inspection and phone-observer foundations. It does not add a physical executor,
metric reconstruction or obstacle avoidance to the current application.

The [deep research audit](17-deep-research-active-room-inspection.md) identifies
close prior art for patrol, persistent graphs, active views and fault diagnosis.
It proposes joint scene-change/source-reliability evaluation with asynchronous
robot/phone evidence. This is an unimplemented research hypothesis, not a
demonstrated novelty or capability; F33–F39 statuses remain unchanged.

The [skill-based deep review](18-deep-research-room-intelligence.md) adds 27
primary papers/documentation sources, persisted evidence and claims, and a
readable HTML/PDF report. It prioritizes coverage-aware temporal claims and
prospective robot/phone acquisition over generic joint diagnosis. Periodic gated
temporal monitoring is the required strong baseline. This remains a research
proposal; no new perception, phone or physical-patrol capability is delivered.

The new [Phone Observer track](11-phone-observer-research.md) plans a fixed phone
camera for external robot localization, cross-view evidence, view selection, and
paired replay. It reuses the same store and policies. Robot camera provenance is
now persisted in SQLite v4; external-phone streaming, clock alignment/error
bounds, calibration lifecycle, and cross-view fusion remain planned. The operator
PWA uses the phone as a display/controller, not as this third-person camera.

## Hardware assumptions to resolve

- Confirmed by the user: **PuppyPi Standard**, with **more than three months**
  available. Raspberry Pi board, firmware, and ROS version remain unverified.
- Available camera motion, IMU stream, and repeatable body pose range.
- Reliable movement primitives, camera calibration, and network latency.
- Whether the environment has a GPU host, depth sensing, microphone, or speaker.

Use bounded indoor routes and station localization for the initial deployment.
AprilTags alone do not provide obstacle avoidance. Keep robot-side stop behavior
independent of model inference, and validate each motion primitive before using
it in a mission. No live hardware capability is marked verified yet.

## Documentation precedence

This status page and the numbered 06–21 documents describe current scope. Documents
01–05 and the 2026-10-30 handoff remain historical source material. Statements in
those files about novelty, ROS distribution compatibility, hardware safety,
onboard model runtime, and sensor range need the corresponding implementation
or hardware evidence before reuse as current claims.
