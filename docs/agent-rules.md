# Additional PuppyPi project rules

These rules continue the [repository instructions](../AGENTS.md).
Read the relevant sections along with the original feature contracts and
run records. Paths in commands are relative to the repository root.

## Critical recurring case: inflated academic and feature reports

- Academic updates, teacher messages, README bullets, UI copy and handoffs are
  capability claims. Apply the same implementation/evidence gate as a demo;
  never relax it because the requested deliverable is only prose.
- Never bundle separately working components into a claimed end-to-end feature.
  Genuine YOLOE/DINOv2 or SAM/Cutie jobs elsewhere in the app do not establish
  learned station search, research-backed active multi-view verification,
  automatic sightings or autonomous navigation. Trace the complete claimed path.
- Registration, image storage, SQL history and timelines are legitimate software
  features. Identify whether object identity/region comes from an operator,
  authored fixture or actual model output. Recorded last-seen assertions are not
  automatically inferred locations or current state. Distinguish these clearly
  from learned perception and genuine research-repository integration.
- Explicitly disclose the legacy station search/multi-view baseline when it is
  referenced: authored station graph, custom OpenCV descriptors/weighted scoring,
  fixed candidate angles and simulator-provided camera poses. This is a heuristic
  prototype, not an executed learned perception/navigation pipeline. Its default
  selection is distinct from a model-failure fallback; neither excuses a false
  research/AI claim. Report a missing promised integration as FAIL.
- Correcting overstated prose is necessary, but does not deliver the missing
  implementation or authorize downgrading the agreed feature. Do not treat a
  disclosure label, status rewrite or another review as resolution of the defect.
- Before composing a progress claim, record its actual entry point, method,
  upstream implementation if claimed, execution artifact, label/location provenance
  and software/quality/simulation/physical evidence limits. Omit unsupported RL,
  world-model, navigation and competing-app superiority claims.
- The 2026-11-02 teacher-update draft repeated this reporting failure after prior
  integrity instructions. Read the concrete [case review](review/2026-11-02-academic-claim-inflation.md).
  The outstanding station-search/multi-view integration and original critical
  incident remain OPEN; do not silently turn them into completed CRUD features.

## Visible implementation disclosure

- Disclose the actual method at its point of use in the app, API and exports:
  custom Python/OpenCV/NumPy heuristic, human assertion, authored script/fixture,
  actual learned inference, or actual upstream implementation reuse. A research
  citation or installed framework never upgrades a custom baseline's status.
- Label every generated authored storyboard frame. Never display authored
  identity, score, motion or success as an inferred/measured result. Preserve
  historical artifacts with a prominent correction instead of rewriting evidence.
- Unknown backend names and required-model failures must raise errors; never
  select a baseline implicitly. Keep unknown angles/poses unknown rather than
  inventing coordinates. Report logical graph bookkeeping separately from motion.
- Keep method/configuration inventory separate from per-run execution evidence.
  Checked citation membership is not independently verified factual correctness.
  Consult `docs/review/2026-11-01-code-integrity-audit.md` before capability claims.

## Architecture and configuration

- Keep the Python core independent of ROS, model transport, and UI frameworks.
  Convert vendor/model output into project-owned records at adapter boundaries.
- Put operational defaults in `teach_and_find/config.py`. Configure model names,
  devices, endpoints, and deployment paths through Settings/environment values.
- Reuse existing interfaces before adding new frameworks or abstractions. Keep
  historical deterministic baselines available only as explicitly selected test
  or comparison paths. A model required by a promised capability is mandatory
  for that capability; an offline baseline must never substitute for it.
- Separate observations, derived beliefs, proposed actions, and measured action
  results. Timestamp captured evidence and preserve its provenance.
- Multi-camera evidence must retain camera/session identity, capture clock
  uncertainty, and calibration revision. Arrival time alone is not synchronization.
- Use explicit schema versions and migrations when durable storage is added.
  Never silently reinterpret stored embeddings from another model/preprocessor.
- Preserve vendor source assets, historical experiment records, and handoffs.
  Add corrections in current status documents instead of rewriting old evidence.

## Recorded-memory worker

- The supported Mind Palace app profile is recorded-memory question answering;
  use the actual pinned upstream through `MindPalaceAdapter`, never the legacy
  appearance baseline or operator assertions as an inference substitute.
- Prepare the optional source/environment with `make memory-setup`; run paid
  inference only in the separate `make memory-worker` process. The host app uses
  `.venv-dev/`, the optional worker uses `.venv-memory/`; preserve `.venv/`.
