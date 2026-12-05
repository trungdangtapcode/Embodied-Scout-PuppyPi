# Hosted CPU tracking charter

Use the supported Gazebo observation-experiments profile on a disposable
native host session. Run the actual original SAM 2.1 tiny and Cutie Base Mega
worker through the current code. Use the room scene and a box observed on the
rendered image. This case leaves locomotion disarmed throughout.

1. Start the host and pinned worker separately. Verify the actual worker
   profile and CPU device before opening Observe.
2. Choose Track target, pin a live RGB image, review the target and enter
   its source-pixel box. Observe the real SAM preview before approving it.
3. Start tracking. Measure initialization separately, then follow the stream
   from its first transition to live for a full 300 seconds. Preserve the
   first divergence and original diagnostic if the session ends early.
   Count distinct, post-handoff original model observations at 640 × 480.
   Require at least 5 outputs/s over the full live window and record the
   per-minute cadence. Measure capture-to-display age using browser paint
   events paired to the original frame and mask, with a P95 limit of one
   second. Report browser paint cadence separately from model throughput.
   A minute with no paired live paint is missing its display evidence.
4. Stop through the existing API in the diagnostic teardown. Check that the
   host, relay and worker release their dedicated deployment resources.
   If the session had a live result before terminating, verify its frame,
   image and mask identifiers in the historical view. Use Camera to return
   to the current stream.

The browser calls the existing tracking handoff diagnostic and can record
the actual viewport. The CPU case does not relax the approved v3 model or
temporality settings. Successful startup and a short live result do not
qualify the steady 5 FPS or held-out quality gates.

```bash
PUPPYPI_HANDOFF_BOX='[0.42,0.34,0.56,0.55]' PUPPYPI_HANDOFF_BOX_NORMALIZED=1 \
  bash tests/acceptance/tracking/run.sh
```

Inspect the displayed target when supplying coordinates. The normalized
option maps the observed box to the actual pinned image's dimensions.
The runner preserves that image and the exact prompt. The host starts on
loopback 18770 and the relay on 18769.