- Keep local visual-target checking separate from global answer readiness. Sparse
  recorded captures cannot establish current state, continuous coverage, exact
  identity, autonomous navigation or a learned predictive world model.
- `scripts/experiments/recorded_memory/app.py --allow-paid-api` is an explicitly opt-in,
  synthetic acceptance experiment, never a default test or physical robot demo.
  Consult `docs/22-mind-palace-app.md` and its actual execution report before
  promoting this profile's status or claiming a research advantage.

## Camera registration

- The user approved the original SAM 2.1 tiny image-registration method on
  2026-11-04. Read [the operating guide](41-camera-object-registration.md)
  and [actual execution](research/2026-11-04-camera-registration/report.md).
  Registration is operator-guided region selection and reference management;
  object names and multi-view grouping are human assertions, not inferred identity.
- The user approved and deployed the refinement/editor revision on 2026-11-05.
  Read [the versioned contract/guide](51-registration-mask-editor.md) and
  [actual app evidence](research/2026-11-05-mask-editor/report.md). Worker
  protocol 2 must qualify the heartbeat; never let an old worker silently process
  a new refinement request as fresh selection. Explicit parent/source/logits are
  mandatory; unknown request versions fail. Keep historical v1 jobs unchanged.
  Manual Lasso/Brush/Color Wand use actual OpenCV, retain original model output
  and edit/restore/undone-branch lineage, have no inherited SAM score, and cannot
  become SAM logits. This software subset is deployed; independent held-out
  segmentation and actual-phone acceptance remain OPEN.
- Bind editor geometry/readiness to its current immutable source/job/candidate
  and interaction mode. Do not use a delayed destructive effect to clear a prior
  state after a newer user event: it can erase a fresh gesture. Preserve the
  actual fast-tool-change/Wand failure and its regression. An enabled old action
  or unchanged mask after an API rejection does not prove Undo; assert the actual
  response, restored bytes and lifecycle state before claiming success.
- Keep the exact source JPEG, canonical RGB/decoder/pixel hash, full prompt,
  selected original mask/scores/logits, crop, actual imported upstream file/hash
  and approving actor together. Never select a newer image behind the editor.
  Mask/crop approval requires load readiness for the current image, job, candidate
  and rendering generation; delayed callbacks cannot authorize another candidate.
- Keep viewport transforms separate from frozen evidence and SAM input. Zoom/pan
  must transform image, mask and annotations together and invert the actual screen
  matrix for source-pixel prompts. Navigation/multi-touch/cancel must never submit
  an annotation; retain exact source and approval generations. See the
  [image viewport implementation and paired original masks](49-registration-image-viewport.md).
- A multi-mask candidate index is not a quality rank. Preserve raw indices/scores
  and distinguish preview recommendation from explicit approval and actual quality.
  Iterative correction requires an explicit, source-bound parent mask/logits when
  the selected method calls for it; saving logits or adding more controls does not
  establish that refinement executes. See the
  [mask-selection counterexample and research](50-segmentation-refinement-research.md).
- Use the separate SAM-only supervised worker via `make enrollment-setup` and
  `make phone-gazebo-register` (or local `make gazebo-register`). It shares the
  pinned SAM adapter with tracking preview, not Cutie/video scheduling. One native
  computation plus one replaceable full prompt, explicit quotas/deadlines and
  no source/checkpoint/device fallback. Keep Torch out of the API/supervisor;
  metadata sent over the process boundary must use primitive types.
- Registration requires acknowledged Stop; editing excludes Arm. Pausing permits
  a later explicit Drive session, never automatic repositioning/rearm. Explicit
  Stop must request a new zero acknowledgement even if already disarmed. Close
  idle native halt channels after ACK rather than retrying a movement command.
- Registration defaults to durable `data/gazebo-registration/`; an explicit
  `--data-dir`/`TEACH_FIND_DATA_DIR` takes precedence. Managed hosts acquire the
  per-store lock before starting processes. Preserve saved lineage independently
  of Replay/draft cleanup; never globally delete blobs still referenced by it.
- Same-origin device cookies preserve unsaved-draft ownership across restart and
  re-pairing; a new temporary tunnel origin is a different owner. Do not silently
  transfer a draft. Saved Library references remain shared to authorized sessions.
- Native Gazebo/Chromium software execution and paired original masks passed;
  the 20-scene segmentation set, 30-sequence phone latency and physical-phone
  acceptance remain unverified. Keep new gallery revisions unqualified for search
  until their own matching certificate exists. Legacy spatial descriptors remain
  disclosed compatibility artifacts, not SAM/DINO inference or fallback.

## Visual perception worker

- The optional app vision profile requires the pinned YOLOE author SAVPE model,
  the original DINOv2 ViT-S/14 backbone and the Ultralytics ByteTrack implementation
  distributed in the YOLOE source. Both learned models must execute; no YOLOE-only
  output may substitute for a required descriptor failure. Use `make vision-setup` and the separate `.venv-vision` CPU
  worker. Preserve the other environments; do not import its models into the
  camera/control worker or install both OpenCV wheel variants in one environment.
- Consult `docs/24-yoloe-vision.md` and the actual app execution report. A completed
  inference job is not a passed identity-quality gate. Keep raw false positives,
  missed detections and conflicting prompt labels visible; never correct them
  with simulator truth or an undisclosed marker/background blacklist.
- Rendered references and scenes are explicitly authored test inputs. Evaluator
  object identities, boxes and trajectories must not enter inference. Record
  source/checkpoint hashes and executed upstream calls separately from inventory.
- The user accepted the combined YOLOE → DINOv2 comparison → ByteTrack design.
  The comparison's maximum cosine/margin rule is explicitly custom, hand-selected
  decision logic, not a calibrated probability or an upstream identity classifier.
  Preserve raw/rejected proposals, per-reference cosines and false accepts/misses.
  A supported candidate is not confirmed identity, presence or current location.
- New vision jobs require explicit profile version 2; do not reinterpret older
  queued jobs or legacy descriptors. Check the DINOv2 loader cache digest as well
  as the original checkpoint. The research-only probe is distinct from the actual
  production adapter and per-run combined-model evidence.

## Interactive tracking component evidence

- Consult `docs/26-interactive-target-tracking.md`, the current
  `docs/28-live-stream-scheduling.md`, and actual
  `docs/research/2026-11-02-tracking-freshness/report.md` before tracking claims.
  Original SAM 2.1/Cutie app selection, preview and future-frame inference ran on
  CPU over rendered input. Profile-v2 latest-frame scheduling produced 292
  observations over 120 seconds with bounded pending work. The full 5 FPS gate,
  held-out identity/segmentation quality, Find-again/recovery and physical
  acceptance remain unpassed. The older component report is historical evidence,
  not a reason to call this delivered subset unimplemented or the full feature done.
- The opt-in component environment is `.venv-tracking/`; preserve the other
  environments. CPU runs must hide CUDA before CUDA discovery: the original SAM
  constructor can otherwise warm a GPU cache despite a CPU model request.
  An explicitly requested CUDA run must fail on device/memory failure, never
  retry on CPU implicitly. The recorded CUDA OOM is a free-VRAM failure, not proof
  that this machine lacks GPU hardware or that CPU execution is impossible.

- On 2026-11-05 the user explicitly confirmed the GPU application test after
  allocation clarification. [Actual GPU app execution](research/2026-11-05-app-gpu/report.md)
  is distinct from the earlier four-frame author example: original SAM/Cutie,
  native Gazebo and actual UI, first repeated-source FAIL, then requested
  15-second/final-code 5-second completion after repair. Short-run published
  cadence 5.02 FPS and browser paint cadence 4.00 FPS do not qualify the unchanged
  five-minute, held-out quality or physical-phone gates. The GPU test processes
  were cleaned; the existing phone host remains CPU. Do not reuse superseded
  allocation-pending notes to request the same confirmation again.

## Calibrated search completion work

- Consult `docs/31-identity-contradiction-fix.md` and the actual
  `docs/research/2026-11-02-identity-fix/report.md` for search v3. Original
  AnomalyDINO executes through the required isolated CPU process and rejects the
  preserved shared-front/different-side false confirmation. Its five-sample
  original sklearn scalar fit is a development decision, not identity probability.
  The repeated full app batch is **11/13, FAIL**; never promote the earlier
  pre-state-guard 13/13 result as current qualification. That v3 profile remains
  unqualified; subsequent v4 evidence is separate.
- Preserve `docs/review/2026-11-02-multiplane-geometry-case.md`: one homography
  rejects valid multi-face 3D correspondences. The user's subsequent fix instruction
  authorized the reviewed native fundamental-matrix repair in search v4. Read
  `docs/32-native-geometry-repair.md` and the actual
  `docs/research/2026-11-02-geometry-fix/report.md` for current execution and gates;
  do not reuse the historical pending-approval status as current. Do not drop
  reference coverage or lower thresholds to conceal a failed positive case.