The public launcher uses the same lifetime owner as the Compose suites.
The [launcher-loss charter](../../lifecycle/README.md#native-tracking-launcher-loss)
interrupts the actual tracking deployment before inference and after an
original Cutie observation. The owner records the work result and teardown
separately in the disposable run directory.

The duration charter uses a disposable host with a 330-second maximum
session lifetime so the live window fits after initialization. It keeps the
production setting, 5 Hz offer, original models, and freshness/gap limits
intact. Browser and host clocks are on the same machine. The run writes its
gate decisions under `live_acceptance` in `browser/result.json`, including
failed and incomplete windows. Short standalone handoff diagnostics remain
available for troubleshooting.

### Tracking package boundaries

Keep the process module as the hosted worker entry point and keep the
same session rules, input cadence, model calls and evidence bytes. Run
the rebuilt Scout with its original CPU SAM/Cutie worker and Gazebo room.
Use the existing journeys to walk these boundaries through the UI:

- A missing checkpoint prevents selection. Worker loss after a real
  preview retains the diagnostic, and explicit restart permits a fresh
  preview on the current camera.
- An active model result paints with its own frame and mask. A missing
  archived PNG produces an error, and restoring its exact bytes
  allows read-only retry after Stop.
- Interrupting the camera ends a tracking session under its original
  temporal limits. Keep the last complete pair and start a fresh preview
  when the same Gazebo session resumes.
- A lost browser Stop acknowledgement reconciles against the host's
  terminal generation. A dropped Stop leaves lease expiry and explicit
  retry available.
- Landscape selection preserves the frozen image, prompt geometry and
  chosen mask through approval. Keep the delayed-review rejection.

Repeat the [managed Fleet tracking charter](../fleet/perception/tracking.md)
through Admin and the tracking Compose overlay. This also exercises the
shared SAM worker slot, process replacement and scoped teardown. Verify
the original input and mask digests and the teardown receipt. The
separate sustained 5 FPS gate still applies.

### Measure the hosted worker before changing model or sampling

Use the current default CPU profile, then the existing explicit FP32 storage
layout under the same Gazebo scene and source contract. Keep the approved SAM
anchor, original model weights, 5 Hz offer rate, 600 ms source-gap limit and
one-second result and display bounds. Record the frame identity from capture
through SQLite admission, committed claim, model execution and browser paint.
Report phase sample counts, median and P95. The admission timestamp is the
writer's in-transaction stamp. Admission to claim includes commit and worker
wait. Record total process CPU spent during the model call separately from
elapsed wall time. This does not isolate kernel scheduler delay or a specific
thread. The experiment does not change the deployed model or scheduler.

The report retains any terminal `TRACKING_RESULT_STALE` observation as
historical evidence. It counts that model call in the attempt timings and
excludes it from the fresh live cadence, including an overrun discovered
after commit. Repeat this accounting against the retained native stale-result
run as well as the new hosted runs. Preserve its worker output, matching paint
and original fault stage.

### Browser read cadence

Compare the default browser against a revised browser using the same hosted
duration charter and explicit CPU settings. In the report, join each credited
paint to the worker's original published frame and mask. Report publication
intervals, unpainted results, publication-to-paint delay, and capture-to-paint
age. Inspect the retained historical pair and return to Camera after failure.
Also exercise leaving Observe, losing the camera, and approving a new target.
The camera-gap journey first stalls the browser's status request through
Playwright while the real host remains healthy. Expect an operator-visible
timeout and recovery on the same page when network requests resume.
The live poll owns one request cycle at a time. Skip busy ticks, cancel the
previous cycle on view teardown or a cadence change, and expire it after
2.5 seconds. Retain one pending presentation pair. Leave tracker scheduling,
model settings and the duration charter's acceptance thresholds intact.

Before attributing a frame failure to inference, the
[source-clock charter](source-clock.md) exercises the actual Scout
camera admission path with original Gazebo frames.

### Stop acknowledgement loss

Start from a real SAM preview and wait for a published Cutie observation.
Forward Stop to Scout and withhold its actual response in Chromium.
Record the server's generation change and observe the operator screen
before the held response is released. The paired display must stop
painting, status must reconcile within the request deadline and next
poll, and release of the old response must preserve the terminal state.

On a new SAM preview, drop a Stop request before it reaches Scout.
Verify that the browser reports the uncertainty and continues reading
without renewing the session lease. Observe that the preview reaches its
original anchor expiry with its lease unchanged in the disposable database
and that the UI reaches the terminal state. Visit Camera and return to
Tracking while the Stop is uncertain. The owner must still read without
renewing the lease. Repeat the
dropped request with a fresh preview, then retry Stop explicitly and
verify one generation increment. Leave the robot disarmed throughout.

```bash
PUPPYPI_HANDOFF_BOX='[0.42,0.34,0.56,0.55]' PUPPYPI_HANDOFF_BOX_NORMALIZED=1 \
  python3 tests/acceptance/matrix.py --suite native tracking-stop-ack
```

### Retry the same saved tracking evidence

Run the original SAM/Cutie worker with Gazebo motion disarmed. After an
actual painted result, interrupt subsequent image requests in Chromium
while the host keeps its real model output. The displayed pair must retain
its frame ID and both digests, and Stop must still close the session.

Move only the stopped session's final image in the disposable archive
and reenter Tracking from Camera. Observe the genuine host rejection of
the missing source. Restore the exact PNG, retry the historical pair
on the same screen, and compare the decoded image and mask references
with the stopped session. Retry must neither advance the model nor
reopen the stopped generation.

```bash
PUPPYPI_HANDOFF_BOX='[0.42,0.34,0.56,0.55]' PUPPYPI_HANDOFF_BOX_NORMALIZED=1 \
  python3 tests/acceptance/matrix.py --suite native tracking-evidence-retry
```

## CPU thread placement diagnostic

Before testing a new host setting, replay the exact ordered Cutie inputs
and approved SAM mask from a retained native recording and a retained
Fleet recording. The diagnostic checks frame/session identity and the
original image/mask digests, runs the pinned FP32 adapter, and compares
each candidate mask pixel to the recorded output on that frame. Reset
model state between repeats and keep the selected sample sequence fixed.

Compare the deployed eight-thread setting to other thread counts on one
physical socket, then repeat the baseline to detect host load drift. Run
one candidate at a time. Record initialization and post-seed times
separately. Compare steady step times against the 200 ms budget for 5 FPS.
An offline step under the budget is eligibility for a hosted check only.
The hosted duration, temporal limits and mask-quality gates still apply.

### Hosted CPU thread comparison

Run the original duration charter with eight worker threads, then with
sixteen threads on the same list of physical cores from one socket. Repeat
the eight-thread case to check for shared-host drift. Apply affinity to the
model worker only. Keep the configured handoff, checkpoints, FP32 layout,
offer rate, browser, Gazebo source and acceptance thresholds fixed. Leave
the robot disarmed. Record the actual worker affinity and Torch thread count
from model provenance, along with the source gaps, inference and publication
timings, and actual image/mask paints. A short live result or faster model
steps leave the full duration criteria open.

For example, on a host where CPUs 16–31 are physical cores on socket 1:

```bash
PUPPYPI_TRACKING_THREADS=8 PUPPYPI_TRACKING_WORKER_CPUS=16-31 \
  PUPPYPI_HANDOFF_BOX='[0.42,0.34,0.56,0.55]' PUPPYPI_HANDOFF_BOX_NORMALIZED=1 \
  bash tests/acceptance/tracking/run.sh
```

Repeat with `PUPPYPI_TRACKING_THREADS=16` and then `8`. Scout and its worker
use the same thread setting in the saved execution profile. The affinity
selector is specific to this local acceptance launcher.

```bash
PYTHONPATH=. CUDA_VISIBLE_DEVICES=-1 taskset -c 0-15 \
  .venv-tracking/bin/python tests/acceptance/tracking/cpu_profile.py \
  --threads 8 --repeats 4 \
  --native-run runs/acceptance-tracking-bPsJErey \
  --fleet-run runs/acceptance-fleet-B8zdXA26
```

Choose the CPU list from the host's physical core topology. The
diagnostic prints the measured affinity and per-frame results as JSON.

### OpenMP task binding on retained Scout inputs

Use the same physical core list, original FP32 weights and existing
channels-last plus interleaved storage layout for all conditions.
Replay the latest default CPU Scout recording and a retained Fleet
recording in their original input order, using their approved SAM
seeds. Run an unbound baseline, explicit OpenMP task binding, binding
with passive waits, then the unbound baseline again. Record per-task
affinity from the kernel, step times and context switches by frame.
Check every model output against its archived mask before considering
any candidate for a hosted duration run.

An offline comparison costing over 200 ms per output leaves the 5 FPS
gate open. Keep the production model and settings while assessing a
candidate. The hosted diagnostic must verify the CPU union of the worker
threads against the simulator CPUs. The OpenMP parent thread's affinity
alone can exclude CPUs used elsewhere in its process.

For a qualified offline candidate, compare the same hosted case with
`PUPPYPI_TRACKING_WORKER_OMP_BINDING=close` and with that selector
unset. Use one CPU socket for Scout, Chromium, Gazebo and the SDK,
and the other socket's physical cores for the worker. For this host:

```bash
PUPPYPI_TRACKING_WORKER_OMP_BINDING=close \
PUPPYPI_TRACKING_THREADS=16 PUPPYPI_TRACKING_WORKER_CPUS=16-31 \
PUPPYPI_TRACKING_SIMULATOR_CPUS=0-15 PUPPYPI_TRACKING_CPU_LAYOUT=channels_last_interleaved \
PUPPYPI_HANDOFF_BOX='[0.42,0.34,0.56,0.55]' PUPPYPI_HANDOFF_BOX_NORMALIZED=1 \
  taskset -c 0-15 python3 tests/acceptance/matrix.py --suite native tracking-duration
```

Record the complete live window or the first failure. A candidate that
reduces the median step time still has to meet the observed throughput,
display age and source-gap criteria.

[GNU OpenMP binding](https://gcc.gnu.org/onlinedocs/libgomp/OMP_005fPROC_005fBIND.html)
[GNU OpenMP waiting](https://gcc.gnu.org/onlinedocs/libgomp/OMP_005fWAIT_005fPOLICY.html)

### OpenMP spin count on retained hosted frames

Keep the Close binding, 16 physical cores, original FP32 eager worker
and combined storage layout. Replay the first 48 saved observations of
the completed hosted window as a contiguous prefix starting at the
approved seed. Pair it with the retained Fleet clip. Compare the unset
spin count before and after explicit one-million and ten-million spin
counts. Each candidate uses its own process with the wait policy
unset. Preserve original source hashes and compare all output pixels.
Report step timing tails and process context switches. Choose a hosted
repeat only if the offline result supports it. Keep the 300-second and
5 FPS gates, the live source contract and the deployment defaults.
For the hosted candidate, append the measured integer using
`PUPPYPI_TRACKING_WORKER_OMP_SPINCOUNT` in the Close binding command above.
[GNU OpenMP spin count](https://gcc.gnu.org/onlinedocs/libgomp/GOMP_005fSPINCOUNT.html)

### Binary mask geometry and evidence cost

Use the exact archived original Cutie PNGs from the five-minute run.
Verify file hashes and binary pixels, then compare the mask validation
and half-open bounding rectangles before and after replacing array
membership and coordinate materialization. Include empty masks and odd
raster sizes in the regression checks. Keep model calls, temporal
admission, PNG serialization and archive hashing identical.

Run the native 300-second charter with the same Close binding and
16-core worker as the prior hosted reference. Compare CPU inference
and the time from inference completion to the precommit publication
stamp separately. Confirm that actual browser pairs reference stored PNGs
whose SHA-256 is correct and whose reported extent matches the original
mask, including cutoffs and missing displays.

### Camera admissions inside the live measurement window

Run the 300-second browser charter with the existing 5 Hz profile and the
same CPU placement as the Close-binding run. Keep the exact Cutie and SAM
paths, drop policy, thresholds and timed window. The Chromium runner and
Scout share the host clock. Save the start and completion time of each
status read and its same-generation admission counter.

Bracket each boundary with real status reads whose entire request interval
lies before or after it. A request crossing a boundary does not locate
the counter exactly at that boundary. Report the lower and upper count
of distinct source admissions separately from model outputs, skipped
frames and paints. Keep the existing acceptance verdict and report
missing bounds on older or interrupted runs.

### FP32 convolution memory layout

On the same core list and with the same thread count, run the recorded
input diagnostic before and after a process whose Conv2d weights use
PyTorch's channels-last memory format. The experimental option is
`--conv2d-layout channels_last`. Keep all tensor values, input frames,
mask seeds, original model calls and FP32 dtype fixed. Report how many
weight strides changed, the per-frame mask differences and steady model
step times. If service time still exceeds 200 ms or timing drifts between
baselines, preserve that result. The experiment operates outside the host
and qualification requires the separate 300-second run.

### Measured frame-gap diagnosis

Before and after exposing the scheduler diagnostic, run the same native
Gazebo charter with the original model and unchanged profile. On a gap
failure, compare the scheduler's measured interval and configured limit
in storage, the authenticated session response and the operator-visible
alert. Check that the browser retains a valid historical image/mask
pair and returns to the separate live Camera workspace. Record the
duration/throughput result independently of the diagnostic result.

Repeat the separate profile 2 authored-camera diagnostic with a nine-second
observation window and a three-second operator pause before approving the
real SAM mask. Record scheduler phase, stale results and actual browser
paint events. If no fresh live image/mask pair paints, the diagnostic must
exit with a failure even when the worker remains in bootstrap for the whole
window. Use `PUPPYPI_FRESHNESS_APPROVAL_DELAY_S=3` with the existing
`latest-overload` benchmark and preserve the actual shorter failure, if any.

Export the run through the freshness report command from the
[original experiment](../../../docs/research/2026-11-02-tracking-freshness/report.md#reproduction-and-software-verification).
Exercise one retained historical input with live observations and one
current input with none. The export must carry the recorded duration,
actual phase counts and an explicit list of unavailable run artifacts.
Only render a mask when an original model observation exists.

### CPU operator attribution on saved Scout frames

Use the pinned FP32 Cutie worker, the same physical core list and eight
Torch threads. Replay a retained native Scout clip and a retained Fleet
clip in source order, starting with the original approved SAM seed. Obtain
uninstrumented per-frame timings separately. Replay each clip again with
the PyTorch CPU profiler around the original model calls. Record image
encoding, key projection, memory read, mask prediction, and memory update
against the parent frame interval. Rank ATen operators by exclusive time
to avoid counting the same nested convolution more than once. Count the
live frames and mask differences independently for each clip and layout.

Run the two existing FP32 memory layouts as separate processes and retain
the raw profiler traces. The original checkpoints, masks, image dimensions,
capture order, and model calls remain fixed. Timing captured by the profiler
includes its instrumentation overhead and is useful for attribution.
The uninstrumented replay is the timing comparison. Neither is a hosted
sustained-throughput result.

```bash
PYTHONPATH=. CUDA_VISIBLE_DEVICES=-1 taskset -c 16-31 \
  .venv-tracking/bin/python tests/acceptance/tracking/cpu_profile.py \
  --threads 8 --repeats 2 --conv2d-layout recorded \
  --operator-profile-dir runs/tracking-operator-profile/recorded \
  --native-run runs/acceptance-tracking-BqE4lI9G \
  --fleet-run runs/acceptance-fleet-B8zdXA26
```

Repeat with `--conv2d-layout channels_last` and a separate trace directory.
If the original output conversion is a material cost, also try
`--mask-input-layout interleaved`. It copies the original probabilities
with adjacent classes and restores the original logical axes before
calling Cutie's original `output_prob_to_mask`. Include the copy in the
timing, compare every output mask to the archive, and test with each
convolution layout independently. Treat these two replay switches as
diagnostic settings.

### Original pixel-encoder graph comparison

Replay the native and Fleet clips with eight Torch threads on physical
cores of one socket. Keep the combined FP32 storage layout fixed and
compare eager, TorchScript freeze, and TorchScript inference optimization.
Capture the normalized encoder input from each clip's real approved seed
as it enters the original PixelEncoder. Trace the pinned module using those
captured inputs, and compare shape, dtype and numerical difference for all
three feature maps. The rest of Cutie still executes through the original
processor. Replay every archived input in order and check all mask pixels.

Start each variant in its own process. Measure graph preparation separately
and retain the graph, feature differences, frame measurements and mask
results. Repeat the eager run after the candidates to measure host drift.
A graph that changes masks or exceeds the model's timing budget does not
qualify as a deployed replacement. The full hosted acceptance remains a
separate result.

For the hosted candidate, set `PUPPYPI_TRACKING_CPU_ENCODER=jit_frozen`
alongside the combined FP32 storage layout and run the unchanged duration
charter. The original encoder is traced and warmed during worker startup
with a 640 × 480 shape fixture. This fixture supplies no tracking evidence;
the worker still seeds the original processor from the operator-approved
SAM mask and exact camera source. Record preparation duration, the worker
execution profile, and held provenance. Run the acceptance at the existing
camera size and retain the original timing and freshness gates.
Replay its exact archived sequence through the eager encoder afterward.
Retain each differing mask with its frame and archive hashes using
`--mask-differences-dir`; the native archive remains the comparison source.

### Hosted FP32 storage-layout candidate

If the combined replay preserves the archived masks and executes steps
within the 200 ms budget, repeat the original duration charter with
`PUPPYPI_TRACKING_CPU_LAYOUT=channels_last_interleaved`. Keep the same
eight-thread affinity and observed target. The CPU worker applies PyTorch's
Conv2d weight-memory-format API and passes a logically identical probability
tensor to the original Cutie mask conversion. Verify the setting in the
stored profile and the actual worker provenance. Preserve the 300-second,
5 FPS, paired paint age, and source-gap gates, including failures. The
experimental layout does not change the deployment default.

### Hosted CPU placement comparison

Run the original duration charter on the shared host with the combined FP32
layout and eight identical worker threads. Keep the app and browser on one
physical socket in both runs, and the worker on physical cores of the other
socket. Compare normal placement with a run where the test harness uses
Linux process affinity to restrict the owned Gazebo and Hiwonder SDK tasks
to the app socket after Chromium shows the rendered camera, before target
selection. Verify all current task masks before and after tracking. Leave their CPU
quotas, render threads, tracking configuration and acceptance gates identical.
Leave motion disarmed and apply placement to the disposable test only.

Record each container's configured CPU list, kernel-allowed CPU list and
cgroup CPU counters before and after the browser run. Confirm that the
restricted run has no allowed logical CPU overlap with the tracking worker.
Compare model-step service time, paired display age, terminal source-gap
evidence and complete duration. Record shared-host activity as a limitation
on attribution. A placement constraint does not reserve those cores.

For the two-socket topology on the test host, run the control with
`PUPPYPI_TRACKING_SIMULATOR_CPUS` unset, then repeat with `0-15`:

```bash
PUPPYPI_TRACKING_CAPTURE_CPU=1 PUPPYPI_TRACKING_WORKER_CPUS=16-31 \
  PUPPYPI_TRACKING_THREADS=8 PUPPYPI_TRACKING_CPU_LAYOUT=channels_last_interleaved \
  PUPPYPI_HANDOFF_BOX='[0.42,0.34,0.56,0.55]' PUPPYPI_HANDOFF_BOX_NORMALIZED=1 \
  taskset -c 0-15 bash tests/acceptance/tracking/run.sh
```

## Raw source supply during the hosted duration walk

Run the same native Tracking duration journey with the supported CPU model
profile. Attach the existing read-only Gazebo clock subscriber to the private
simulator before the browser approves a target. Record raw publisher sequence
and capture time, and the read-only subscriber's receipt time. Keep the
actual source resolution, camera, worker, input cadence and duration gates.

Join credited Tracking observations to the native source sequence and
capture time while preserving the original 300-second browser window. Report
missing sequences and observer coverage before interpreting gaps. Compare the
observed callback receipts against a retrospective 200 ms slot grid at
multiple phases. This analysis measures the native source's supply to the
observer. It leaves JPEG transfer, mailbox admission, inference and pairing to
their actual product evidence. Keep the read-only observer trial separate
from the canonical matrix receipt.

## Fixed-slot admission comparison

Run `tests/acceptance/matrix.py --suite native tracking-duration` once with
`PUPPYPI_TRACKING_ADMISSION_SCHEDULE=minimum_interval` and once with
`PUPPYPI_TRACKING_ADMISSION_SCHEDULE=fixed_slots`. Keep the camera, operators,
model weights, CPU placement, storage configuration and acceptance gates the
same. The second configuration requires profile 3 and is opt-in. Its 5 Hz
configuration remains the control for the 6 Hz experiment.

The feed consumes at most one newest pending capture at each monotonic
200 ms boundary. An empty slot passes without a write. After a slow write,
the feed waits for the next future boundary. The camera mailbox still holds
one pending capture, and the model inbox still holds one replaceable pending
input alongside the active call. The recorded profile identifies the selected
schedule. The original source identity, gap, freshness and Stop rules apply
to both configurations.

Report admitted frames, skipped admissions, credited results and exact
browser-painted pairs over the full 300 seconds. Compare inference service
time with the 200 ms per-output budget. The browser's original 5 FPS gate
still applies.

### 6 Hz admission with the 5 FPS throughput gate

Repeat the native duration journey with
`PUPPYPI_TRACKING_ADMISSION_SCHEDULE=fixed_slots` and
`PUPPYPI_TRACKING_OFFER_HZ=6`. Compare against fixed slots at 5 Hz under the
same worker and simulator CPU placement. This changes the camera admission
interval to approximately 167 ms. The original model, 600 ms source-gap
limit, 1,000 ms result-age and display-age limits, 300-second window and
5 FPS result requirement still apply. Report source-to-mask pairs,
capture-to-display P95, skipped admissions, pending depth, displayed-pair
cadence and recorded model CPU time. The experiment measures this simulated
workflow and leaves independent tracking quality and phone testing open.

## SQLite contention during a hosted tracking session

Run the unchanged duration journey on a disposable native host with the real
Gazebo camera and CPU SAM/Cutie worker. Run the comparison with
`PUPPYPI_EVIDENCE_WAL=0`, then independently with `PUPPYPI_EVIDENCE_WAL=1`.
Verify the active database journal mode and wait for a fresh result in
Chromium before opening a second connection to the private run database.

1. Hold a read transaction for 350 ms. Record the observation sequence
   from that snapshot and from a fresh reader before releasing the lock.
   In rollback mode, preserve the actual outcome from the live writer. In
   WAL mode, verify whether the fresh reader can see a committed result
   while the original reader still sees its starting sequence.
2. On the WAL run, reserve the write lock with `BEGIN IMMEDIATE` for
   350 ms without changing any data, then roll back. Look for the bounded
   storage fault, its recorded origin and the function where SQLite raised.
3. In the browser, confirm the terminal error, pair the historical mask
   with its original source image and return to the live camera. Check
   named processes, listeners and owned runtime teardown.

Keep the injected cases outside the duration matrix. The read transaction
can establish a rollback/WAL difference on the hosted path. The write
reservation tests diagnostic and recovery behavior. Either result leaves
the natural cause of an earlier lock incident and sustained 5 FPS to be
verified separately.

## Missing checkpoint and worker removal

Run the same host and original worker without a checkpoint at startup, then
restore the prepared checkpoint directory. Keep the same browser tab and
use only stationary observation.

1. Open Track target before starting a worker. Record unavailable status,
   confirm the action is disabled and observe current camera frames.
2. Start a worker pointed at an empty directory owned by this run. Save its
   real startup failure, verify the diagnostic names the missing checkpoint
   and observe that no session is created. Leave installed assets untouched.
3. Start the original CPU worker with its prepared source and weights.
   Pin the currently displayed image, enter the inspected box and wait for
   a real SAM preview. Stop the owned worker with SIGKILL while the preview
   is awaiting confirmation. Observe the failed session and the loss of
   permission to start inference. Check the independent live camera.
4. Start the original worker explicitly. Verify the first session stays
   failed. Use **New target** to reopen the current camera, then pin a fresh
   frame and produce a new SAM preview before using
   **Stop tracking**. Close only the resources owned by the run.

```bash
PUPPYPI_HANDOFF_BOX='[0.42,0.34,0.56,0.55]' PUPPYPI_HANDOFF_BOX_NORMALIZED=1 \
  bash tests/acceptance/tracking/run.sh availability
```

## Camera interruption while tracking

Start the same authored room in a dedicated Gazebo SDK session and open
Scout in landscape Chromium. Pair, preview a target with the original SAM
worker, and approve it. Capture the first actual live Cutie observation
before interrupting the one `gzserver` process belonging to this run.
While the simulator is suspended, leave the app and worker running. Check
that the worker stops when it runs out of timely sources. If an in-flight
model result already crosses the result-age limit, that guard can stop
the session first. Verify the reason and measured interval against the
worker record and keep the image and mask marked as historical.
Reopen target selection during the interruption and check
that pinning is unavailable and the image is labelled as waiting for a
fresh frame. Confirm the alert, New target and Select target are fully
visible at 900 × 420 without scrolling the task rail. Resume the
simulator, verify fresh captures
and an explicitly selected new anchor, then stop that preview via its
normal button. Preserve any earlier organic gap separately from the
injected interruption. Keep the motion controls disarmed throughout.

```bash
PUPPYPI_HANDOFF_BOX='[0.42,0.34,0.56,0.55]' PUPPYPI_HANDOFF_BOX_NORMALIZED=1 \
  bash tests/acceptance/tracking/run.sh camera-gap
```

## Landscape selection and approval

Start the same isolated Gazebo host and original CPU worker. In a
touch-enabled Chromium viewport, lock the motion controls and pin the
currently displayed camera frame. Draw the inspected target box by
touch on the frozen image and request a real SAM preview. Confirm the
requested source-coordinate box, the saved frame ID and model mask.
Start with a new capture for each viewport so reviewing another viewport
does not consume the same frozen frame's initial gap budget.

Check that the source stays fully in view at fitted zoom and that
**Preview model mask**, the candidate choices, and **Track this object**
are reachable at 667 × 375 and 900 × 420 before attempting to scroll.
Choose a different candidate and verify that its exact index and mask
reach the supported approval entry point. Inspect Cutie's initialization
record on that same source and stop via the application controls.
Repeat with a third frame and keep reviewing while the live source
advances past the existing initial gap. Verify that the accepted start
ends with the measured handoff fault and the visible New target action.
Record gate failures, viewport captures and generated evidence by run.
The scenario verifies selection, initialization and expiry of an
experimental handoff. The sustained tracking gate is measured separately.

```bash
PUPPYPI_HANDOFF_BOX='[0.42,0.34,0.56,0.55]' PUPPYPI_HANDOFF_BOX_NORMALIZED=1 \
  bash tests/acceptance/tracking/run.sh landscape-preview
```