- Upstream model reuse does not validate a project-owned downstream assumption.
  Test the intended geometry on nonplanar inputs and preserve actual failing
  point pairs. Apply the gallery-support gate before downstream local matching.
  The pinned OpenCV estimator's specific empty-model assertion must remain
  explicit unsupported evidence, with raw error and no alternate solver; unknown
  native failures and required-model/source failures remain terminal. Long error
  text must wrap on phones without hiding information. Preserve the first v4
  12/13 failed batch and the later repeated evaluation separately.
- The final v4 repeat passes 13/13, and a fresh qualified app run passes actual
  publication, reload, Library history and Room timeline/query. This qualifies
  only the recorded synthetic profile and evaluated gallery scopes. Default
  publication stays disabled; an explicit flag still needs a matching real
  certificate. Never inherit a four-view certificate from a one-view gallery,
  qualify arbitrary new enrollment, claim real-room accuracy or close the broader
  incident from these results. Historical Room lookup is project-owned retrieval,
  not an executed Mind Palace question or a learned world model.
- Camera polling periods include capture/render work. Skip missed periods without
  catch-up or queues; never append a full interval after slow capture. The actual
  three-app same-case camera regression passes, but is not full identity quality
  qualification or requalification of live tracking FPS.
- The opt-in search path is documented in `docs/29-complete-teach-search-memory.md`.
  Historical v2/v3 identity acceptance is **FAIL**, including a false confirmation.
  Preserve those results. The later v4 simulator subset does not establish
  arbitrary-object identity or physical completion.
- Keep `SearchSettings.quality_qualified=False` until a frozen positive, negative,
  ambiguity and failure evaluation passes with recorded evidence. Never toggle it
  merely to allow automatic-memory publication or make a demonstration pass.
- On 2026-11-02 the user explicitly accepted revised model roles: YOLOE proposes
  regions, DINOv2 supplies gallery identity, DISK/LightGlue verifies geometric
  correspondences across views. New search payload v2 uses vision profile v3.
  Preserve original vision profile v2 and historical failures; never reinterpret
  them as the revised method. See the detailed identity-gate case in docs/review.
- Search transport uses separate latest-only status/camera slots and an independent
  leased sender. Camera HTTP, model inference or a stalled producer must never
  create a motion queue, renew stale movement, or automatically rearm.
- The search renderer owns truth only for evaluation. Navigation consumes observed
  tag pixels plus supplied map/calibration, never renderer pose or object labels.

## Robot execution

- Do not hold a navigation motion lease across heavy model initialization or
  stationary inference. In the calibrated search profile, end each navigation
  segment with acknowledged zero-command/disarm, require an image captured after
  that acknowledgement, then close its control transport before inference.
  New segments must validate the running task's runtime motion-generation token,
  fresh same-session camera and calibration. Planned segment completion is
  distinct from fault recovery: Stop, unexpected expiry/disconnect, invalid
  commands or restart revoke authority; never automatically rearm after them.
  Adapter acknowledgement does not establish measured physical stopping.

- Physical actuation must be within the user's authorized task. Default tests
  use synthetic frames and loopback transports, never a discovered live robot.
- Preserve robot-side stop/watchdog behavior and bounded movement commands.
  Inference delays, stale frames, and reconnections must not perpetuate motion.
- Keep language-model outputs behind validated task/skill contracts. Do not
  execute arbitrary model-generated code or motor commands.
- Treat vendor source limits as assumptions until verified on the actual kit.
  Test feasible movement, units, camera calibration, and pose feedback before
  claiming physical capability. AprilTags do not provide obstacle avoidance.
- Stop project-owned mock servers and background processes after tests, including
  failures. Do not stop unrelated services or remove user environments/data.
- Docker experiments must have recorded exact container identities and ownership
  labels, bounded resources, and cleanup on normal exit/SIGINT/SIGTERM. Verify
  cleanup after failures; SIGKILL cannot run a Python finally block. Remove only
  owned probe images/cache by exact identity, never use a global system/volume
  prune. Preserve selected source/evidence before deleting large download caches.
- The user authorized a custom replaceable gait for missing vendor SDK modules,
  not a substitute renderer. The optional Gazebo profile must retain actual
  vendor model/controllers, Gazebo physics/RGB and native KDL execution. See
  [its actual report](research/2026-11-03-gazebo-app/report.md): local
  directional acceptance passes; public-tunnel control FAILS on stale displayed
  evidence. Do not relax the age gate, inherit old gallery/FPS qualifications,
  claim an official Hiwonder gait or present this as hardware/RL validation.

## Research integrity and feature status

- Remember the 2026-11-02 [identity-role counterexample](review/2026-11-02-yoloe-identity-gate-case.md):
  removing the YOLOE-label veto recovered a real candidate, but DINOv2 plus
  DISK/LightGlue still falsely confirmed an unknown object with an identical
  front and different sides. Shared-surface correspondences, multiple camera
  views and gallery-image coverage do not prove matching distinguishing surfaces
  or complete identity. Preserve this failed case; do not tune on it and report
  the revised threshold as held-out success. Keep automatic-memory publication
  blocked until the agreed quality acceptance actually passes.

- **FATAL / CRITICAL / LETHAL: capability integrity is a mandatory acceptance gate.**
  Implement and demonstrate the capability as described. If the promised path
  cannot run, mark it FAIL and report the actual error and missing component.
  Passing UI/unit tests, attractive screenshots, or a proposal cannot override FAIL.
- No hardcoded answers, identities, world states, simulator truth, scripted motion,
  or operator annotations may substitute for a promised automatic capability.
  Synthetic fixtures are allowed only in explicitly labeled tests/comparisons;
  they do not establish perception, navigation, learned control, or research integration.
- No fallback for the promised capability: do not substitute mock data, heuristics,
  another backend, manual confirmation, or canned output when its required model,
  upstream implementation, checkpoint, dependency, endpoint, or input is unavailable.
  Stop that capability and expose failure; preserve independent robot stop behavior.
- A heuristic solution is allowed when declared as heuristic from the outset,
  with its scope and assumptions agreed in the task description. Do not replace
  a promised AI/model/research implementation with a heuristic or relabel one later.
  Do not silently downgrade any agreed method, including a heuristic method.
- If claiming AI/model inference, identify the actual model, weights/version,
  preprocessing, invoked entry point, input/output, and observed execution evidence.
  An unused adapter or dependency is not integrated inference. A vision model is
  not automatically a world model, and object matching is not autonomous navigation.
- If describing a feature as based on or integrated from a research repository,
  actually use that repository's relevant implementation in the supported path.
  Record upstream URL, revision, license, reused files/components, modifications,
  execution command, and evidence. A citation, reimplementation of an idea, or
  similarly named class is insufficient; label inspiration/reimplementation explicitly.
- Before reporting completion, trace real input through the claimed implementation
  to the user-visible result, distinguish model/algorithm output from human labels
  and simulator truth, and test missing-dependency/model failure. Report software,
  algorithm-quality, simulation, and physical evidence separately. Never prepare
  academic progress claims that exceed this evidence.
- Distinguish Planned, Prototype, Integrated, and Hardware verified. Update the
  feature inventory with the implementation and evidence when status changes.
- A planned API, a mock, or a scripted animation is not a delivered robot feature.
  Synthetic, replay, physics, and physical results must be labeled separately.
- Similarity and heuristic confidence scores are not calibrated probabilities.
  Support calibration and novelty claims with explicit evaluation and sources.
- Keep baselines comparable: same perception/model versions, paired scenes,
  budgets, and leakage-free evaluation splits. Count failures/interventions.
- Reuse papers, code, and checkpoints with recorded provenance. Verify actual
  code availability and input assumptions before promising an integration.
- Do not commit credentials, downloaded weights, private recordings, or complete
  camera streams. Use ignored `data/`, `recordings/`, and `runs/` directories.

## Camera transport freshness follow-up

- Status-frame IDs are notifications, not permission to retrieve an already-old
  live image after another network round trip. The supported live camera reads
  the host's latest frame at HTTP request arrival and carries its actual response
  ID/timestamp through decode and actions. Keep explicit-ID evidence reads intact.
- Host camera freshness and displayed-frame freshness are separate. Gate UI on
  the displayed evidence using host capture clocks and monotonic elapsed time;
  missing freshness configuration fails closed. The host still decides at action
  arrival; client estimates cannot guarantee the remaining network budget.
- Read the [2026-11-03 follow-up](research/2026-11-03-camera-freshness/report.md).
  Short real-Gazebo/public-tunnel Chromium cycles and a 4-second movement pass;
  this does not qualify the user's physical phone or sustained Internet control.
  Never relax the age/lease gates or replace the displayed ID with newer metadata.

The subsequent [actual-phone follow-up](research/2026-11-03-phone-followup/report.md)
still FAILS at JPEG 80 and explicitly selected JPEG 50. The separate bounded
camera-WSS design is only a proposal; do not infer phone qualification from the
older same-host browser passes or from a framework binary echo test.

The user next requested [WebRTC research before deciding](39-webrtc-research-and-decision.md).
Pinned original aiortc examples/codecs execute on CPU; they are not an integrated
camera. Its default MediaRelay buffers without a capacity and must not be copied
into a live-control profile. RTP timestamps have a random sender offset; do not
guess source identities from PTS. RTP codecs change decoded pixels, so changing
exact-display JPEG Capture to source-linked evidence requires explicit agreement.
Physical WebView metadata/ICE and TURN remain unqualified. Preserve the phone FAIL.

The [subsequent HTTP control repair](research/2026-11-03-http-control-repair/report.md)
retains actual HTTP JPEG/control paths: two bounded operator-camera reads, one
replaceable pending trigger, source-ordered response delivery and 10 Hz host
polling for the native 10 Hz Gazebo camera. Phone Observer stays at one read.
Exact JPEG IDs/Capture and age/lease gates remain intact. Touch-driven Chromium
through a public tunnel moved the real simulated body 6.9 cm and captured; the
actual-phone gate is still pending. Do not claim emulator touch is physical touch,
relax limits, repaint older source responses or transfer AI qualifications.

- Never overlap an autonomous motion probe with a user-phone control trial on
  the same backend/simulator. A free lease at the instant a probe starts does not
  establish isolation: the phone may arm later, and Stop is global. Once the user
  is asked to test, observe only until their result or explicit suspension. Keep
  multi-client/contaminated runs out of single-phone acceptance claims.
- A driver ending with `failure: null` is not a pass if mandatory arrays/statuses
  show errors or no accepted commands. Assert the actual action, command, stop,
  capture and measured-result gates and preserve incomplete/failed phases.
- Routine navigation, dialog opening, focus loss and socket teardown may
  disarm only the current connection's motion grant. Keep the operator's
  explicit robot-wide STOP independent of the caller's Drive ownership.
  Verify both behaviors with two browser views of the same robot and
  original SDK zero acknowledgement. See the
  [single-robot ownership case](78-compose-browser-acceptance.md#drive-authority-in-two-single-robot-views).
- Session revocation applies to motion grants and jobs owned or delegated by
  that authenticated session. Exercise separate and shared sessions through
  the actual browser logout. Preserve an independent operator's motion and
  confirm zero when the revoked session owns the grant.
- A worker's own valid pairing and fresh renewals cannot extend motion
  delegated by an expired operator session. Bind the grant to the delegator's
  host monotonic deadline, reject later motion admission and run the existing
  zero-acknowledgement path independently of client traffic. Test expiry
  during observed nonzero motion with an independently paired observer.
  Keep the terminal cause and forbid automatic rearm.
- Control snapshots must not reuse an older nonce while implying a new network
  budget. The current repair mints a new nonce per status, preserving the bounded
  ledger and 0.45-second expiry; never refresh the timestamp of an old token.
  Arm/drive admission follows fresh status and actual owned acknowledgement.
  The 400 ms synthetic RTT case passes; 600 ms remains rejected. These are not
  physical-phone latency measurements. UI issue #1 stays open until device gates.

## Issue 1 teleoperation evidence

- Read [the observability contract](42-teleoperation-observability.md) and
  its execution report before declaring phone control fixed. Host admission,
  command-correlated adapter ACK, measured Gazebo shift and decoded/painted source
  frames are separate stages. ACK numbers refer to host drive sequences, not the
  native relay's independent sequence counter. Never attach an old ACK to a newer
  accepted command; keep past ACKs labeled historical after Stop.
- The Gazebo ModelStates observer is read-only diagnostic evidence. It never
  supplies authority, gait feedback, readiness, navigation or perception. Missing
  motion stays unavailable. Its callback receipt has no original source header;
  a 3 mm / 1 degree diagnostic threshold and host sampling are not physical onset.
  A source frame after this event is temporal correspondence, not visual motion inference.
- Browser age estimation must include that exact HTTP response's host capture/
  send clocks, full client request duration and subsequent monotonic elapsed
  time. New status metadata cannot refresh old pixels. This bound cannot guarantee
  a later uplink deadline; retain the server's unchanged authoritative age gate.
- Two long public JPEG-80 browser runs still failed on stale frames. Explicit
  JPEG-50 browser runs passed recorded subsets; they do not qualify JPEG 80 or
  the actual phone. Keep issue #1 OPEN until the user's isolated phone acceptance
  passes. No automatic quality change, transport substitution or rearm.
- Keep telemetry bounded and outside authority: 128 intents, 1,024 ACK/client
  samples, one best-effort report in flight at 1 Hz with a 2-second deadline.
  Exports must exclude authority epochs even when embedded in command descriptions.
  Instantaneous simulator twist can oscillate while pose stays nearly fixed;
  retain raw motion and position-window evidence rather than claiming calibrated
  stopping speed. Stop ACK is not physical stopping.
- Keep prepared source and the running phone revision distinct. During a user's
  explicit keep-running trial, build frontend/tests/packages in isolated paths;
  do not overwrite served static assets or restart the backend. The current
  schema-v2 epoch/rearm/cause fixes are tested separately from the active v1
  phone pilot. Do not reinterpret v1 cross-rearm neutral timing as qualified v2 data.

## Telemetry Console integrity and lifecycle

- The later [dedicated console release](48-console-release.md) separates
  current Live from the archive. Keep its bounded metadata admission/ring,
  per-stream restart identity, independent HTTP admission and separate browser
  requests. Never use recorder readiness or an archive read as the Live gate.
  A repaired Live path does not repair failed recording or authorize retention
  changes; keep both states explicit.

- Read [the implementation contract](44-telemetry-console-implementation.md)
  and [actual app evidence](research/2026-11-05-telemetry-app/report.md).
  Use original vendored uPlot and pinned MCAP/psutil dependencies; preserve the
  author licenses and declaration-only reserved-label repair. Never relabel a
  standalone specimen, old bundle or current phone v1 as the deployed new workspace.
- Telemetry is read-only with respect to motion. Opening it disarms its
  driving connection. The visible STOP is robot-wide.
  Import/history/zoom/export/closing never replay commands, mint authority or rearm.
  No hashing, disk/network/model initialization or process enumeration under the
  runtime control lock. Preserve separate bounded collector, admission and writer.
- Live history must jump to the latest bounded page, not catch an advancing spool.
  Count view omissions separately from archive drops. Keep original frame IDs,
  retained exact JPEGs, client monotonic durations and host receipt clocks separate.
  A latest-known event image is not proof it depicts the event. Missing images,
  process collectors and first CPU samples remain explicitly unavailable.
- Archive loss/resource failure must remain visible and produce incomplete/failed
  session evidence. Keep the byte bound as well as item capacity; an item count
  alone permits excessive retained image memory. MCAP import's explicit 16 MiB
  path limit must agree with HTTP middleware; do not relax all upload routes.
- Distinguish software, native simulator, sustained recorder and actual Android
  acceptance, plus exact loaded code/bundle revisions. Same-phone off/on latency,
  touch/picker/background and physical robot gates remain unverified until run.

## Android packaging boundary

- APK 0.2.0 adds the agreed page-scoped native navigation protocol and safe UI
  preferences. Preserve exact-origin/main-frame checks, the single outstanding
  Back/deadline, generation checks and independent disarm. Restore only validated
  enum navigation context, never input/target/authority. Read document 48 for
  current deployment; older keep-v1-running notes describe historical trials.

- The implemented APK profile uses Capacitor 8.6.0 for a packaged Connection
  screen and a separate native WebView for the host-served console. Preserve
  exact-origin pairing/API/WebSocket behavior; do not broaden CORS or bypass TLS.
  The APK does not bundle Python, ROS, model workers or the full offline console.
- Use `make apk-setup`, `make apk-doctor`, `make apk`; see
  [the build and signing guide](37-android-apk.md). JDK/SDK/cache stay in ignored
  `.toolchains/`; never commit signing keys, APKs, pairing tokens or model keys.
- The [first build report](research/2026-11-03-android-apk/report.md) establishes
  assembly/signature and Java/browser tests only. Software emulator boot/install
  did not complete. Native pairing, file dialogs, lifecycle and physical-phone
  operation remain unverified; do not promote packaged code to device acceptance.
- Preserve one bounded native export, exact-origin/main-frame checks, explicit
  errors, Android-selected destinations and independent control disarm. Ordinary
  background/lock discards the console page; never restore old motion authority.
  Browser bridge fixtures and screenshots must be labeled as browser evidence.

## Simulation calibration and motion verification

- The 2026-11-16 continuation reads actual Claude session
  `6e6b1583-8af0-42ee-ade8-03fe35700f85`. The user approved A + B (SDK geometry,
  original pulse limits, backed-up camera calibration, physical measurement/fit
  preparation) and baseline commits. See [the current contract](72-simulation-calibration.md)
  and [actual execution](research/2026-11-16-claude-continuation/report.md).
  The earlier approved joystick-autogait code default is distinct from the old
  live Slow process. Do not infer deployment from a new image or source default.
  Geometry fit remains FAIL (held-out max 4.77 mm > 2.5 mm); do not apply it,
  widen its gate or replace its method without the pending user revision.
- Apply actual actuator-interface semantics, not only similar numeric bounds.
  Execute the pinned upstream pulse policy; rejection can retain the previous
  command while threshold clipping changes it. SDKs may omit unchanged writes;
  never fabricate an atomic frame or require a guessed fixed batch. Preserve
  per-actuator source times separately from current reads, and distinguish
  commanded targets from measured physical feedback. The actual failed batch
  experiment and source-age guard in the continuation are regression evidence.
- Camera calibration belongs to a particular camera/resolution/model, with
  exact source and coordinate conventions. Reusing raw K/D does not validate
  mount/exposure/noise/current hardware. Inverse distortion may require render
  overscan; validate actual rays and output pixels, not only CameraInfo labels.
  Physical parameter fits require disjoint held-out evidence and verified
  command execution/clock alignment. An optimizer result, video-only geometry,
  authored trial schedule or nominal velocity×time cannot establish sim-to-real
  fidelity or authorize replacing the live model.


- The user approved the original Slow / closer-vendor simulation revision after
  [the direction study](research/2026-11-13-sdk-direction/report.md). Normal
  Gazebo startup selected original SDK Slow at that revision; current fresh-start
  defaults follow the approved joystick work and continuation above. KDL remains
  explicit comparison only.
  Read [the alignment contract](70-vendor-simulation-alignment.md) and
  [actual deployment](research/2026-11-13-vendor-alignment/report.md).
  Validate source and selected profile/callback identity, including startup
  targets; a genuine SDK checksum does not qualify a different running profile.
  Preserve the original launch node graph and per-run adaptation/hash evidence.
  The manufacturer's documented VM workflow uses the physical Pi controller;
  QEMU components/virtual I/O are not the full original hardware ROS workflow.
- Evaluate an action's complete lifecycle in the requested coordinate frame:
  initialization, held input, release, posture return, Stop and observed settling.
  Signed goal progress and requested-versus-measured direction/distance matter;
  an unsigned displacement or positive held segment cannot qualify a gesture
  that ends behind its start. Preserve held and post-release evidence separately.
  The actual SDK Slow 20% case (held +0.312 cm, net -0.573 cm) remains FAIL.
  Never silently raise the slider minimum, switch callbacks, retune the model
  or weaken the evaluation to conceal that failure. An original source/profile
  and passing software tests do not confer full operating-envelope quality.

- The user approved the `hiwonder_sdk_qemu_v1` experimental Gazebo backend on
  2026-11-13 after native x64 source/build acquisition did not succeed. Read
  [the contract](69-vendor-sdk-gazebo-experiment.md) and
  [actual execution](research/2026-11-13-original-sdk/report.md). Execute the
  actual pinned ARM SDK, original callbacks and joint conversion; never substitute
  the KDL gait. Keep virtual actuation, original SDK target reads, measured Gazebo
  feedback and physical outcomes distinct. QEMU is not a native x64 port. Preserve
  ABI warnings, NumPy/cadence differences, failed runs and the real stepping-in-place
  FAIL. Protocol 3 deadlines must reject expired intent before SDK execution;
  reconnect/unpause must never restore held motion. Snapshot guest adapter code
  per run and never overwrite mapped dependency libraries during repeated setup.
  An explicit idle Stop must deliver another original zero callback. Preserve
  newer pending intent when discarding an old epoch's result; capture command
  and authority together. SDK process failure must lock motion while retaining
  actual camera monitoring and its original control fault.

- When physical access is time-limited, establish the smallest genuine upstream
  hardware baseline and measured physical outcome before iterating on surrounding
  app/network layers. Reaching an original callback, seeing legs move or receiving
  an ACK does not qualify locomotion. Compare the full selected pose/gait/velocity
  setup and command ownership, not only a topic name. Preserve the
  [failed hardware-window case](review/2026-11-13-physical-locomotion-validation-failure.md).

- Separate motion deadlines from monitoring/recovery patience. A transient ACK
  failure must revoke authority; recovery can confirm zero over a replacement
  connection without restarting the whole console. Never retry held motion,
  clear a fault merely because images return, or rearm automatically. Keep
  recovery single-owner, bounded, explicit and observable; a longer zero-only
  receipt budget does not authorize relaxing a nonzero-command deadline.
  Preserve the [actual Pi counterexample and recovery limits](68-physical-transport-recovery.md).
