# Hosted observation checks after the package move

Date: 2026-12-03, Asia/Tokyo.

The source map groups live tracking and the durable inference workers in
their own packages. The move preserves the existing model adapters, storage
schemas, worker queues and temporal settings. The [project structure](project-structure.md)
records the current entry points.

## Fleet Admin tracking lifecycle

The optional [tracking overlay](../deployment/README.md#interactive-tracking)
and [Fleet charter](../tests/acceptance/fleet/perception/tracking.md) exercise the
original stationary CPU SAM/Cutie profile. The host worker and Scout match
the tracking profile before accepting requests. The existing private
supervisor owns one CPU model slot shared with Camera registration. While
tracking is off, Scout still serves the live camera and no frames enter
the managed tracking feed until an operator pins a target.

The initial workflow at `runs/acceptance-fleet-9df3N7Qe/` reached the
off state and launched the actual worker, which logged readiness. The
runner tried to dispose a Playwright browser response as if it were an
API-request response. That runner stopped before the preview checkpoint.

The next run `runs/acceptance-fleet-XFMrnepH/` verified the shared-slot
rejection and Bravo's explicit stop. It then expected a camera onboarding
label on Alpha after the app had correctly retained the Track workspace.
The browser walk now accepts either entry and checks the actual workspace.

Run `runs/acceptance-fleet-GUBGcPCs/` passed the lifecycle. Bravo's real
SAM preview became `interrupted` with `TRACKING_WORKER_STOPPED` when the
operator used Admin Stop. Before that, Alpha's attempt to start registration
received HTTP 409. On Alpha, killed tracking became terminal
`TRACKING_WORKER_UNAVAILABLE`, and Admin exposed `TRACKING_WORKER_EXITED`.
An explicit fresh target after Admin Start produced both an original
Cutie initialization and a tracked observation. Their model steps took
318 and 329 ms, respectively. Admin Stop closed the last frame queue with
zero pending frames. Bravo's camera continued advancing and both robots
remained disarmed.
The build identity is in `deployment.txt`. The screenshot in this run shows
the initialization paint, while the tracked result is present in the API
and on disk. Neither observation qualifies sustained 5 FPS.

The same supervisor implementation passed the registration charter at
`runs/acceptance-fleet-lX1i57hX/`. It recovered the same refinement from
original logits after an actual SAM child crash, then released the worker
and its children when the shared supervisor was killed. The packaged
container fingerprint and service teardown are retained with that run.

The final repeat `runs/acceptance-fleet-G9z0R4YW/` exited zero. The browser
paint event for Alpha frame 614 contained the same frame ID, JPEG hash and
mask hash as the stored post-initialization Cutie observation. That model
step took 357 ms. The elapsed time between the recorded frame timestamp and
the browser paint event was 834 ms on the same machine. The sample is a
single hosted observation. The screenshot `tracking-alpha-outcome.png`
shows the paired result. After Alpha Stop, both cameras advanced. A
separate SIGKILL of this run's host model supervisor ended its idle
Bravo worker. Admin reported supervisor unavailability and Bravo
continued advancing in the same camera session. The cleanup log checks
the scoped containers, management sockets, network and app tag.

### Start during model supervisor replacement

The [Fleet tracking charter](../tests/acceptance/fleet/perception/tracking.md)
keeps the real Bravo tracking process suspended after sending SIGKILL
to its owning model supervisor. Both Gazebo sources keep advancing.
The test starts the supervisor again and attempts to start Alpha's
worker through the same Admin tab while Bravo still occupies the CPU
slot. It then resumes Bravo, waits for exit, and retries from Admin.

The baseline `runs/acceptance-fleet-RK5qxW91/tracking-results.json`
records HTTP 200 and a new Alpha PID while Bravo's previous PID was
suspended. The run failed at admission. Alpha later reported Ready
during teardown after the test resumed Bravo. This establishes a
premature process launch, with exclusive inference still guarded by
the lock the worker attempted to acquire at startup.

The replacement path acquires the same kernel lock before spawning the
local model worker and passes the locked descriptor to that child.
Closing the supervisor's descriptor leaves the child's copy locked.
Independent supervisors must therefore agree with the same host slot
even when their in-memory worker registries differ.
[Linux flock semantics](https://man7.org/linux/man-pages/man2/flock.2.html)
[Python subprocess descriptor inheritance](https://docs.python.org/3.12/library/subprocess.html#subprocess.Popen)

The rebuilt Fleet run `runs/acceptance-fleet-Z17NRcCj/` passed the
same attempt. Admin received HTTP 409, kept Alpha without a worker PID,
and showed why Start was refused. After Bravo exited, the same Admin tab
started Alpha under the replacement supervisor. The operator used the
existing Alpha camera session to obtain a fresh SAM preview, then Admin
Stop interrupted it and released its worker. Bravo kept its existing
camera session. The report and screenshots record the exact process and
source IDs. Teardown verified that the two worker PIDs and replacement
supervisor exited, with the Fleet network, containers and listeners gone.

A second hosted browser run, `runs/acceptance-vision-admin-Pn5VWfNL/`,
verified the same shared launch code on the calibrated host. Admin
stopped original Object comparison during inference, ran Station Search,
and restarted comparison. The charter also covered operator Cancel,
worker loss and host termination. Its final original model job was
interrupted in SQLite and both listeners closed.

### Transfer between tracking and camera registration

The extended [Fleet tracking charter](../tests/acceptance/fleet/perception/tracking.md)
tests one managed CPU slot across two robot stores and two actual model
workers. The first run at `runs/acceptance-fleet-vJPlRMpJ/` exited zero.
Bravo Tracking blocked Alpha Camera registration while Bravo owned the
slot. After Admin stopped Bravo, the interrupted tracking session
retained its terminal generation with an empty queue. Admin then
started Alpha's original SAM registration process, and Alpha blocked
Bravo's new Tracking request with HTTP 409.

The operator froze Alpha frame 497, selected the blue block and got a
source-bound SAM result. The candidate PNG retrieved through Scout
matched the job's SHA-256. Discarding the draft allowed Admin to stop
registration. The worker and both recorded children exited. The same
Alpha store then started Tracking, and an explicit fresh target after
the process-loss exercise produced a matched original Cutie paint at
frame 700. The run preserves the model processes, rejection, draft and
session evidence in `tracking-results.json`, plus the registration
screenshot and teardown log.

The rendered-mask repeat at `runs/acceptance-fleet-8NmPtZoH/` read the
active overlay's PNG URL from the Alpha registration editor. The
result's frozen image SHA matched the canonical source, the editor's
mask URL matched a candidate in that exact SAM job, and the retrieved
bytes matched the candidate SHA. After another full worker shutdown,
Alpha again ran Cutie from a fresh target and the browser painted
tracking frame 694. The repeat exited zero after the supervisor-loss
exercise and scoped teardown.

The separate registration regression at
`runs/acceptance-fleet-MoGkcl7g/` also exited zero. It exercised
pause and transfer, saved source/mask/crop integrity, a live SAM child
failure, a Telemetry archive restart while registration was faulted,
and explicit recovery of SAM on the original frozen source. Its eight
stages and scoped teardown are recorded alongside the browser images.

### Worker status when the model supervisor is unreachable

The [tracking charter](../tests/acceptance/fleet/perception/tracking.md)
keeps the old Bravo process suspended during an actual supervisor
SIGKILL. In the baseline at `runs/acceptance-fleet-91d56dbc775a/`,
Admin showed **Off / Disabled** while that PID still existed in state
`T`. The assertion failed before replacement, the old child exited
and the launcher removed the stale socket while classifying teardown
as failed.

The Inventory API now represents an unavailable worker supervisor as an
unconfirmed runtime and configuration. The dashboard shows **Unknown**
with the reason visible in the collapsed row and offers no worker
action for that row. Camera and Telemetry have independent paths.
The launcher records the test supervisor's exit status and uses that
run's ownership lock to reclaim the socket after the tested SIGKILL.
A browser failure keeps its own nonzero result.

The hosted repeat at `runs/acceptance-fleet-44e8cc4a1109/` passed.
The browser showed **Unknown** while Bravo's PID remained suspended.
Both Gazebo cameras advanced and the Telemetry action stayed available.
The replacement supervisor rejected Alpha Start with HTTP 409 while
Bravo retained the CPU slot. After Bravo exited, the operator used a
new original SAM preview on Alpha and stopped the replacement worker.
The launcher reported zero for the browser journey and teardown.

The intentional interruption at `runs/acceptance-fleet-a1632cd550c1/`
stopped after proving the collapsed-row status, before starting the
replacement. It retained browser exit 1 and recorded teardown exit 0.
The suspended child exited, the scoped socket was reclaimed and both
test listeners closed. No containers or networks from that run remained.

## Drive, tracking and recording on the same Fleet

The [concurrent workload charter](../tests/acceptance/fleet/perception/workload-isolation.md)
opens separate Chromium operator contexts against one built Fleet and a
separate Admin origin. It uses three original Hiwonder SDK/Gazebo pairs,
the opt-in Torch CPU worker and the normal MCAP recorder. The checks
trace Alpha's displacement and new SDK stop acknowledgement, Bravo's
source-bound model result and worker exit, and Charlie's committed JPEGs.

The first run, `runs/acceptance-fleet-Ef4EYnR1/`, accepted a real Bravo
SAM preview request while Alpha had a nonzero command. The browser
released the gesture immediately after the request, and measured
forward displacement was 0.08 cm. The run failed the 0.5 cm threshold.
The revised gesture waits for fresh Gazebo pose and original SDK
motion evidence before submitting the concurrent action, with a
2.2-second release limit and a subsequent explicit STOP.

The repeat at `runs/acceptance-fleet-Eu0VlKWj/` exited zero. Across
three gestures Alpha's fresh Gazebo pose first showed 1.16 cm, 3.56 cm
and 0.60 cm of forward travel. Each gesture ended with a new original
SDK zero acknowledgement. The Bravo SAM preview request overlapped the
first gesture. The second overlapped Cutie initialization and a tracked
result on Bravo frame 383. The original CPU steps took 317 ms and 375 ms,
respectively. Chromium painted the tracked JPEG and mask with frame ID
and hashes matching the persisted Cutie observation.

The third gesture sent the Admin Stop while Alpha still had a nonzero
command. Bravo ended with `TRACKING_WORKER_STOPPED`, a closed stream and
zero pending jobs. All three cameras advanced without changing session
IDs, and Bravo and Charlie's SDK command counts stayed unchanged.
Charlie's same archive advanced from frame 84 to 190. The JPEG retrieved
through Scout matched its archived SHA-256. The run retains
`workload-isolation.json`, screenshots of tracking and Admin, deployment
fingerprints, and teardown logs. Its containers, network, image tags,
management sockets and both test ports were removed.

The stricter paint and worker-ownership repeat at
`runs/acceptance-fleet-FpM2CDn5/` matched Bravo frame 404 during Alpha
Drive and verified Charlie's archive and worker exit. The Bravo event
database records a 687 ms newest-source gap against the configured
600 ms limit. Tracking failed about 15 ms before Admin submitted Stop.
The runner exited zero because its terminal check accepted an earlier
failure. That attempt **failed** the specific Admin interruption gate.
The charter now requires `TRACKING_WORKER_STOPPED` after collecting
peer-isolation and worker-exit evidence. The model schedule and gap
limit are unchanged.

Bravo processed four samples in each run. The last valid live sample
in the failing repeat took 391 ms in Cutie. The gap check then compared
admission sequence 22 to the previously processed sequence 19. The
live pending depth peaked at one, and the camera advanced in the same
session. These observations locate the failure at live temporal
selection. Scheduling jitter, frame ingress and model service time
still need separate attribution before changing the profile.

The final strict run at `runs/acceptance-fleet-UUoosjue/` exited 1 on the
Admin interruption gate. Its earlier steps verified Bravo frame 401
during measured Alpha Drive and Charlie's archive advancing from frame
81 to 222. Bravo hit a 607 ms source gap about 557 ms before the Admin
request, reproducing the same failure. All test containers, the private
network, image tags, sockets and test ports were removed.

This scope covers one short overlap of the three workloads. The matched
paint establishes that the exact tracked result reached Chromium. Identity
quality, sustained 5 FPS, installed Android and physical motion remain
separate acceptance gates.

The Fleet catalog repeat in `runs/acceptance-fleet-XKN01Q0r/` verified a
matched Bravo Cutie paint during measured Alpha Drive and a Charlie archive
write inside that same inference. The worker published one seed and two
tracked observations. The last model step took 425 ms and the next source
gap reached 618 ms against 600 ms. Pending depth peaked at one. Admin
successfully turned the worker off and Charlie continued recording into
the same archive. The terminal state was already `TRACKING_FRAME_GAP`,
so the still-running Admin interruption gate failed. The result, screenshots
and scoped cleanup receipt are preserved alongside the runtime fingerprints.

The opt-in FP32 layout diagnostic in `runs/acceptance-fleet-AUKcy433/`
completed the full browser journey. The original worker reported
`channels_last_interleaved` with eight Torch threads. Bravo's three
tracked steps took 300, 296 and 286 ms. Its steady source intervals
were 306 and 496 ms against the unchanged 600 ms limit. The witnessed
Cutie pair still matched concurrent Alpha motion and a Charlie archive
write. The Admin Stop ended live tracking with `TRACKING_WORKER_STOPPED`;
the stream closed, the worker exited and Charlie's new JPEG matched its
stored hash. This single run qualifies the opt-in concurrent journey
and leaves the sustained duration and 5 FPS gates open.

The recorded-layout repeat in `runs/acceptance-fleet-c1f7d06cf3bf/`
used the standard eight-thread profile after the camera clock integrity
change. It also passed the concurrent browser journey and reached
`TRACKING_WORKER_STOPPED` while Charlie kept recording. The model's
three tracked steps took 367, 406 and 369 ms. The steady source intervals
were 390 and 395 ms. One Charlie recording sample matched the painted
inference interval. The earlier default run's 618 ms rejection remains
visible, and the camera repair did not change model processing or the
source-gap gate.

In the failed default run, the final accepted frame spent 230 ms
between capture and inference, 425 ms in the model step and 7 ms between
inference completion and publication. The passing repeat's comparable
frame took 270 ms, 369 ms and 7 ms respectively. Total frame age at
publication was 662 ms and 646 ms. Those ages describe each produced
result. The scheduler's 600 ms guard in the failed run compared the
capture times of two consecutive chosen inputs. Both runs used model
steps longer than the 200 ms service budget for 5 FPS.

### Poll delay after live inference

Across the December 3 reproductions, a published observation preceded the
next inference start by 51–57 ms when another frame was selected. The
worker always waited 40 ms after a tick, including ticks that completed a
live claim. The event database places two gap rejections 45.4 and 45.6 ms
after the last publication. Source-to-persistence age was 107–247 ms
for the nine post-seed observations. Retained model step times were
359–428 ms, while decoded image load took about 4–5 ms and publication
lock acquisition took less than 0.1 ms.

The first change limits the 40 ms poll wait to ticks without a completed
live claim. It preserves the bounded inbox and the earlier seed and
handoff operations. The real Fleet repeat at
`runs/acceptance-fleet-Q8cIKY9x/` reached the same interruption gate and
failed. The worker rejected the next gap 8.5 ms after publication, with
a 722 ms gap already present in the pending input when it checked.
This verifies the faster check and leaves live tracking stability open.

The next run, `runs/acceptance-fleet-to8unPE1/`, passed the strict Fleet
charter once. It began the next live inference 13.0 ms after a live
publication. The transition from handoff to the first live claim still
took 51.5 ms. The final revision also checks immediately when a
successful handoff publishes an observation and enters live. A claim
that yields no observation, a failed publication and an idle tick keep
the existing wait. The model, frame ordering, camera cadence and
accepted gap remain the same.

The final Fleet run at `runs/acceptance-fleet-B8zdXA26/` exited zero.
The first subsequent inference after the successful handoff started
10.3 ms after publication. The next started 10.9 ms after publication.
The two accepted steady capture gaps were 400 and 303 ms. Alpha
recorded 2.93, 2.50 and 2.20 cm of forward motion across the three
gestures, each followed by a new zero acknowledgement. Admin stopped
the active Bravo session with `TRACKING_WORKER_STOPPED`. Charlie's
same recording advanced from frame 80 to 183 and the final JPEG
matched its archived hash. The workspace's run bundle
`runs/fleet-tracking-idle-poll/` retains the exit statuses and the
worker source hashes for both revisions.

### Direct evidence of the concurrent workloads

The December 4 baseline at `runs/acceptance-fleet-3y2v27wP/` passed
with the current Scout approval guard and the original runtime. Its
earlier evidence predicate accepted a positive command sampled after
inference. The revised charter requires fresh Gazebo poses on both
sides of the painted inference, from the same Alpha session within the
held gesture, and positive forward displacement between those samples.
It also matches the painted frame, sequence, image and mask to the
original Cutie observation.

In `runs/acceptance-fleet-9MgWYiS4/`, that measured bracket showed
11.60 cm of Alpha forward displacement around Bravo frame 400. Admin
stopped Bravo with `TRACKING_WORKER_STOPPED`, the stream closed with
zero pending work, and Charlie's later archived JPEG matched the
recorded hash. The motion bracket reports the displacement between two
Gazebo callbacks. It does not estimate continuous speed over the
interval or establish physical robot performance.

The next run, `runs/acceptance-fleet-0c4yaO6H/`, failed before a live
Cutie pair could paint. The original worker hit `SQLITE_BUSY` at
`BEGIN IMMEDIATE` during observation publication. Its error handler
then failed on the same connection, and Admin returned HTTP 409 when
the worker exited with code 1. The camera feed independently recorded
`TRACKING_FEED_FAILED`. The original traceback is
`management/bravo/admin-tracking.log`. The trace does not identify
which connection held the lock at the initial failure.

A controlled SQLite reproduction held the writer reservation while
another connection opened the current evidence schema to read it.
The reader waited for a second write reservation. SQLite permits
multiple readers with a reserved writer, while `BEGIN IMMEDIATE`
requests write access immediately. Scout now reads the schema version
first and acquires the migration lock only for an upgrade. It checks the
version again after obtaining that lock, so two first opens cannot both
apply the same migration.
[SQLite locking](https://www.sqlite.org/lockingv3.html#locking)
[SQLite transactions](https://www.sqlite.org/lang_transaction.html#deferred_immediate_and_exclusive_transactions)

The tracking data path retains its 100 ms SQLite wait. After a tick or
feed operation fails, Scout closes its data connection and records the
fault on a separate connection using the existing SQLite administrative
wait. The terminal write checks the affected session generation and
preserves the recorded lock error. The controlled tests verify that a
read can proceed under a writer reservation, first opens serialize the
migration, and a real `SQLITE_BUSY` closes the affected session with
`TRACKING_STORAGE_BUSY` after the writer releases the lock. No model
output is invented for a failed transaction.

The first rebuild, `runs/acceptance-fleet-L42CuGt0/`, still returned
HTTP 503 when the operator read a tracking session. The old generic
handler did not retain SQLite's error name for that request. A separate
controlled database test exposed another unnecessary writer path:
every status poll wrote a new lease even while the current lease was
healthy. Polls now renew at most once per worker heartbeat during the
default 15-second lease. The conditional write checks generation and
checks expiry after obtaining the writer lock so a delayed poll cannot
extend an expired lease. Status reads use
the normal evidence-store wait. The original 100 ms wait for model
admission and publication remains in effect. Scout logs the SQLite
error name and endpoint template if a request still fails.

The combined run at `runs/acceptance-fleet-lepKM8Rb/` still failed.
After accepting the SAM prompt, Bravo terminated the selection with
`TRACKING_STORAGE_BUSY` and retained the actual `SQLITE_BUSY` error.
Scout displayed the fault and allowed explicit reselection. This run
did not reach the Cutie or Admin interruption gates and does not
qualify the concurrent workload on the revised stack. The controlled
lease test separately holds a writer until the lease has expired and
verifies that the waiting poll leaves the expiry unchanged.

The verified overlap from `runs/acceptance-fleet-9MgWYiS4/` has
two committed Charlie samples with receipt timestamps inside the
352 ms painted Cutie step. The samples came from the same recording,
ordinals 121 and 123. `workload-overlap.png` plots that earlier run
using the stored model times, pose callback receipts and archive
timestamps.

WAL can allow SQLite readers to coexist with a writer on a local
filesystem. A probe of the pinned Scout Compose base image loaded
SQLite 3.40.1 from Debian package `3.40.1-2+deb12u2`, while the host
loaded 3.53.1. A WAL experiment would need a build with the upstream
WAL-reset fix on both sides of the shared database and SQLite-aware
evidence backups. [SQLite WAL constraints and compatibility](https://www.sqlite.org/wal.html)

### Host-local WAL trial

The Scout image builds the official SQLite 3.54.1 release from its
pinned source archive. The source bundle, its verified download and
the image build log are in `runs/scout-sqlite-concurrency-CMdymh1w/`.
The container probe verified 3.54.1 and the actual host tracking
environment reported 3.53.1. Both contain the WAL-reset fix.
[SQLite source release](https://sqlite.org/download.html)
[SQLite WAL-reset versions](https://sqlite.org/wal.html#the_wal_reset_bug)

The cross-process probe used the same container and host worker
interpreter for both cases. A container kept an existing read snapshot
open on a bind mount while the host tried a real transaction, then a
fresh connection read the result and took an online SQLite backup.

| Evidence store | Host write while the container read | Fresh read and online backup | Second writer |
| --- | --- | --- | --- |
| Rollback journal | `SQLITE_BUSY` after 101.2 ms | Old value, backup integrity OK | `SQLITE_BUSY` |
| WAL | Committed in 1.6 ms | New value, backup integrity OK | `SQLITE_BUSY` |

The container's held snapshot saw its original value in both cases.
Both paths used full synchronization. The host-local Fleet tracking
overlay prepares WAL before camera and worker writers start. Scout
holds an idle per-robot connection for the runtime lifespan and uses
SQLite's automatic checkpoint policy. Moving a live evidence store
requires SQLite's backup interface or a complete, quiescent store
snapshot, including the associated image evidence. The live test
uses a disposable local bind mount on ext4.
[SQLite WAL backup and checkpoint rules](https://sqlite.org/wal.html#the_wal_file)

A SQLite backup of the earlier real Bravo run
`runs/acceptance-fleet-9MgWYiS4/` was converted in a disposable
directory. It reopened with journal mode WAL and passed integrity
checking. Its one session and four observations matched the original
rows, as did two image and four mask digests. The source remains the
original rollback-journal artifact. See
`runs/scout-sqlite-concurrency-CMdymh1w/legacy-store-conversion.json`.

The crash probe killed the actual host SQLite writer after committing
one row and starting another write. A 4,152-byte WAL remained on disk.
Reopening the store returned the committed row alone and passed the
integrity check.
`runs/scout-sqlite-concurrency-CMdymh1w/concurrency-and-recovery-probe.json`

The full browser workload in `runs/acceptance-fleet-wzW4tCI2/`
passed under WAL. The container fingerprint reported SQLite 3.54.1
and full synchronization with journal mode WAL for all three stores.
The actual Cutie result for Bravo frame 403 took 368 ms. Alpha's
bracketing world poses showed 7.90 cm of forward displacement and
Charlie archived camera samples at ordinals 124 and 125 within that
inference interval. The committed pair matched the frame painted in
Scout. Admin stopped Bravo with `TRACKING_WORKER_STOPPED` and zero
pending work. All three camera sessions stayed available. Charlie's
later archived JPEG matched its stored digest. This accepted workload
is a short concurrent run in simulation. The five-minute tracking
gate and physical-device acceptance remain open.

The browser source-restart case also passed under WAL in
`runs/acceptance-fleet-hrE4b9Vr/`. While Bravo was offline, the old
mask stayed visible, approval was disabled, and a direct API check on
the paired session returned HTTP 503. The old session produced zero
observations. The operator selected and previewed an explicit target
from Bravo's replacement source, while Alpha's camera continued.

The clean repeat, `runs/acceptance-fleet-UtiZKXy4/`, asserts the
journal mode and synchronization setting for all three live evidence
stores before the browser workflow starts. It passed. Alpha advanced
11.58 cm between its bracketing poses, Bravo painted the exact Cutie
result for frame 389 after a 387 ms inference, and Charlie recorded
two in-interval camera samples. Admin ended the active worker session
with `TRACKING_WORKER_STOPPED` and an empty queue. The timeline is
`workload-overlap.png` in that run.

## Camera clock identity before tracking admission

The [source clock charter](../tests/acceptance/tracking/source-clock.md)
forwarded actual Gazebo JPEGs into the ordinary Scout relay console.
The test-only relay repeated a captured frame with a growing transport
age, then changed the original capture clock while retaining the JPEG
and source ID. Scout treated the contradictory packet as fresh in
`runs/acceptance-tracking-4isQMstN/`. Its authenticated Capture endpoint
saved that ID and returned HTTP 201.

The browser camera cache and tracking inbox now share the source-clock
fields used to compare repeats. Host receipt jitter still leaves the
first capture estimate intact. A contradiction marks the affected
cached ID ineligible for fresh evidence. The mark expires with that
cache entry. An actual new source frame can make the live camera
available again.

In `runs/acceptance-tracking-kOkkPQRt/`, Scout reported
`CAMERA_SOURCE_CONFLICT` and returned HTTP 409 to the same Capture
operation. The retry on a fresh Gazebo stream in
`runs/acceptance-tracking-GaWeRBBT/` captured and reopened a new frame
from the same camera session. The old ID still returned 409 after the
camera recovered. This runtime change concerns camera admission.
The default tracking service-time and source-gap gates are measured
separately.

The final browser repeat, `runs/acceptance-tracking-MkR6GWdQ/`, showed
**Camera source conflict** beside the image before capture could proceed.
Observe cleared the alert on the next valid source and reopened the saved
frame from its recording. The two screenshots and the wire log preserve
the exact rejected and recovered stages.

After the live JPEG buffer moved to
[`mobile/media/camera_frames.py`](../teach_and_find/mobile/media/camera_frames.py),
the rebuilt native Scout passed the same charter in
`runs/acceptance-tracking-7d0bd480afb8/`. A repeat of frame 6 retained
its capture time and JPEG. Changing its source clock raised
`CAMERA_SOURCE_CONFLICT`, and capture returned `CAPTURE_CONFLICT`. Observe
then captured and reopened frame 12 from the same real camera session.
The original reader cadence, buffer capacity and authority lock remain
in the same runtime configuration. This run used the actual Gazebo camera
with a read-only Scout relay and did not start a model worker.

The separate CPU Object comparison run in
`runs/acceptance-vision-admin-9014c18f5ac9/` used a bounded twelve-frame
window on the calibrated renderer. The original YOLOE, DINOv2 and ByteTrack
worker completed twelve inference stages and its final frame ID matched the
frame submitted from the browser. The charter also exercised real worker
Stop, feature switch, operator Cancel, process loss and recovery. The
recorded result retains its quality-unverified status.

### Conflicting earlier frames after camera recovery

In the [same-source Object comparison charter](../tests/acceptance/tracking/source-clock.md#compare-objects-immediately-after-the-same-source-recovers),
baseline Scout accepted an Analyze request ending at a valid new frame
while an earlier frame in the same window was marked contradictory. The
CPU worker included that earlier frame in its six-frame result. The run
is `runs/acceptance-tracking-2a3d6305775f/`.

Scout now checks the entire selected trailing window before it can create
a Vision job. The repeat `runs/acceptance-tracking-b35e3db77556/` refused
the first Analyze with `CAPTURE_CONFLICT` and recorded no job. Capture and
Analyze both retain their existing source and freshness checks. After the
conflicting ID was evicted, an explicit retry ran the original YOLOE,
DINOv2 and ByteTrack CPU worker on eleven frames, ending at the new
browser-painted ID. The new result omits the rejected ID, and no known
conflicting frame is removed to shorten an otherwise invalid window.
The run stores screenshots, actual request outcomes, model provenance and
the frame IDs. This checks input integrity and retry behavior, with model
accuracy evaluated separately.

## Tracking with original SAM and Cutie on CPU

The [tracking charter](../tests/acceptance/tracking/README.md) ran against a
new native Scout host, original Gazebo RGB and Hiwonder SDK. Chromium pinned
an actual 640 × 480 image, entered the source-pixel box [269, 163, 358, 264]
around the orange block, previewed SAM and approved the mask. The worker
recorded actual SAM 2.1 tiny and Cutie Base Mega revisions and checkpoint
hashes. The same artifact records FP32 CPU mode and eight Torch threads.

| Observation | Measured result |
| --- | --- |
| Browser Start to first live state | 817 ms |
| Initial anchor-to-live source gap | 2.516 s against the explicit experimental 4 s limit |
| Emitted observations | Four original model observations, three painted pairs |
| Recorded Cutie step times | 360, 360, 407 and 387 ms, rounded |
| Bounded pending work | Peak one pending frame, 14 pending replacements |
| Terminal outcome | `TRACKING_FRAME_GAP` after 1.90 s. The steady limit was 0.6 s. |

The requested five-minute tracking run and 5 FPS gate remain **FAIL**.
The measured service times exceed the 200 ms budget for every recorded
step in this run. The one-slot queue contained backlog. The temporal
guard remained in effect when the run exceeded its input-gap contract.
These frames provide no held-out mask-quality or identity assessment.

The repeat after the poll fix, `runs/acceptance-tracking-bPsJErey/`,
used the same pinned CPU profile and ran the full-duration charter until
its first failure. It produced five non-seed observations at 2.36
publications per second over that short span. The next inference started
14–16 ms after each publication. Chromium painted five result pairs.
The session ended at 2.71 seconds with a 777 ms selected-source gap
against the same 600 ms limit. The terminal view retained a matched
historical JPEG and mask, and the operator returned to the current
camera. The simulator and both test listeners exited. The requested
duration and 5 FPS criteria still **FAIL** with the poll fix.

Run `runs/acceptance-tracking-f0hAua0q/` contains the pinned
`browser/anchor.png`, actual paint events, terminal state, a browser
recording and worker output. The runner closed both listeners and removed
its own simulator containers and image tag.

### CPU thread placement on recorded Fleet and native inputs

The [diagnostic charter](../tests/acceptance/tracking/README.md#cpu-thread-placement-diagnostic)
pins the approved SAM masks, original source PNGs and Cutie input order
from the native `bPsJErey` and Fleet `B8zdXA26` runs above. Each
candidate started the original FP32 model in a separate process and
replayed both clips four times. Initial seed and handoff were excluded
from steady timing. Outputs were compared to the stored masks on the
same source frames, using the same PNG digests and model provenance.

| Placement | Torch threads | Median live step | Slowest live step | Steps at or below 200 ms |
| --- | ---: | ---: | ---: | ---: |
| Unpinned baseline, first | 8 | 308 ms | 406 ms | 0 / 24 |
| Socket 0, physical cores | 4 | 480 ms | 609 ms | 0 / 24 |
| Socket 0, physical cores | 8 | 321 ms | 422 ms | 0 / 24 |
| Socket 0, physical cores | 12 | 323 ms | 424 ms | 0 / 24 |
| Socket 0, physical cores | 16 | 227 ms | 351 ms | 0 / 24 |
| Socket 1, physical cores | 8 | 264 ms | 370 ms | 0 / 24 |
| Unpinned baseline, last | 8 | 326 ms | 444 ms | 0 / 24 |

All 280 replayed masks, including seeds and handoffs, matched the
recorded masks pixel for pixel. The fastest configuration still missed
the 200 ms budget for every measured live step. The baseline also
drifted over this sequential shared-host run. The hosted lifecycle
repeat used the default eight-thread deployment. These timings measure
CPU service time on two recorded Gazebo views. The retained reports under
`runs/tracking-cpu-placement/` include per-frame timings, masks, CPU
affinities, native and Fleet source paths, and model digests.

The same run exposed a terminal-state UI defect. On failure, the backend
incremented the publication generation to revoke future work. The frontend
remounted its viewport and rejected the earlier already-published pair as
another generation. The old view is preserved in `browser/phone-final.png`.
The UI now keeps that prior generation eligible for read-only terminal
display, while cancelling in-flight conversions and retaining the normal
generation checks for live updates.

The repeat in `runs/acceptance-tracking-OSOgrEnP/` still ended with
`TRACKING_FRAME_GAP`, after 2.32 s. Chromium showed **Historical evidence**
and the original frame/image/mask identifiers matched a published
observation. The Camera button reopened the current live stream.
`browser/phone-final.png` and `browser/camera-after-tracking.png` capture
both states. The 12 browser presentation regressions passed. The sustained
tracking outcome is unchanged.

## Checkpoint failure and selecting a fresh target after worker restart

The [availability charter](../tests/acceptance/tracking/README.md#missing-checkpoint-and-worker-removal)
starts the actual worker with an isolated empty weights directory. The first
complete walk at `runs/acceptance-tracking-ORsI3gZN/` observed a generic
unavailable badge while the worker had already reported a missing checkpoint.
After starting the prepared worker, Chromium produced an original SAM
preview. Killing that worker before confirmation failed the session with
`TRACKING_WORKER_UNAVAILABLE` and left the live camera running. A replacement
worker became ready, but the enabled selection action still sat beside the
frozen previous image. Clicking it returned HTTP 409. The browser showed
**The camera frame is no longer available**. Both screenshots are preserved.

Scout now shows the startup diagnostic from the worker. A terminal tracking
session retains its evidence, with a separate **New target** action that
opens the current stream. **Select target** becomes available when that
viewport loads an image from the current live source. It submits that
displayed frame ID and still requires the host's freshness check.

The retest at `runs/acceptance-tracking-AIaeFh7m/browser/availability.json`
displayed `TRACKING_WEIGHTS_MISSING` and named
`sam2.1_hiera_tiny.pt`. It pinned frame 72 and obtained a SAM preview after
restoring the prepared worker. An actual worker SIGKILL failed that session
before approval, with zero published Cutie observations. After returning to
Camera, the live frame advanced from 124 to 125 on the same source. The
operator then opened **New target** after restarting the original worker,
pinned frame 184 and produced a second real SAM mask. The old session
stayed failed, the new one stopped explicitly, and Chromium reported no
page exceptions. The screenshots show the missing checkpoint, terminal
session, fresh-source selection and new mask.

The 300-second tracking charter was restarted on the same updated source
at `runs/acceptance-tracking-GE8IqWDS/`. The original Cutie reached live,
published four observations and stopped on `TRACKING_FRAME_GAP` at 2.21 s.
Individual model steps took 339–451 ms. The browser still displayed the
complete historical evidence pair and returned to current Gazebo video.
The sustained tracking gate remains **FAIL**.

## Admin-operated Mind Palace worker

The [Fleet Mind Palace charter](../tests/acceptance/fleet/evidence/memory.md)
uses the opt-in Compose overlay, a separately paired Admin and Scout,
and the original host Mind Palace entry point in `.venv-memory`.
The run at `runs/acceptance-fleet-0EF6KM5c/` exited zero. The operator
registered a viewpoint, started an episode and queued Alpha frame 329
with the worker off. Admin started the process that imported the pinned
upstream and published its owned heartbeat. The queued camera capture
reached the real provider-call budget boundary and failed with
`MODEL_GLOBAL_BUDGET_INVALID`. The budget file was absent at teardown.

The same Admin tab stopped the worker and started a fresh PID. The
terminal job remained unchanged. Stopping the owned supervisor then
closed the worker and removed readiness from the operator view. All
three camera sources advanced in their existing sessions and Scout
still returned the stored Alpha capture. This verifies local worker
execution and lifecycle. The test rejected the provider request before
transmission.

The initial missing-key variation stopped before browser execution
because the shell runner was edited while the shell still had it open.
It retained that failure log and cleaned up the deployment. The repeat
at `runs/acceptance-fleet-dsGCbrGn/` exited zero. The real worker
stopped during startup and Admin reported `MODEL_KEY_REQUIRED` with
Start available for retry. All three cameras kept their source sessions.

The interruption run at `runs/acceptance-fleet-mfcHRJfp/` held an
exclusive advisory lock on its disposable exhausted budget ledger.
The kernel reported the original worker waiting on that lock, and
Scout showed the exact Alpha camera job as running. Admin Stop ended
the worker while the test still held the lock. The same job became
`interrupted` with `WORKER_INTERRUPTED`. The ledger counter and source
image digest were preserved, and Admin restart left that job terminal.
The runs exercised Start, fault, Stop and restart at the existing two
Fleet endpoints.

The shared-supervisor Tracking regression at
`runs/acceptance-fleet-W4FfjbIW/` exited zero. It transferred the local
model slot to Camera registration and back to Tracking, and the
browser painted a matched original Cutie observation at frame 710.
The scoped test services and their ports were removed.

### Mind Palace overview after cancellation

The [overview charter](../tests/acceptance/fleet/evidence/memory-overview.md)
queues a saved Alpha capture with the worker stopped and verifies the
recorded source ID and committed Memory image digest. It holds a real
overview response until the operator has cancelled the job and the
browser has displayed the confirmed cancellation.

In `runs/acceptance-fleet-b8e9cbd76f9c/`, the displayed state went from
`cancelled` to `queued` and back after delivery of the old response.
The subsequent stalled read overlapped another overview request and
showed no deadline warning within six seconds. The host retained the
cancelled job.

Scout and Admin share the bounded snapshot reader. The Mind Palace
overview has a four-second read deadline, followed by a 1.5-second
foreground polling interval. A mutation uses a fresh read that cancels
the earlier request. The last confirmed overview remains visible during
a timeout with a warning that clears on recovery. These rules apply to
the operator's overview and do not change the worker or inference.

The hosted repeat in `runs/acceptance-fleet-f94f0c8c2a03/` passed.
It displayed only `cancelled` after the old queued response was released.
The warning appeared about 3.89 seconds after the harness received the
held response, and a later successful overview cleared it before that
response was released. Chromium observed one overview request in flight
at peak. The worker stayed off, the persisted captured image matched
its evidence digest, and all three Gazebo cameras advanced in their
original sessions with Drive disarmed.

The Admin Modules regression passed separately in
`runs/acceptance-fleet-414cb6d0bcfd/`. Two administrators operated the
real Telemetry archive, changed the selected robot and recovered after
Scout stopped. The preceding regression attempt at
`runs/acceptance-fleet-c12be18c5e45/` observed Stopped for its five-second
assertion even though the database contained a replacement recording.
The repeat verifies the committed archive, foregrounds the observing
Admin and allows its configured inventory interval and read deadline
before releasing the older action acknowledgement.

The Fleet lifecycle ordering regression also passed in
`runs/acceptance-fleet-46357b997795/`. The Admin view kept current
simulator status through an older inventory response, an older Stop
acknowledgement and a reload during Start. All three passing
deployments released their owned Docker resources and listeners.

### Mind Palace recovery from a missing saved image

The [saved image charter](../tests/acceptance/fleet/evidence/memory-capture-source.md)
captures an Alpha Gazebo frame through Drive and exercises the exact
recording JPEG in the hosted app. The test removes the JPEG from its own
archive, preserving the source identity, and restores only the original
bytes after checking their digest.

The baseline at `runs/acceptance-fleet-0a3b87e90bc0/` showed the cached
preview and an enabled submission button after the archive JPEG was
removed. No new browser image response arrived during the twelve-second
observation. The failure screenshot retains the enabled action.

Replay and Mind Palace now share a bounded archive image request and
decode. A selected capture is ready after its JPEG decodes. If the host
reports that a decoded source disappeared before submission, Scout
checks that source again and gives the operator the same retry path.
The selected frame and recording IDs remain visible throughout.

The hosted repeat at `runs/acceptance-fleet-cbc3e26c222a/` passed in
Chromium. The image request returned HTTP 404 the first time. A second
loss after decode returned `RECORDING_IMAGE_NOT_FOUND` on submission
and HTTP 404 on the subsequent source check. Both failures left the
capture and job lists empty. The rendered JPEG matched the original
SHA-256 after each recovery. An explicit submission then returned
HTTP 202 and persisted one queued job with the original frame and
snapshot provenance. The stored image matched its own evidence digest.
Drive remained disarmed and the unavailable worker made no inference.

The hosted `memory-overview`, `capture-feedback` and
`replay-missing-image` regressions passed in
`runs/acceptance-fleet-81452f64b940/`,
`runs/acceptance-fleet-c3ab64b4209c/` and
`runs/acceptance-compose-2543b6ba0efd/`. The capture handoff displayed
the same JPEG digest in Memory and Replay. All four test deployments
released their owned containers, networks and listeners.

## Other A08 boundaries

The new recorded-memory path imported the five original Mind Palace
modules from the pinned checkout in `.venv-memory`. There were zero
provider requests. Recorded capture description and question answering
were outside this import check.

The current Search profile rejected the existing v4 qualification as
`QUALIFICATION_PROFILE_MISMATCH`. The signature guard remains active, so
the historical certificate does not establish the current runtime's
publication eligibility. Both checks are in
`runs/acceptance-inference-layout/`.

The original Search browser harness stopped at an outdated Monitor label.
It now follows the current Memory upload and Missions routes. The rerun in
`runs/acceptance-search-hidden-current-20261203/` used the calibrated
authored `search-sim` scene, with a true target at Station A and a
same-front distractor at Station B. The real worker processed four views
with YOLOE, DINOv2, ByteTrack, local feature matching and appearance
scoring. Its diagnostic readout confirmed Station A. The user-visible
terminal outcome was `SEARCH_QUALITY_NOT_QUALIFIED`, with zero automatic
sightings and no browser exception. This verifies that the publication
gate remains active on the current hosted path.

The first distractor-only attempt was terminated while the job was still
running with one stored view. Its artifacts remain in
`runs/acceptance-search-hidden-absent-20261203/`. The
`runs/acceptance-search-hidden-absent-repeat-20261203/` run completed the
same scenario with four views. The target was absent from the authored
`search-sim` scene. Scout returned **inconclusive**, recorded zero
automatic sightings, and did not assert absence. The local model recorded
three DISK calls and zero LightGlue calls on this negative path. The
positive and negative fixtures exercise the current app and worker, while
the broader Search quality and publication gate remains open.

## Search v4 qualification repeat and recorded history

The browser repeated all thirteen historical v4 cases against the current
Search package. The frozen cases, expectations and limits matched the
historical repeat exactly. Each browser paired with its own hosted
`search-sim` console and submitted the enrolled target through Missions.
The CPU worker used the pinned YOLOE, DINOv2, ByteTrack, DISK/LightGlue and
AnomalyDINO implementations with the existing geometric verification.
The auditor passed all thirteen cases. Four confirmed the authored target
at its expected station and nine remained inconclusive. Automatic
publication was disabled for the repeat.

The current profile signature is
`2329ba8d63c08c097cd3f022b6919a1d01157da5c1e1186ff54c62daa6eab431`.
The certificate in `runs/acceptance-search-v4-repeat-current-20261203/`
applies only to the evaluated reference galleries and authored calibrated
kinematic fixture. It provides no Gazebo, held-out room or physical
identity qualification. The hosted default still disables automatic
publication.

Two independent sessions interrupted an active search from the browser.
**Cancel and stop** and the top-bar **STOP** each ran after the host
accepted nonzero motion. Each ended with a disarmed host, acknowledged zero
command, durable `cancelled` status and zero automatic sightings. The
sampled renderer trace ended at zero in both runs. The follow-up recorded
25 host samples per action over approximately five seconds, with 24 new
fresh camera frames after the initial zero acknowledgement per action.
Both traces end at zero and the jobs remain cancelled with no sightings.
The commands and camera timing come from the calibrated kinematic
fixture. The rerun artifacts are `cancel-observation/` and
`stop-observation/` under the repeat directory.

The first review of a historically published model sighting exposed a
stale navigation selector. After updating the walk to use Missions, the
browser could reopen Station A in Library. It still could not complete the
Room query because the recorded timeline and query were under the
appearance baseline disclosure. Room now exposes **Recorded sightings
and queries** separately from the OpenCV comparison tools. A copied
historical SQLite store and its original images verified the full review
from a fresh browser session. The emitted answer and loaded JPEG matched
the original Station A evidence record by search ID and SHA-256. The UI
identified it as an automatic model sighting. The copy ran without a Search
worker and with publication disabled. No Search runs or sightings were
added. The first two traces remain in `archived-review-before/` and
`archived-review-after/`. The completed review, browser screenshots and
exported records are in `archived-review-final/`.

Fresh publication and gallery rejection each reran through the hosted UI
using a copy of the actual enrolled gallery. Both performed four fresh
model inferences. The exact evaluated single-target gallery yielded one
automatic Station A sighting. After reload, Library and Room resolved the
same search ID `6b80aaf5-d772-4941-a25d-3fb33f7854b4` and original JPEG SHA-256
`d0a7673c958111589b20bc7032bbef3fb582d6daf1da139801f03ade3c5b9068`.
The other gallery also reached a confirmed diagnostic, but Scout recorded
`SEARCH_QUALITY_NOT_QUALIFIED` with `REFERENCE_SET_NOT_QUALIFIED` and zero
automatic sightings. Both runs used the same scoped certificate.

The initial browser runs passed their product checks and terminated with
exit 143 before saving the simulator shutdown trace. The launcher now
handles SIGTERM through its cleanup path and requires a saved trace on
successful exit. Both independent repeats exited normally and retained
the final traces in `current-published-clean/` and
`out-of-scope-gallery-clean/`. The loopback test ports closed. The earlier
`current-published/` and `out-of-scope-gallery/` outputs remain available.
The separate `interrupt-during-inference-repeat/` probe sent SIGTERM
after the real worker recorded its first inference. The same job ended
failed with zero sightings. The launcher returned 143, saved the final
simulator trace, closed port 19075 and left no live process from the
recorded child set. The test process exited successfully because the
interruption and owned-resource cleanup matched its charter.

The application build, 331 Python tests, 87 Playwright tests, 9 browser
scheduler tests and repository checks passed.
The final UI build separates the Room timeline and answer rendering into
`RoomEvidence.tsx`. A fresh browser reopened that same published run
through the new bundle and verified the same evidence JPEG in
`room-evidence-module-review/`.

See the [prewritten Search charter](../tests/acceptance/search/README.md)
for reproduction and the separate publication and gallery boundary cases.

## Station search package and operator routes

The Station Search worker, qualification, verification, orchestration and
motion adapters live under `teach_and_find/search/`. Robot-scoped HTTP
handlers import this package from `teach_and_find/mobile/routes/search.py`.
The worker entry points and the source identity recorded for qualification
now point to those files. The method and publication thresholds are unchanged.

The new app bundle and original pinned CPU model workers ran the hidden-side
target and distractor-only diagnostic again, through the visible Missions
workflow on `search-sim`. The positive run at
`runs/acceptance-search-package-hidden-20261203/` reached
`SEARCH_QUALITY_NOT_QUALIFIED` and published zero automatic sightings. The
distractor-only run at `runs/acceptance-search-package-absent-20261203/`
recorded four DISK calls and three LightGlue calls. It returned
`inconclusive` with `appearance_not_supported_by_references`, made no
absence assertion, and published zero automatic sightings. Both browser
runs recorded no page exceptions. The current profile also rejected the
historical certificate with `QUALIFICATION_PROFILE_MISMATCH`. These runs
exercise the new package through the product. Publication and full held-out
identity quality remain open.

The shared model adapters also moved into `teach_and_find/perception/`.
AnomalyDINO's process bridge, verified model loader and executable module
are in its `appearance/` package. The application reuses the existing
source and weight checks, including their error codes. Search navigation no
longer owns the LightGlue source revision. The Python wheel includes the
new module and route entry points.

The positive test repeated through the new adapters at
`runs/acceptance-search-perception-layout-20261203/`. The run records
the original AnomalyDINO repository and function revision and separately
loaded checkpoint state. The app still returned
`SEARCH_QUALITY_NOT_QUALIFIED` with no automatic sighting.
The distractor-only retest at `runs/acceptance-search-perception-absent-20261203/`
executed four DISK calls and three LightGlue calls. It again returned
`inconclusive` after the appearance check and made no absence or identity
assertion.

### Admin start and stop on calibrated search-sim

The [hosted lifecycle charter](../tests/acceptance/search/admin-worker.md)
uses the existing calibrated renderer and the pinned CPU search process.
Admin starts that process on the selected evidence store. Operator
readiness uses the current managed PID and heartbeat. Stop revokes the
simulator's motion generation, requests zero and interrupts the active
job before releasing the worker.

The first run at `runs/acceptance-search-admin-VZgKpzRJ/` failed on the
private credential file opener before serving the console. After that
fix, `runs/acceptance-search-admin-xPpVMB4y/` completed the browser and
worker steps. Its renderer audit failed because Uvicorn's re-raised
SIGTERM exited before the trace was saved. Both attempts are retained.

The final repeat at `runs/acceptance-search-admin-18zdDFij/` exited zero.
The browser enrolled the frozen target, started the original worker,
observed nonzero motion, then clicked **Stop worker**. The renderer
recorded three nonzero commands before the acknowledged zero and 25
camera frames with identical pose over 5.24 seconds after Stop. The
original run remained interrupted. A new PID and explicit second
operator run processed four fresh views with the original model code.
It reached `SEARCH_QUALITY_NOT_QUALIFIED` with publication disabled.
The independent renderer trace and both closed loopback ports were
verified after teardown.

The normal `teach_and_find.mobile --robot search-sim --admin-port`
entry point also passed a separate browser check. The native Admin
showed the calibrated RGB and kinematic motion labels, launched an
owned idle worker and cleaned it up when the host exited. Evidence is
under `runs/search-admin-lifecycle/native-entry-repeat/`. An earlier
smoke attempt timed out after five seconds during startup. The repeat
used the lifecycle charter's readiness interval.

The previous certificate was rejected as `QUALIFICATION_PROFILE_MISMATCH`
against the updated source hashes. The regression therefore freezes
the existing thirteen case definitions without retuning the decision
logic. The renderer's actual pose appears only in the evaluator trace.

### December 4 qualification after the Admin lifecycle changes

All thirteen hosted Chromium cases completed and passed the original
auditor. The frozen fixture inputs, case expectations and limits match
the historical v4 repeat. The first four positive cases confirmed their
expected stations. The nine negative and ambiguous cases remained
inconclusive. The run used two concurrent local case runners and
disabled publication throughout the diagnostics.

The current profile signature is
`e0e3dd88366da038b589c997cbd5bbff9037837b8c6cb8fcdf0239ea7ea5ee5d`.
The scoped certificate and full audit are under
`runs/search-admin-lifecycle/current-qualification/`. It establishes
the evaluated synthetic galleries and calibration. Physical PuppyPi
and held-out room identity remain open.

A separate fresh browser run used the evaluated gallery and the new
certificate. The worker completed the original inference, and Scout
published one Station A sighting for search
`eb9e0852-b91b-43bf-99a1-0a99192bf952`. After reload, Library and Room
resolved the same sighting. The Room answer used source image
`157c0ac3ea9f39865f5b1f3b51bc6727c9de473424143d022f3eefc007b5cdbb`.
The fresh publication run and browser screenshots are in the
`published/` subdirectory.

The `out-of-scope/` run used a different reference gallery with the
same certificate. Original inference processed four views and produced
a confirmed diagnostic. The publication gate rejected that gallery as
`REFERENCE_SET_NOT_QUALIFIED`, with zero automatic sightings.
Both browser regressions exited zero, recorded no browser exceptions,
and released their test ports after saving the renderer traces.

## Compare objects with a live source

The updated [vision app diagnostic](../scripts/experiments/vision/app.py) used
the current Memory upload and Observe / Compare objects routes. Its first
browser run (`runs/acceptance-vision-current-before-20261203/`) received
`FRAME_UNAVAILABLE` when the operator clicked Analyze. The comparison
workspace had no live camera and submitted the last ID from the previous
workspace. The renderer and the worker were both running.

The workspace now keeps its live camera separate from saved result pixels.
Analyze uses the frame that actually painted in that workspace and checks
current freshness. The first retest at
`runs/acceptance-vision-current-after-20261203/` completed the moving
case through the actual models. It also exposed a layout error. The
existing two-column result layout gave the annotated image zero width
inside the new task pane. Comparison now uses compact reference rows and
a single-column evidence layout inside its own stylesheet. The result
image stays paired with its source and model overlay.

A later retest captured an enabled Analyze action whose request was
silently dropped when the next image loaded between the button render and
click. The action now accepts the last painted frame of the current source.
The API still verifies the requested frame's freshness and source identity.
A source change during the action gives explicit feedback. The browser
runner waits for a new source and a full observed input window on each
scene, using the actual painted frame IDs.

`runs/acceptance-vision-camera-layout-20261203/` contains nine completed
CPU runs of 12 frames each. In every run, the last frame processed matched
the operator's submitted painted ID and the live camera painted later
frames. `phone-vision.png` shows the actual Chromium layout at 900 × 420.
The worker recorded eight genuine missing, corrupt or unsupported
artifact faults with no substitute result.

The rendered inputs in this comparison are authored pinhole-camera replay.
The learned components process those images through their actual runtime.
The run establishes workflow and model execution. It also records a
remaining quality failure. The custom DINOv2 reference policy supported
12 false positives in 12 frames of the distinct object with identical
visible front and top. The policy cannot establish exact identity on
those pixels.

The follow-up under `runs/search-admin-lifecycle/vision-regression/`
exited zero on the latest operator build. The nine rendered-condition
jobs processed 107 frames, including an 11-frame window in
`novel_lighting`. The eight model-artifact fault cases also completed.
The indistinguishable-front case again produced 12 supported false
positives across 12 frames. The result still fails exact-instance
identity qualification.

## Object comparison lifecycle in calibrated Admin

The native `search-sim` host now exposes **Object comparison → Start worker**
and **Stop worker** on its separate loopback Admin. The enabled vision
profile and the prepared `.venv-vision` are deployment prerequisites. The
Admin starts the original CPU consumer. The Gazebo and physical Fleet
profiles have separate acceptance gates.

The [hosted charter](../tests/acceptance/vision/README.md) enrolled the
fixture's references in Library and selected them in Observe. Analyze had
previously remained enabled when the worker badge was unavailable. In the
managed profile the observed job boundary rejects a new analysis until the
current process supplies its owned heartbeat. An idempotent replay of an
already admitted request can still read that job. The Scout readiness state
comes from the same owned worker that Admin can stop. The older standalone
queue profile retains its documented admission behavior.

The first expanded run, `runs/acceptance-vision-admin-DwQ6aMAR/`, stopped
during the real `model_loaded` stage. The worker's three-second graceful
drain expired and the Python shutdown aborted with `SIGABRT` while a
native model call was still active. The Admin returned a worker fault.
The shared Huey consumer now stops admission, attempts a bounded drain,
settles the durable job state and keeps the process ownership locks
through process exit. When a native call still occupies the worker thread,
the managed process exits at that boundary after the SQLite commit.

| Hosted case | Observed result |
| --- | --- |
| Stop during an actual model job | Admin acknowledged Stop in 3.12–3.21 s across the two repeats. The process exited. The job ended `WORKER_INTERRUPTED` with no result. The camera advanced and Drive stayed disarmed. |
| Stop comparison, start Search, then start comparison again | The actual Search process reached Ready in the same Admin. After it stopped, a new comparison worker completed 11 frames with original YOLOE, DINOv2 and ByteTrack calls. The final input ID matched the frame submitted from the browser paint. Reload reopened the recorded evidence. |
| Cancel from Scout | The running job became cancelled, the same worker stayed online, and the cancelled job never received a result. |
| Kill the worker during inference | The Admin showed Fault and the operator action was disabled. The exact abandoned job became interrupted. The same Admin tab started a new process, with the camera still advancing. |
| Stop the host during inference | Both the TERM and KILL runs released their two loopback listeners. The owned worker exited and the last real job was interrupted in SQLite. |

Chromium 156 at 1390 × 910 exercised the native calibrated host with actual
CPU models in `runs/acceptance-vision-admin-K8Rlva2B/` (TERM) and
`runs/acceptance-vision-admin-9pAa3HKX/` (KILL). Each directory contains the
spelled-out journeys in `admin-vision.json`, worker/host logs, screenshots
and `host-teardown.txt`.

The shared consumer also passed the Fleet Mind Palace interruption walk in
`runs/acceptance-fleet-NyGjO8z0/`. The three Gazebo targets ran in their own
Compose deployment. The genuine Mind Palace worker waited on the exhausted
paid-call ledger, then Admin stopped and restarted it. The other robots
kept supplying frames. The runner removed its own simulator and host
containers, isolated network and two image tags. No paid call ran in this
case.

These runs verify workflow and model execution on the declared fixtures.
Exact-instance identity remains failed on the same-visible-appearance
counterexample. The chapter above records that test.

### Reopen Object comparison after killing and restarting the host

The [hosted charter](../tests/acceptance/vision/README.md) now restarts the
calibrated Scout host after the KILL variant interrupts an actual vision
job. The first attempt in `runs/acceptance-vision-admin-JH0b4HNO/` reached
durable interruption, then failed startup because the harness reused the
first process's credential files. Scout creates those files exclusively.
The harness now preserves the old credential directory and lets the new
process create fresh codes while reusing the same evidence store and bundles.

In the full repeat `runs/acceptance-vision-admin-jOTvirI0/`, the original
worker exited after the host kill. Fresh operator and Admin browser contexts
paired on the restarted host. The robot camera pane became available,
Admin showed the comparison worker Off, and Analyze stayed disabled with
a selected reference. The interrupted job still had `WORKER_INTERRUPTED`
and no result. All five jobs had terminal states. Selecting the older
successful run reopened its exact result and the saved image bytes matched
the original evidence SHA-256. The host used the calibrated `search-sim`
fixture. The recovered result retains its quality-unverified label.

See `host-before-restart.log`, `host-teardown.txt`, `host-restart.json` and
`restart-saved-result.png` in the repeat directory. The replacement host
exited normally and both loopback ports were released.

### Station Search regression after the Vision route split

Search qualification includes the shared operator API in its source
fingerprint. The previous certificate therefore returned
`QUALIFICATION_PROFILE_MISMATCH` against the latest real job snapshot.
The new run at `runs/search-qualification-vision-admin-hTNPSqoD/` repeated
all 13 frozen known-map cases without retuning. The source-bound auditor
passed every case. The positive browser run published one fresh Station A
sighting and reopened the same evidence in Library and Room. The negative
browser run rejected another gallery with
`REFERENCE_SET_NOT_QUALIFIED` and published zero sightings. Both disposable
hosts exited. The normal deployment retains its existing opt-in quality gate.

The December 4 calibrated repeat in
`runs/search-v4-current-repeat-AmwSoCiq/` passed the 13 frozen cases
with the original CPU sources and the current operator bundle. The
auditor accepted the stored qualification. Fresh inference on the
evaluated gallery published a recorded sighting. The outside gallery
returned `REFERENCE_SET_NOT_QUALIFIED` and published zero sightings.
The evidence is limited to the calibrated authored fixtures.

The separate Search Admin browser repeat at
`runs/acceptance-search-admin-J9IfbNto/` observed 12 nonzero renderer
commands before Stop, then 24 stationary camera frame poses over 5.21 s
with zero later renderer commands. A new worker started an explicit fresh
Search. The repeat exercised the shared calibrated-host test launcher.

## Archived Mind Palace answer on the current console

The [archived-answer charter](../tests/acceptance/memory/archived-answer.md)
uses the original completed answer under `runs/stream-app-2026-11-02-full/`.
The old readback command started Scout and paired Chromium, then timed out
looking for Room memory as an immediate destination. The timeout and exact
locator are in `runs/stream-readback-XNPNBDGF/before.log`.

The current walk used the visible Memory, Room memory and Execution history
controls. Chromium reopened the stored question on desktop and after
reloading in a 900 × 420 landscape viewport. Both the rendered answer text
and the cited image matched the original archived record. The image decoded
in the browser and the response returned the archive's exact SHA-256 in
both views. The host copy still contained three jobs after the walk and its
worker stayed unavailable. No new inference or paid call ran.

`runs/stream-readback-XNPNBDGF/final/` contains the screenshots, browser
evidence, job-count comparison and host shutdown log. The renderer in this
research host is the archived workflow's authored pinhole camera. This case
qualifies saved-evidence readback. The original answer's factual quality
and fresh paid inference are separate acceptance cases.

The relocated streaming benchmark was also exercised with the no-paid
option on the authored camera. The first Chromium attempt found an available
original worker but a disabled Select target action and a broken camera
preview. The experiment server used a historical frame ID format without
the session/sequence delimiter expected by the current camera and tracking
paths. The test host now emits the actual camera session and sequence in the
same format as the current runtime.

The repeat painted 31 live camera frames, submitted an anchor through the
browser, ran original SAM/Cutie on CPU and painted one tracking result.
It then failed with `TRACKING_FRAME_GAP` under the unchanged profile 2
gap of 600 ms. It did not complete the nine-second observation. The run
manifests under `runs/stream-readback-XNPNBDGF/moved-benchmark-smoke/`
and `runs/stream-readback-XNPNBDGF/canonical-frame-benchmark/` retain
both failure boundaries and confirm their task processes exited.

## Measured frame-gap diagnostics on the hosted tracking console

The earlier profile 2 authored-camera failure in
`runs/stream-readback-XNPNBDGF/canonical-frame-benchmark/` had a specific
bootstrap problem. The first retained input was 606.17 ms after the
approved anchor, beyond the unchanged 600 ms gap. The native profile 3
runs had a later failure. Original Cutie entered live processing and
the selected source eventually crossed the same steady limit.

The scheduler now records the actual kind of comparison with its observed
and permitted intervals. The session response and the terminal operator
view carry those values. The [hosted charter](../tests/acceptance/tracking/README.md#measured-frame-gap-diagnosis)
first reproduced the code-only alert in
`runs/acceptance-tracking-fmjditTX/`. In the rebuilt Gazebo run
`runs/acceptance-tracking-8vdyiQnQ/`, Chromium displayed **676 ms** and
**600 ms** from the same scheduler event in SQLite. Profile 3 published
eight model observations and painted seven pairs before failing at
3.25 seconds. The pending queue peaked at one. The historical viewport
retained the same image and mask, and Camera reopened the live stream.
`browser/phone-gap.png` shows the alert.

After the seed, the hosted sample medians were 195 ms from capture to
inference start, 389 ms inside the original model step and 6 ms between
inference completion and precommit publication. This separates model
service time from input age and publication work. The tiny SQLite lock
wait observations cannot explain the throughput deficit in that run.
The requested 300 seconds at 5 FPS remain **FAIL**.

### December 4 tracking entry point repeat

`runs/acceptance-tracking-IZrGJ4gx/` executed the relocated browser
journey against current Scout, original Gazebo RGB, the Hiwonder SDK and
the original SAM 2.1/Cutie worker on CPU. The profile 3 session published
six observations and painted five image/mask pairs. It failed 2.55 s
into the requested 300 s run. Its last source interval was 604.60 ms
against the unchanged 600 ms limit. The pending queue peaked at one.
The five post-seed observations had medians of 203.23 ms from capture to
inference start, 368.39 ms in the model step and 5.79 ms from completion
to publication. The report contains the exact stage times and the
historical pair visible at failure. The host, model worker and test
listeners were closed. The sustained 5 FPS gate remains **FAIL**.

The subsequent default run `runs/acceptance-tracking-a9SXSxgo/` exercised
Observe → Track target → SAM preview → Track this object on the rebuilt
console. The retained source image and recorded prompt locate the box on
the orange block.
Scout published nine post-handoff Cutie observations over 3.78 seconds
(2.38/s) and Chromium painted eight exact image/mask pairs. Their short
sample display-age P95 was 874 ms. The first terminal source interval was
642 ms against the 600 ms limit. The pending queue peaked at one.

Across the nine live observations, median capture-to-model-start,
model-step and model-end-to-precommit times were 211, 386 and 5.8 ms,
respectively. The median publication-lock wait was 0.04 ms. The serial
model step alone exceeded the 200 ms per-output budget in every measured
live step. The UI preserved the archived pair, displayed the measured
gap in `browser/phone-gap.png` and reopened the live Camera view.
`browser/result.json` and `browser/screen-recording/` preserve the run.
The 300-second and 5 FPS gates both **FAIL**. Teardown removed the owned
runtime image, containers and listeners.

### Sustained live acceptance in the hosted browser

The [duration charter](../tests/acceptance/tracking/README.md) now starts
its measurement window when the tracker first reaches live. The
report credits unique post-handoff observations from the original
tracker and measures display age only for browser paints joined to their
actual frame, image and mask. Reaching the end of a timed diagnostic
alone no longer passes the duration charter. The disposable host allows
330 seconds per session to leave time for initialization before the
300-second live window. The production session lifetime and the original
5 Hz offer, capture size, model and temporal limits are unchanged.

`runs/acceptance-tracking-kuJ6e2sd/browser/result.json` recorded one real
CPU run at 640 × 480 and exited with status 1. The worker entered live
and returned four post-handoff observations in 1.68 s, or 2.38 FPS on
this partial window. Three pairs painted with a measured P95 age of
972 ms. After 2.47 s from approval, the source gap reached 662 ms
against its 600 ms limit. The browser preserved the historical pair
and Camera reopened the separate live stream. The short age sample
does not qualify five-minute responsiveness. The live duration and
processed rate gates both failed.

The camera feed now owns the pending camera mailbox, writer thread and
admission calls in `teach_and_find/tracking/feed.py`. The service owns
the durable sessions used by the browser and worker. After this move,
the same Gazebo host passed camera interruption and explicit recovery
in `runs/acceptance-tracking-C2OS1fGw/`. The worker recorded 695 ms
without a source against the 600 ms limit, the browser preserved frame
32, and the operator opened a new SAM preview on frame 34 after resume.
The preview stopped normally and control remained disarmed.

The missing-checkpoint and worker-removal charter also passed in
`runs/acceptance-tracking-Yic0nbW3/`. A missing checkpoint blocked
selection, losing the worker after a real mask preview ended that
session, and explicit worker restart allowed a new preview while the
camera remained active. Both runs released their listener ports,
containers and private image tags.

The final duration repeat after the feed move is in
`runs/acceptance-tracking-gDsHwdiQ/`. The tracker entered live,
published one post-handoff observation in a 0.71 s live window, and
failed at a 699 ms source interval. Chromium painted the seed and
handoff pair. The run recorded zero post-handoff paints before failure,
so it reports no live display-age P95. Camera reopened the live stream,
and teardown released the worker and all resources owned by the run.

### Bootstrap and the research diagnostic

The former short streaming harness could finish successfully while the
worker was still bootstrapping. In
`runs/tracking-layout-bVDvKzlZ/profile-2-diagnostic/`, all 16 polls of
the nine-second window were in bootstrap and no fresh live pair painted.
The runner previously exited zero. The console now labels this phase
**Catching up to live video**, and the harness requires actual fresh live
paint evidence within its observation window. The six-second repeat
`profile-2-nominal-2/` completed the window in bootstrap, painted zero
fresh live pairs and returned a failure after the operator's Stop. A
separate delayed approval run, `profile-2-freshness-gate/`, failed earlier
with a 626 ms first retained frame against the 600 ms gap. Both runs retain
the actual model outputs. The authored fixture does not qualify the Gazebo
or physical gates.

The old report command then threw `IndexError` reading the first live
observation of the retained bootstrap-only run. The corrected command
exports the actual phase counts, recorded duration and available evidence
for both failed and partial runs. It also reproduced the original
120-second report from its archived live observations. Outputs and the
prefixed failure log are in `runs/tracking-layout-bVDvKzlZ/report-*`.

### Separate FP32 memory-layout diagnostic

The isolated CPU replay compared the original approved masks and recorded
frames from the native and Fleet runs. The candidate used the official
PyTorch Conv2d memory-format conversion, preserving tensor values and FP32
dtype. It changed 102 convolution weight strides. Masks on the two
retained clips matched the recorded output pixel for pixel.
[PyTorch CPU memory format](https://pytorch.org/blog/accelerating-pytorch-vision-models-with-channels-last-on-cpu/)
[PyTorch Conv2d memory-format API](https://docs.pytorch.org/docs/stable/generated/torch.nn.utils.convert_conv2d_weight_memory_format.html)

| Socket 0, sixteen physical cores | Median steady step | Slowest step | At or below 200 ms |
| --- | --- | --- | --- |
| Recorded layout before | 253 ms | 414 ms | 0 / 24 |
| Channels-last | 212 ms | 1,299 ms | 8 / 24 |
| Recorded layout after | 271 ms | 930 ms | 0 / 24 |

The timing figure, original per-frame measurements and comparison inputs
are in `runs/tracking-layout-bVDvKzlZ/`. The variation between the
baselines and the slow candidate runs limit the timing inference. The
layout was evaluated only off line and the supported host still loads the
original worker configuration.

A repeat on socket 1 used the same sixteen-thread, before/candidate/after
ordering and the same stored inputs:

| Socket 1, sixteen physical cores | Median steady step | Slowest step | At or below 200 ms |
| --- | --- | --- | --- |
| Recorded layout before | 262 ms | 408 ms | 6 / 24 |
| Channels-last | 209 ms | 643 ms | 8 / 24 |
| Recorded layout after | 216 ms | 497 ms | 4 / 24 |

All replayed masks in that repeat also matched the archived masks. Every configuration exceeded the 200 ms budget on at least one step.
The socket-1 records are under `runs/tracking-layout-bVDvKzlZ/socket1/`.

### Hosted CPU comparison with the original memory layout

The [hosted CPU charter](../tests/acceptance/tracking/README.md#hosted-cpu-thread-comparison)
ran the actual Scout UI, the Gazebo/Hiwonder SDK camera and original FP32
SAM/Cutie in three sequential deployments. The worker was restricted to
physical cores 16–31 on socket 1 in all three cases. The operator pinned a
rendered source, previewed a real SAM mask and approved tracking. The
saved execution profiles and actual Torch provenance agreed on the thread
counts. Each run used profile 3, 640 × 480 source frames, a 5 Hz offer rate,
the same checkpoint hashes, the original memory layout, and the 600 ms
steady source-gap and 1,000 ms result-age limits. Control stayed disarmed.

| Run | Torch threads | Median live model step | Live elapsed | Original observations / paired paints | Terminal guard |
| --- | ---: | ---: | ---: | ---: | --- |
| `d0hHOb0v` | 8 | 443 ms | 3.99 s | 8 / 7 | 716 ms source gap |
| `3e5ey8FH` | 16 | 433 ms | 1.98 s | 4 / 3 | 1,146 ms result age before commit |
| `BqE4lI9G` | 8 | 292 ms | 2.29 s | 7 / 6 | 600.495 ms source gap |

Live model steps ranged from 258 to 613 ms across the three runs. Image
load and mask persistence together stayed below 18 ms for every recorded
live observation. This identifies the original-model step as the dominant
recorded worker cost in these runs. The two eight-thread medians differed
by 151 ms on the shared host. The sixteen-thread setting therefore has no
demonstrated timing advantage here. All three 300-second, 5 FPS acceptance
runs failed. Their partial-window rates were 2.00, 2.02 and 3.06 outputs/s.
The deployment default is eight threads. Compose expands the optional
setting, while the live comparison used the supported native Gazebo host.
The focused tracking suite passed 31 tests. All three test deployments
released their owned simulator resources and listeners.

The separate Fleet lifecycle case ran with `PUPPYPI_TRACKING_THREADS=16`.
`runs/acceptance-matrix-hc7wtbfi/` recorded PASS and exit code 0. In
`runs/acceptance-fleet-sBRiRxIy/`, Admin's managed profile, the original
SAM preview, and the recovered worker under a replacement supervisor
all reported sixteen threads. Scout preserved the CPU slot's exclusivity
and completed explicit Stop. The disposable deployment released its
containers, image tags, network and port listeners. This run qualifies
configuration propagation and lifecycle.

### Original Cutie CPU operator attribution

The [operator charter](../tests/acceptance/tracking/README.md#cpu-operator-attribution-on-saved-scout-frames)
replayed nine native and four Fleet observations with their original
approved SAM seeds. `runs/tracking-operator-profile-uQcggoM2/` retains the
verified source and mask digests, Torch 2.6 profiler reference and hashes,
raw Chrome traces, and separate uninstrumented timings. Eight Torch
threads ran on physical cores 16–31. Named profiler regions call the
original Cutie methods, and operator times use exclusive CPU event time.
[PyTorch 2.6 profiler](https://docs.pytorch.org/docs/2.6/profiler.html)

With the recorded layout, `aten::mkldnn_convolution` accounted for a
median 61–62% of the profiled frame interval in the baseline repeats.
Image encoding, mask prediction and memory read were the main original
model regions. Input preparation before calling Cutie had a median of
about 2 ms. The original mask conversion fell after the model step.
Making per-pixel classes adjacent in memory reduced the median
`aten::argmax` interval from 35.7–36.9 ms to 0.46–0.49 ms. Including
the copy and original object-ID remap, the median interval after
Cutie's step fell from about 36–38 ms to about 1.1–1.3 ms.

| Conv2d layout | Mask input layout | Median uninstrumented step | Slowest step | At or below 200 ms |
| --- | --- | ---: | ---: | ---: |
| Recorded, first | Recorded | 283 ms | 377 ms | 0 / 27 |
| Channels-last | Recorded | 243 ms | 342 ms | 0 / 27 |
| Recorded, repeat | Recorded | 244 ms | 303 ms | 0 / 27 |
| Recorded | Interleaved | 237 ms | 289 ms | 1 / 27 |
| Channels-last | Interleaved | 205 ms | 265 ms | 13 / 27 |

All 260 profiled and uninstrumented masks across this comparison matched
their archived pixels. The layout uses the official PyTorch convolution
memory-format API and retains Cutie's original mask-selection and ID-remap
function. Shared-host drift between the baseline runs limits inference
from the whole-step medians. The profiler localizes the reduction cost,
and the uninstrumented measurements retain the slow steps.

### Hosted result with the combined storage layout

The native Scout duration run `runs/acceptance-tracking-BC7wC0MJ/` used
`PUPPYPI_TRACKING_CPU_LAYOUT=channels_last_interleaved`. The saved
execution profile and the original worker preview agreed on the layout
and eight threads. The operator approved a real SAM mask from the
Gazebo camera in Chromium. The model ran the original FP32 checkpoints
with the same 5 Hz offer rate and existing temporal limits.

The session ran live for 155.44 seconds. It published 466 original live
observations at 3.00/s and Chromium painted 465 exact pairs with zero
unmatched paints. Overall display-age P95 was 983 ms. The final partial
minute measured 1,021 ms P95. The hosted model-step median was 304 ms,
compared with 205 ms in the uninstrumented replay. The scheduler stopped
tracking at an observed 682 ms source gap against the original 600 ms
limit. Scout kept a complete historical pair and reopened the current
Camera view. The 300-second and 5 FPS requirements remain **FAIL**. The
layout remains an explicit experiment and the default uses the recorded
layout. Teardown removed the test simulator resources and listeners.

### Placing the simulator and tracking worker on different sockets

The [CPU placement charter](../tests/acceptance/tracking/README.md#hosted-cpu-placement-comparison)
keeps the combined FP32 layout, eight model threads, the original camera
and checkpoints, and all duration and temporal gates fixed. Scout and
Chromium use physical CPUs 0–15, and the model worker uses physical CPUs
16–31. The test compares Docker's default placement to a restriction on
both the disposable Gazebo and SDK containers. The kernel CPU lists and
cgroup counters are read before and after the browser session.
[Docker CPU constraints](https://docs.docker.com/engine/containers/resource_constraints/#cpu)

In the control `runs/acceptance-tracking-1yY7UOg2/`, both containers could
run on CPUs 0–63. Gazebo and the SDK recorded zero quota-throttled periods.
Scout published 44 live observations at 2.65/s and painted 43 matched
pairs over 16.63 seconds. It stopped at a 620 ms source gap. Display-age
P95 was 1,012 ms. The run directory includes the captured Docker reference
and the actual CPU snapshots.

The first placement attempt `runs/acceptance-tracking-tNcmvJXk/` was
rejected before browser launch. The rootless daemon reported no cpuset
support and the kernel allowed all 64 CPUs despite the requested Docker
flag. The diagnostic switched to Linux task affinity on its owned
containers. The next attempt `runs/acceptance-tracking-WJtr6TRZ/` set
affinity before the renderer had produced a frame. Its end verification
found a mix of masks after simulator startup, so that attempt is excluded
from the placement comparison. The browser harness now applies affinity
after the rendered camera is visible and before pinning the target. It
checks all visible Gazebo and SDK task masks again at teardown.
[Linux scheduler affinity](https://man7.org/linux/man-pages/man2/sched_setaffinity.2.html)

In `runs/acceptance-tracking-w1Yt83Bj/`, the applied and final snapshots
recorded all 357 Gazebo tasks and five SDK tasks on CPUs 0–15, with the
model worker on CPUs 16–31. Gazebo and the SDK added zero quota-throttled
periods between the two snapshots. Scout published 89 observations at
3.33/s over 26.74 seconds, painted 88 matched pairs, and then stopped at
a 616 ms source gap. The render-age P95 was 933 ms and the median model
step was 273 ms. The 300-second and 5 FPS gates both failed.

The repeat control `runs/acceptance-tracking-5iephl9l/` used the same
post-camera snapshot point with normal simulator placement. It returned
3.14 observations/s and a 297 ms median model step, against 2.65/s and
343 ms in the first control. It stopped after 21.98 seconds at a 611 ms
source gap, with 68 matched paints and a 981 ms display-age P95. Neither
container added a quota-throttled period in the repeat. The separated run
recorded the shortest median model step in this comparison. The 46 ms
difference between the two controls quantifies shared-host variation, so
the size of the placement effect remains uncertain. All owned simulator
containers, image tags and listeners were removed after the runs.

### Frozen original Cutie pixel encoder

The [encoder charter](../tests/acceptance/tracking/README.md#original-pixel-encoder-graph-comparison)
compared the pinned eager PixelEncoder, TorchScript freeze, and PyTorch's
additional inference optimization. `runs/tracking-encoder-QV9Ks0F2/`
retains the official PyTorch 2.6 source snapshots and their hashes, the
compiled graphs, captured source IDs, feature checks and full mask replay
results. The original encoder received normalized input captured during
each replay's actual approved seed. The test retained the combined FP32
storage layout, eight threads on CPUs 16–31 and the original Cutie core.
[PyTorch 2.6 TorchScript freezing and inference optimization](https://github.com/pytorch/pytorch/blob/v2.6.0/torch/jit/_freeze.py)

| Encoder | Median live step | Slowest step | At or below 200 ms | Masks with changed pixels |
| --- | ---: | ---: | ---: | ---: |
| Eager, first | 227 ms | 295 ms | 4 / 27 | 0 / 39 |
| Frozen | 185 ms | 280 ms | 17 / 27 | 0 / 39 |
| Inference-optimized | 203 ms | 256 ms | 11 / 27 | 0 / 39 |
| Eager, repeat | 206 ms | 265 ms | 12 / 27 | 0 / 39 |

All checked encoder features kept their shapes and FP32 type. The largest
absolute feature error for freeze was 0.0000125 across the two checked
sources. The inference-optimized graph showed 43 MKLDNN convolution
operators but had a slower median than freeze. Graph preparation took
about 1.26 seconds for freeze in the replay. The results cover the retained
frames and masks, with held-out tracking quality still unverified.

The actual hosted duration charter `runs/acceptance-tracking-zlK4tzEX/`
used `PUPPYPI_TRACKING_CPU_ENCODER=jit_frozen` and the combined FP32 layout.
The verified profile and worker provenance agree on that setting. Graph
preparation took 0.57 seconds at worker startup using the declared shape
fixture. The original core then used the operator-approved SAM mask from
Gazebo. The start and end kernel snapshots kept the simulator and worker on
their separate socket assignments. Neither simulator container added a
quota-throttled period during the observation window.

Scout published 164 real Cutie observations at 3.24/s over 50.62 seconds.
The browser painted 163 matching pairs with no unmatched events and an
overall display-age P95 of 975 ms. The median worker step was 275 ms. The
earlier eager run with separate CPU placement measured 273 ms, so the
replay's model timing improvement did not reproduce on the hosted runs.
The original guard terminated tracking at a 700 ms gap against 600 ms.
The UI kept a valid historical pair and reopened Camera. The 300-second
and 5 FPS criteria still **FAIL**. `eager` remains the default encoder.

The follow-up `hosted-eager-comparison.json` in the encoder experiment
directory replayed the exact 166 hosted observations through the eager
encoder, with the same combined storage layout and original Cutie
processor. Eleven masks differed from the hosted frozen archive, by
one or two pixels each. The first divergence was sequence 186 on
camera frame `3fbb5285-7146-4c78-89a0-8ced5a14648e:269`. The replay report
preserves the input and archived mask digests and links each differing
eager PNG under `hosted-mask-differences/`. The shorter replay's exact
mask agreement did not extend to the hosted sequence, and the frozen
encoder remains an unqualified experiment. The focused tracking suite
passed 33 tests, and the host run's simulator containers, image tag and
listeners were removed.

### Browser session reads while Cutie is running

The previous Observe poll ran once every 250 ms. Each read selected only
the latest result, so the browser could sample at most four distinct
results per second. The original capture and model counters remained
independent of that cap.

The browser now checks the active session every 125 ms and refreshes
the worker overview at most once a second during tracking. One read
cycle can be in flight. Busy ticks are skipped, the request expires
after 2.5 seconds, and leaving the view or changing cadence cancels
its current cycle. A successful status read clears its transport error.
The image and mask still commit together, with one replaceable pending
pair. Neither the model admission rate nor the age and gap limits changed.

The CPU comparison kept the combined FP32 layout, the original eager
encoder, and worker affinity on physical cores 16–31. Host, Chromium,
Gazebo and the SDK used cores 0–15. Kernel snapshots at both ends
observed the requested placement and zero additional quota-throttled
periods for either runtime container.

| Run and browser | Threads | Live seconds | Results/s | Results painted | Model median / P95 | Publish-to-paint P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `S94Kfb7D`, previous | 16 | 3.34 | 3.90 | 9 / 13 | 171 / 573 ms | 236 ms |
| `7rQCDEFy`, previous | 8 | 93.60 | 2.87 | 268 / 269 | 319 / 427 ms | 303 ms |
| `y6Fxe2Zb`, revised | 16 | 3.79 | 2.64 | 9 / 10 | 228 / 1167 ms | 262 ms |
| `eGYTLRjr`, revised | 16 | 10.39 | 3.66 | 37 / 38 | 216 / 460 ms | 195 ms |

Run IDs refer to `runs/acceptance-tracking-<id>/`. The first two runs
stopped at measured gaps of 645 and 661 ms against the 600 ms limit.
The third run failed on a result already 1,402 ms old before commit,
against its 1,000 ms limit. The fourth stopped at a gap of 618 ms.
Its live window recorded 83 successful browser session reads with a
125 ms median interval and 10 overview reads. Capture-to-paint P95
was 871 ms for the 37 complete pairs. All four runs retained paired
historical evidence and reopened Camera. The latest run confirms that
browser status reads can exceed the previous 4 Hz cap. The different
source sequences and model service times limit comparison of paint
latency across runs. The 300 seconds at 5 FPS gate remains **FAIL**.

### OpenMP thread binding on the CPU worker

The [thread binding charter](../tests/acceptance/tracking/README.md#openmp-task-binding-on-retained-scout-inputs)
used the original FP32 SAM 2.1 and Cutie checkpoints, the existing
channels-last and interleaved storage layout, and the same 16 physical
cores in all four processes. It replayed the exact approved seeds and
ordered image bytes from the native `d16d1f793b1d` and Fleet
`B8zdXA26` runs. Each condition ran four repeats over both clips.

| OpenMP setting | Live step median | Slowest | Steps at or below 200 ms |
| --- | ---: | ---: | ---: |
| Unbound baseline | 159 ms | 256 ms | 22 / 24 |
| Close binding to hardware threads | 152 ms | 188 ms | 24 / 24 |
| Close binding with passive waits | 399 ms | 525 ms | 0 / 24 |
| Unbound repeat | 182 ms | 221 ms | 19 / 24 |

All 160 masks matched the archived result for their own input, including
the seeds and initial handoff. Passive waits recorded about 15,331
voluntary context switches per live step at the median. Close binding
alone recorded 12. The unbound controls drifted, so these measurements
establish the observed offline timings and exact mask comparison for
this sample. The JSON in `runs/tracking-openmp-q2DqGB7Q/` preserves
frame hashes, worker task masks and both clip results.
[GNU OpenMP thread binding](https://gcc.gnu.org/onlinedocs/libgomp/OMP_005fPROC_005fBIND.html)
[GNU OpenMP wait policy](https://gcc.gnu.org/onlinedocs/libgomp/OMP_005fWAIT_005fPOLICY.html)

The hosted placement check now captures every worker task's allowed CPU
list after its ready heartbeat. In the bound run the leader reported CPU
16 while the worker's tasks covered CPUs 16–31. The read-only overlap
probe in `runs/acceptance-tracking-14ef0ea45fb6/cpu-overlap-rejection.json`
requested CPU 31 for the simulator along with its own cores. The check
rejected it before changing any task affinity.

| Hosted condition | Live window | Original results/s | Displayed pairs | Capture-to-paint P95 | Model step median / P95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Close binding, `14ef0ea45fb6` | 300.00 s | 4.77 | 1,430 | 721 ms | 187 / 227 ms |
| Unbound, `a9876c096f29` | 4.33 s | 3.70 | 15 | 768 ms | 166 / 722 ms |

Both hosted runs kept the original 640 × 480 and 5 Hz offer, original
Cutie processor, FP32 layout, and 600 ms source-gap and 1,000 ms age
limits. Gazebo and the SDK remained on physical CPUs 0–15. The model
worker used CPUs 16–31. The unbound control stopped at a 643 ms
source gap. The bound run completed the full window and met the
display-age criterion. It published 1,431 eligible results and stopped
normally on operator request. The live queue peaked at one and the
stream recorded 70 replaced pending frames by the final snapshot. The
5 FPS gate remains **FAIL**. A short offline mask comparison and
one hosted run per condition leave repeatability and broader quality
unverified. The default worker settings are unchanged.

The two matrix logs, per-minute plot and browser video are retained
under `runs/tracking-openmp-hosted-uWA071oo/` and the bound run's
`browser/screen-recording/`. Teardown returned zero in both hosted runs.

### Rechecking source replacements and OpenMP spin count

Recounting the five-minute bound run from its immutable observation
records found 63 admitted frames skipped inside the credited live
window. In 36 cases the selected later source entered the inbox while
the preceding original Cutie step was still executing. In 15 cases it
entered between inference completion and the precommit publication
stamp, and in 12 it entered after that stamp. This joins timestamps of
the retained source and preceding result. The replaced rows have no
retained timestamps. The diagnostic does not infer their individual
timing or change the run's original 4.77 FPS verdict.

The [spin count charter](../tests/acceptance/tracking/README.md#openmp-spin-count-on-retained-hosted-frames)
replayed the first 48 saved observations from that hosted run
and the existing Fleet clip. Each configuration used 16 physical cores,
the original FP32 model, both approved masks and two repeats. The
comparison in `runs/tracking-openmp-spin-RCqdDofV/` verified the ordered
input identities and all 416 output masks against the retained results.

| Close binding spin count | Median model step | P95 | Steps at or below 200 ms |
| --- | ---: | ---: | ---: |
| Unset, first | 181 ms | 236 ms | 66 / 96 |
| 1,000,000 | 151 ms | 203 ms | 91 / 96 |
| 10,000,000 | 156 ms | 209 ms | 87 / 96 |
| Unset, repeat | 157 ms | 211 ms | 88 / 96 |

The second unset run was faster than the first. The difference between
it and the best candidate is smaller than the drift between unset
runs. The hosted experiment used the one-million setting only on the
owned worker and checked its actual environment and task masks.
[GNU OpenMP spin count](https://gcc.gnu.org/onlinedocs/libgomp/GOMP_005fSPINCOUNT.html)

The hosted run `runs/acceptance-tracking-3926dab1467e/` used the
one-million spin setting and completed the real 300-second window.
It published 1,408 eligible observations (4.69/s) and Chromium painted
all 1,408 pairs, with capture-to-paint P95 of 702 ms. The original
worker measured 190 ms median and 232 ms P95 per step. The previous
Close-only hosted run measured 4.77/s. Both met the duration and
display-age criteria but failed the 5 FPS criterion.

The new report classified 83 skipped admissions in the live window.
For 52 of those, the next selected source was already in the inbox
during the preceding model step. The live pending queue peaked at
one. The browser's normal Stop closed the session and the launcher
reported teardown exit 0. The spin count remains a benchmark setting.

### Validation and bounding boxes for stored masks

The [mask evidence charter](../tests/acceptance/tracking/README.md#binary-mask-geometry-and-evidence-cost)
compared 1,433 actual Cutie observations from the hosted
`14ef0ea45fb6` run, representing 557 distinct stored mask PNGs. The
test verified the archived masks by SHA-256 and compared the old and new
half-open extents against the stored boxes. Every box agreed.
Additional regression inputs covered empty masks, odd raster sizes
and the rejection of a nonbinary value.

The original implementation materialized membership and coordinate
arrays across the raster. A maximum check now validates the unsigned
binary data, and OpenCV calculates the bounding rectangle from the
same foreground pixels. The paired archive diagnostic in
`runs/tracking-mask-geometry-r2z8jia9/` measured 1.59 ms median
and 2.53 ms P95 for validation and extent before the change, and
0.057 ms median and 0.262 ms P95 after. PNG encoding, storage and
model execution remain outside that timing.
[OpenCV bounding rectangle](https://docs.opencv.org/4.x/d3/dc0/group__imgproc__shape.html)

The hosted repeat `runs/acceptance-tracking-24a6d1f6d551/` used the
same 16-core Close-binding profile as `14ef0ea45fb6`. It completed
300 seconds at 4.82 results/s, with 1,447 eligible original results and
1,446 matched browser paints. Capture-to-paint P95 was 706 ms.
Median inference-to-publication-stamp time was 2.32 ms, compared
with 4.41 ms in the reference run. These separate runs do not
isolate the timing difference from shared-host variation. The
5 FPS gate remains **FAIL**.

The archive audit checked all 1,449 observations, 383 unique mask
PNGs and 791 unique source PNGs. File digests, binary mask pixels,
stored dimensions, foreground counts and reported extents agreed.
The runtime closed by Stop and teardown returned zero. See the
`mask-archive-audit.json` receipt and `browser/result.json`.

### Live source admission and worker service time

The retained `24a6d1f6d551` handoff completed on sequence 6 and the last
credited result used sequence 1,499. The intervening sequence range
contained 1,493 distinct admissions. The worker skipped 46 of those,
leaving 1,447 credited results. This accounts for the sequence range
between the two processed frames. Some other admissions can already be
queued when the clock starts, or arrive before the clock ends and
finish outside it.

In that run, the median and P95 from claim completion through the
precommit publication stamp were 194 and 236 ms. When the new input was
already admitted at the previous publication, the median and P95 to
complete the next claim were 5.7 and 10.3 ms over 1,267 transitions.
For transitions that waited for further admission the median time
from its stamp to claim completion was 32 ms over 179 transitions.
These are observed adjacent stages, with the publication stamp preceding
the commit. A periodic producer at 5 Hz gives 200 ms between nominal
admissions, and spare worker capacity must also absorb scheduling jitter.

The isolated read check `runs/tracking-storage-reads-75g7hvhl/` used a
copy of the actual SQLite evidence. Closing and opening the store for
each read took about 0.59 to 0.65 ms median, versus about 0.009 ms with
connection reuse. This check isolates a read without a live writer.
The worker in those runs opened and closed its connection per iteration.

The new [admission charter](../tests/acceptance/tracking/README.md#camera-admissions-inside-the-live-measurement-window)
uses the original browser status requests to bracket admitted-frame counts
at the actual 300-second boundaries. It accepts only same-generation
snapshots whose complete request interval is on the relevant side of the
boundary. A missing bound is reported as unavailable. The harness reads
once after the cutoff to complete the bracket. Its original publication and
paint clocks still delimit acceptance.

The rebuilt Scout run `runs/acceptance-tracking-688bb94d1a84/` completed
300 seconds. The same-generation counter brackets place the number of
distinct source admissions between **1,490 and 1,492** during that period.
Even allowing two admitted inputs carried into the window, this
observed input count is below the 1,500 results required. The final
live snapshot also recorded eight repeated source IDs across the session.
That counter spans startup and live. The current feed waits one period
from each actual mailbox take, so wake and mailbox delays can accumulate.
The counter bracket does not attribute the admission deficit to an
individual delay or duplicate.

The original FP32 Cutie emitted **1,417 live results (4.72 FPS)**. The
credited sequence range skipped 73 earlier admissions. In 54 cases the
next selected input was stamped while the preceding inference was still
running. The replaced inputs' own admission times remain unknown.
Median model time was 187 ms and P95 was 233 ms. Chromium painted
1,415 matched pairs and capture-to-paint P95 was 727 ms. The 5 FPS
criterion alone failed. The run preserved a peak of one pending frame,
closed the stream with a successful Stop, and released the owned
resources. The Gazebo and SDK cgroups on CPUs 0–15 recorded no extra
throttled periods. The worker's task affinity covered CPUs 16–31.

`duration-verification.json` independently joined the credited SQLite
records to the browser paints and checked the SHA-256 of all 841 unique
source PNGs and 58 unique mask PNGs referenced by those records. See
also `browser/result.json` for the exact boundary requests.

A candidate experiment would anchor profile 3's 5 Hz takes to
200 ms monotonic slots, use the current latest pending source, and
skip expired slots without catch-up or an extra write backlog. Near a
boundary, successive takes can be closer than the current full 200 ms
cooldown, so the experiment changes input sampling even at the same
nominal rate. Record the occupied, missed and duplicate-source slots,
retain the source-gap and age gates, and compare paired model quality
on the resulting sequences under a separate charter. Treat the input
clock and inference capacity as separate gates. This candidate awaits
approval.

### Live cadence and result-age accounting

The next default-host baseline in
`runs/acceptance-tracking-5b90c4025315/` failed at an observed 609 ms
source gap. Nine original observations were available over 4.03 live
seconds and eight complete image/mask pairs painted. The live rate was
2.23/s and the paired sample's paint age P95 was 979 ms.

The December 5 default eight-thread repeat
`runs/acceptance-tracking-9b0d0c85b698/` also failed. The browser's
tracking wait ended after 2.53 seconds and contained a 1.62-second live
window. The last original observation used source frame 42 at admission
19. The newest offered input was source frame 46 at admission 22 in the
same camera session. The capture stamps in SQLite put them 711 ms
apart against the unchanged 600 ms limit. The actual operator view
reported `TRACKING_FRAME_GAP`. The pending peak stayed at one.
Three measured live model attempts had a 446 ms median wall time.
The retained evidence does not isolate the effects of scheduling, camera
cadence, and inference time. The 300-second and 5 FPS gates both failed.
See `browser/result.json` and the source join in
`runs/hosted-acceptance-review-1zol8kh9/tracking-source-gap.json`.

Two retained runs also revealed a reporting error. The old report counted
the final result kept for historical inspection after a `TRACKING_RESULT_STALE`
failure. The revised report keeps those model attempts and any exact historical
paints, and withholds live credit. Recounting `y6Fxe2Zb` gives 9 live outputs
from 10 attempts. Recounting `3e5ey8FH` gives 3 from 4. Both original
failure verdicts and artifacts remain intact. The fresh-count result in
`5b90c4025315` stays at 9. The synthetic after-commit regression verifies
that even a result with a timely precommit timestamp receives no live credit
when the host records a terminal postcommit overrun.

The three [hosted timing trials](../tests/acceptance/tracking/README.md#measure-the-hosted-worker-before-changing-model-or-sampling)
used the same original FP32 SAM/Cutie source revisions and weights. Gazebo
and the SDK were on CPUs 0–15, the worker was on CPUs 16–31, and the host
retained its normal CPU mask. The two simulator containers reported zero
additional quota-throttled periods in each trial. The offer rate remained
5 Hz, with the 600 ms source-gap limit and one-second result limit.

| Run | CPU layout and Torch threads | Live elapsed / rate | Model wall median / P95 | Terminal limit |
| --- | --- | --- | --- | --- |
| `154d007b60f0` | Recorded, 8 | 3.61 s / 2.77 FPS | 330 / 373 ms | 636 ms source gap |
| `055947a3302c` | Channels-last and interleaved masks, 8 | 4.34 s / 3.22 FPS | 265 / 379 ms | 623 ms source gap |
| `4a7865a12e4a` | Channels-last and interleaved masks, 16 | Live was never reached | 1,011 ms for the handoff attempt | 1,215 ms result age before commit |

For the two live runs, median capture-to-admission stamps were 89 and
172 ms, admission-to-claim intervals were 151 and 109 ms, and the time
from inference end to the publication stamp was about 6 ms. The median
ratio of process CPU time to wall time was about 7.9 cores' worth of CPU
time in each eight-thread run. That includes the worker's concurrent
threads. These were single hosted runs on a shared
machine, with different actual sampled frame sequences. The lower median
at eight threads is an observed difference for those runs. Even that median
exceeds the 200 ms per-result budget, and the duration and 5 FPS gates remain
**FAIL**. The production layout remains recorded.

The combined evidence is `runs/acceptance-matrix-jpy5vqeq/paired-cpu-results.json`.
It recalculates the three reports from immutable recordings and includes the
seed and handoff timings separately. `browser/phone-gap.png` in the
eight-thread layout repeat shows the retained image/mask and actual 623 ms
failure against 600 ms.

The camera-gap journey `runs/acceptance-tracking-HSayyM0N/` passed the
browser transport and camera recovery checks. Playwright stalled the
browser's status read while an independent request confirmed the real
host and original worker remained healthy. The timeout appeared about
2.95 seconds after the test attempted to open tracking. Selection
recovered on the same page after removing the stall. After the approved
preview reached live inference, the test suspended Gazebo. Scout reported
a result age of 1,074 ms against 1,000 ms and retained the matching image
and mask. It blocked stale selection and enabled the new target after
Gazebo resumed. The operator opened a real second SAM preview and
stopped it from Scout. Motion remained disarmed with zero acknowledged.

The current timing build passed the same interruption journey in
`runs/acceptance-tracking-f5a81894aeff/` and
`runs/acceptance-tracking-0366400bf62e/`. In the final repeat, Chromium
showed a status-request timeout after 2.89 seconds and recovered on the same
page. Suspending Gazebo then produced a 635 ms no-next-source gap against
600 ms. The visible historical pair retained its exact frame, image and
mask IDs. The next SAM preview succeeded after the camera resumed, Stop
closed the second session and the simulator remained disarmed. This passes
the interruption and recovery charter. The sustained timing gate remains
open.
The screenshots and exact frame IDs are in `browser/camera-gap.json`
and its sibling PNGs.

## Tracking Stop with a lost acknowledgement

The [Stop charter](../tests/acceptance/tracking/README.md#stop-acknowledgement-loss)
first saved a real Cutie observation from Gazebo through Scout. In
`runs/acceptance-tracking-334723c2faf6/`, the host accepted Stop,
closed the frame stream and incremented its generation. Chromium still
showed Running after 4.5 seconds while the real acknowledgement was held.

Scout now freezes the paired view on Stop and checks the same session
without renewing its lease. A confirmed terminal generation cancels the
outstanding browser request. If the request fails while the host still
reports an active session, Scout shows the uncertainty and allows an
explicit retry. The intent persists when moving between Camera and
Tracking in the same document. A late acknowledgement or status read
cannot replace a newer terminal generation.

The intermediate run `runs/acceptance-tracking-f6ce57b9e92a/`
recorded a real host acknowledgement in 39 ms and reconciled the held
response through polling in 2,988 ms. It also dropped a Stop before
delivery, went to Camera and returned while the preview was still open.
The SQLite lease and anchor deadline stayed unchanged through the
preview's expiry. A separate operator retry ended the next real preview
with one generation increment.

With read-only checks active during the Stop request, the repeat in
`runs/acceptance-tracking-69e1410d1a1b/` measured 33 ms to the real
host reply and 130 ms until Scout showed Stopped while that reply
remained withheld. The same frame and mask stayed visible and no new
paint was credited after Stop. The dropped-request and explicit-retry
stages passed again. The final matrix also passed
`tracking-camera-gap` at `runs/acceptance-tracking-eb0d26795c88/`.
The preceding camera-gap attempt `a0caf4063218` failed before
fault injection at a naturally occurring 607 ms live source gap.
All of these charters released their owned runtime resources.

The duration runs `runs/acceptance-tracking-d16d1f793b1d/` and
`runs/acceptance-tracking-69bb50d0b459/` still **FAIL**. At the
unchanged 5 Hz offer, the original CPU Cutie emitted 2.23/s and 1.96/s
in 1.79 and 1.02 live seconds. Median model steps took 386 and 476 ms.
Source gaps of 664 and 734 ms exceeded the 600 ms limit. The
browser acknowledgement repair did not change model execution,
admission cadence or these acceptance thresholds.

## Retry a stopped session's original evidence

The [archive recovery charter](../tests/acceptance/tracking/README.md#retry-the-same-saved-tracking-evidence)
uses the native Scout app, SDK-backed Gazebo camera, original SAM/Cutie CPU
worker, and Chromium at 900 × 420. It interrupts a real browser image
request after a complete live pair has been painted. The source and model
continue normally until the operator uses Stop. In the stopped session's
isolated archive the charter temporarily moves the final observation's PNG.
It visits Camera, returns to Tracking, and checks the actual HTTP rejection.
The charter restores the exact PNG and verifies its SHA-256 through the
authenticated evidence route before testing the in-place retry.

The baseline `runs/acceptance-tracking-511e11ef932b/` kept observation 9
painted during the interrupted transfer and advanced to stopped generation
2. The browser received HTTP 422 and the host reported `EVIDENCE_MISSING`
when the file was absent. The charter failed after restoration because
Scout offered no way to retry observation 10 from the error screen.

Scout now offers **Retry image** on a terminal session when the failed
download, decode or presentation deadline still refers to the current
observation's generation, sequence, frame, image and mask. Retry uses the
existing single active transfer and one pending slot. The rendered view
changes only after both assets decode and compose. The action cannot start
model work or renew the lease.

The rebuilt run `runs/acceptance-tracking-972c969ea0c5/` **passed**.
Observation 9 remained painted during the interrupted fetch. Stop closed
the stream. Chromium received the genuine missing-image rejection for
observation 10, then painted that exact image and mask after **Retry image**.
The API still reported the same stopped generation, zero pending frames and
disarmed control. See `browser/evidence-retry.json`,
`browser/historical-image-missing.png` and `browser/historical-pair-restored.png`
in that run. The same build passed the Stop acknowledgement charter in
`runs/acceptance-tracking-b19e3fe98a84/` and all twelve browser
presentation regression checks. Both native runs tore down their owned
Gazebo sessions and listeners. Sustained 5 FPS and physical-device
acceptance remain open.

## Camera interruption and explicit recovery

The [camera interruption charter](../tests/acceptance/tracking/README.md#camera-interruption-while-tracking)
uses the native SDK-backed Gazebo room and original SAM/Cutie CPU worker.
In Chromium at 900 × 420, the operator opened Observe, approved a real
SAM mask, then the runner suspended only the owned Gazebo server after
Cutie published a live observation. Scout and the worker stayed running.
The browser compared its displayed image/mask identifiers with the
published records. No real robot or motion command was involved.

The first run, `runs/acceptance-tracking-OY6QfpkO/`, stopped after
646 ms without another source against the 600 ms limit. Its screenshot
showed that the scrolled task rail hid the error and recovery action.
During reselection, an empty camera pane was labelled as live. In the
next iteration, `runs/acceptance-tracking-NIQvpquh/`, both the error
and **New target** were visible above the camera, but the task rail
could still hide **Select target**. The final layout keeps both actions
beside the camera and labels retained imagery as waiting for a fresh
displayed frame.

In `runs/acceptance-tracking-FINF9DUw/`, the final build stopped after
985 ms without another source against the same 600 ms guard. Both the
error and **New target** were visible without scrolling. **Select target**
was visible and disabled with a stale image. Resuming Gazebo advanced
the source from frame 32 to frame 33. An explicit selection on frame 33
produced a new SAM preview. Stop ended that new session, the original
session remained failed, and Scout reported disarmed controls and a
zero acknowledgement. The paired artifact and the three viewport
screenshots are under `browser/`. These checks qualify software
failure and recovery on that run. In that build, the preview confirmation
button still required task-rail scrolling at this viewport height.

A separate run, `runs/acceptance-tracking-8YvDtil0/`, failed the
original single-code expectation because the in-flight result reached
the existing age guard first. It latched `TRACKING_RESULT_STALE` and
did not restart tracking. The worker now records whether the age
comparison failed before or after commit, along with the observed age
and configured limit. The browser test checks those values when that
guard wins. The targeted worker regression covers the measured
before-commit path. The final native run exercised the missing-source
guard. The acceptance changes preserve the existing temporal limits.

The final build also passed all five stages of the
[worker availability charter](../tests/acceptance/tracking/README.md#missing-checkpoint-and-worker-removal)
in `runs/acceptance-tracking-gncrpdKN/`. The original worker failed with
an empty checkpoint directory, then recovered with its installed weights.
Removing it after a real preview ended the session. Restarting it made a
new explicit selection possible. Cleanup verification found no owned
Gazebo or SDK containers, per-run runtime image tags, or listeners on the
dedicated tracking test ports.

## Landscape target selection, approval and delayed review

The [landscape charter](../tests/acceptance/tracking/README.md#landscape-selection-and-approval)
ran Scout with native Gazebo RGB, the SDK-backed simulation and original
SAM/Cutie on CPU. The camera stayed stationary. Chromium sent touch input
for the prompt box, candidate selection, approval and Stop. The test
compared the actual requests and saved observations to the source frame,
selected mask and model revision.

The baseline in `runs/acceptance-tracking-1nH19YDS/` placed Preview
model mask at y=461.5 in a 375 px viewport. A later run with the action
at the camera still reproduced a test input problem: an instantaneous
one-step DevTools touch drag suppressed Chromium's subsequent click.
The same event sequence occurred with a plain HTML button and no Scout
code. The hosted scenario now dispatches a continuous ten-step touch
drag, and its event trace records the browser's resulting touch clicks.
The intermediate real run `acceptance-tracking-IAvJHWld` reached SAM
and Cutie, exposed clipped mask choices at 667 × 375, and hit the existing
initial gap after reviewing both viewports on the same anchor.

The frozen image keeps its whole-frame fit. Preview and approval now
live beside that image, Camera and Stop share the top of the task pane,
and the actual candidate thumbnails sit above the prompt tools.
Prompt tools own their presentation and operator callbacks. The tracking
console owns the request, source/readiness and approval state.

The final run, `runs/acceptance-tracking-HEfE40kt/`, used independent
frames for each viewport. Both review screens showed all three mask
choices and both 44 px primary-region actions without scrolling. The
fitted image measured 264 × 198 px at 667 × 375 and approximately
351 × 263 px at 900 × 420. At both sizes a touch-drawn box reached the
matching frozen frame, the operator chose candidate 1 over the proposed
candidate 3, and Cutie published its initialization on the pinned source
before Scout acknowledged Stop. The API evidence records zero-based
candidate indices. See `browser/landscape-667-review.png`,
`browser/landscape-900-review.png` and `browser/landscape-preview.json`.

In the separate delayed-review case the camera advanced while the
operator kept the same frozen mask. The handoff rejected the newest
source at **4,871 ms** against the unchanged **4,000 ms** profile 3
limit. The worker persisted that actual comparison, Scout displayed
both numbers and kept **New target** visible. This was an expected
rejection with a preserved artifact in `browser/delayed-review-gap.png`.
The result qualifies these browser journeys with a Gazebo source.
The sustained 5 FPS gate and physical-device touch acceptance remain open.

The same build passed a camera interruption and explicit restart of
selection in `runs/acceptance-tracking-9EXWy3uw/`. It also passed worker
checkpoint failure, removal and replacement in
`runs/acceptance-tracking-wMzhLkTR/`.

## Fleet camera loss at tracking approval

The [source-restart charter](../tests/acceptance/fleet/perception/tracking.md#camera-source-restart-during-mask-review)
uses the Fleet, Admin and tracking Compose layers with three original
SDK-backed Gazebo simulators. Scout and Admin have separate paired browser
contexts. The browser pins a real Bravo RGB frame and obtains a SAM mask,
then stops only Bravo's simulator through Admin while the preview is
waiting for approval.

In `runs/acceptance-fleet-oARp0hjp/`, the camera became unavailable
while the tracking worker stayed running. Scout left **Track this object**
enabled, returned HTTP 202 after the operator clicked it, and entered
`start_pending`. The worker initialized Cutie on the frozen image and
then hit `TRACKING_INPUT_STALE`. The saved initialization observation
and the accepted request establish an admission failure. Restart restored
both the camera and the ability to request a fresh preview.

Scout now gates approval on a fresh frame from the same camera session.
The HTTP entry point verifies an available, timestamped live source and
passes its camera identity to the tracking service before changing the
preview state. The service compares both camera and session identifiers
against the stored anchor. Existing preview pixels remain available for
review. The same session identity check guards the frame feed. This is an
admission check for starting the existing tracker. The SAM/Cutie execution,
temporal profile and model limits are unchanged.

The rebuilt run at `runs/acceptance-fleet-fJs6Kg5N/` passed. The
preview stayed visible with approval disabled. An independent request
from the paired Scout session returned HTTP 503 with
`TRACKING_CAMERA_UNAVAILABLE`. The old session had zero observations
and expired during the restart. Bravo returned on a different camera
session, required an explicit New target, and produced a new SAM mask.
Alpha advanced from frame 376 to frame 395 in the same camera session
while Bravo was unavailable. Both robots remained disarmed. The
screenshots and request results are in `tracking-source-offline.png`,
`tracking-source-replacement.png`, and `tracking-source-restart.json`.

The complete Fleet tracking lifecycle rerun at
`runs/acceptance-fleet-qvMfzMq2/` passed all eight stages after this
change. It transferred the worker slot between tracking and registration,
removed and restarted a real worker, matched a tracked frame and mask
painted in Scout to the persisted Cutie observation, stopped the worker
from Admin, and verified worker exit when the host supervisor died.
Both test ports closed and the owned Compose resources were removed.

## Tracking process, runner and evidence boundaries

`teach_and_find.tracking.worker` remains the process entry point for
both native and Fleet runs. It owns process locks, heartbeat, startup
and shutdown. The model/session state machine now lives in
`tracking/runner.py`. The evidence module owns frame records and the
mask PNG codec. The HTTP router reads the same codec without loading
the runner, model adapter or Torch. Session and frame admission rules
remain in the existing service and feed.

The code move preserved the runner body and the three evidence
functions by Python AST comparison. Re-encoding 58 unique original
Cutie masks from `acceptance-tracking-688bb94d1a84` produced the exact
archived PNG bytes and SHA-256 values in every case.
[Migration evidence](research/2026-12-15-evidence/acceptance/tracking/tracking-boundaries-2e0rdxyc/)

The rebuilt [native matrix](research/2026-12-15-evidence/acceptance/matrix/matrix-neqgk_ab/matrix.json)
passed five browser journeys with the original SAM/Cutie worker and
Gazebo. It exercised missing checkpoints and worker restart, archived
image retry, camera interruption and explicit recovery, Stop response
loss, and landscape selection with delayed-review rejection. The
five-minute throughput gate remains separate.

The [Fleet Compose matrix](research/2026-12-15-evidence/acceptance/matrix/matrix-6a977viv/matrix.json)
passed all eleven steps of the managed tracking journey. Admin
transferred the model slot to registration and back, recovered an
actual worker loss and supervisor replacement, and released the
worker again. Scout matched a live Cutie paint to its stored observation
after a fresh preview on Alpha. The deployed hashes of all four
tracking modules matched the worktree in both matrices. The final scan
found no owned containers, networks, image tags, listeners or management
sockets. [Verification receipt](research/2026-12-15-evidence/acceptance/tracking/tracking-boundaries-2e0rdxyc/verification.json)

### December 5 native lifecycle and source-window repeat

The current native matrix `runs/acceptance-matrix-ytg0x3tl/` produced six
verified passes using the real Gazebo app and original CPU workers.

| Case | Observed result |
| --- | --- |
| Tracking availability | The worker exited when its checkpoint was missing. After restoration, SAM produced an actual preview. Removing the worker made the existing preview fail with `TRACKING_WORKER_UNAVAILABLE`. An explicit restart produced a new preview in the same browser. |
| Camera interruption | The browser recovered its status request without reloading. Separate Gazebo suspension produced a 901 ms source gap against 600 ms, preserving the last complete image and mask. The resumed source supported a new preview. |
| Historical image retry | The running browser kept observation 12 during a transfer failure. Stop closed with observation 14, whose archived image was then temporarily unavailable. Retry after restoring the original PNG painted that exact final image and mask, with the session still stopped. |
| Landscape preview | Both widths approved an alternate mask for the same pinned SAM source frame. The deliberately delayed review failed with `TRACKING_INITIAL_GAP` and did not produce a seed. |
| Stop acknowledgement | With the response held, the browser reconciled the host's `stopped` state in 208 ms. The separate dropped Stop case preserved expiry and the explicit Stop retry closed the session. |
| Vision source window | The live source conflict rejected Analyze with HTTP 409 and `CAPTURE_CONFLICT`. After that frame left the live cache, the original CPU worker processed twelve frames and saved the exact painted frame selected as the final input. |

Every deployment and teardown receipt verified. These cases exercise
setup, integrity, recovery and UI on the fingerprinted builds. The
separate 300-second, 5 FPS Tracking duration gate remains **FAIL**.

### Tracking worker storage reuse in the hosted duration case

The inference thread keeps one `EvidenceStore` across healthy ticks. Each
write retains its own transaction and generation check. A tick that raises
or leaks an open transaction closes that connection before recording the
fault on the independent administrative connection. The next tick opens
a new connection. Heartbeat writes still use their own connection. The
runner reads the stream phase directly for its scheduler and publication
checks. The browser still receives the full stream diagnostics, including
queue metrics. The model, frame admission cooldown and Stop contract
retain their existing behavior.

The first hosted run, `runs/acceptance-tracking-d01478a97282/`, used the
native Gazebo app, Chromium, the original profile 3 CPU models, 16 worker
threads on CPUs 16–31 with close binding, and the simulator on CPUs 0–15.
The browser reviewed the SAM mask and painted ten exact live image and
mask pairs before the session failed at 3.34 seconds live. Original Cutie
step 20 took 864 ms. That source was 1,101 ms old at the precommit freshness
check against the 1,000 ms limit. The publication lock wait on that step
was under 1 ms. The late output was retained as historical evidence and
excluded from live cadence. Ten paints in this short window had a P95 of
876 ms. The 300-second duration case failed and owned teardown returned
zero. The trace identifies the stage where the deadline was exceeded.
The cause of the long Cutie step remains unknown.

[Browser trace](research/2026-12-15-evidence/acceptance/tracking/tracking-d01478a97282/browser/result.json)
[Matrix receipt](research/2026-12-15-evidence/acceptance/matrix/matrix-3l47s9vf/matrix.json)

A repeat with the same configuration reached 99.29 live seconds. It
published 456 fresh results at 4.59 FPS, and Chromium painted all 456
with a capture-to-paint P95 of 750 ms. The pending queue peaked at one.
Across 457 live attempts the model median was 190 ms and P95 was 259 ms.
The two final attempts took 520 and 605 ms. The last source was already
249 ms old at the admission stamp and waited another 189 ms until the
claim completed. The freshness check rejected it at 1,054 ms before
commit. Publication lock wait for the final attempt was under 1 ms.
The simulator and SDK reported no additional quota throttling between
the recorded snapshots. This repeat also failed the duration target,
and owned teardown returned zero.

For the repeat, fully bracketed status reads showed 10 and 11 admissions
on either side of the first live publication. The closed stream stopped
its counter at 501. The incomplete interval through closure therefore
had 490–491 admissions and 456 fresh outputs. This stopped-stream tally
is separate from the 300-second admission measure. The worker can lose
fresh outputs even when the camera continues supplying frames and the
queue remains bounded.

[Repeat browser trace](research/2026-12-15-evidence/acceptance/tracking/tracking-0f8f7dfc98fa/browser/result.json.gz)
[Repeat matrix receipt](research/2026-12-15-evidence/acceptance/matrix/matrix-y2nselr5/matrix.json)

The same worker change passed three more hosted browser journeys. A
missing checkpoint prevented startup, and restoration enabled a genuine
SAM preview. A camera interruption surfaced a 793 ms source gap against
600 ms, preserved the paired frame and mask, and allowed explicit
selection after resuming Gazebo. The Stop journey covered both a held
reply and a dropped request, and reconciled the actual terminal session
after a later Stop. The matrix verified the deployment and teardown
receipts for all three cases.

[Lifecycle matrix receipt](research/2026-12-15-evidence/acceptance/matrix/matrix-yfkra8sl/matrix.json)

The next rollback-journal duration run stopped at 65.31 seconds with
`TRACKING_STORAGE_BUSY`. Chromium painted 304 pairs at 4.65 FPS with a
P95 age of 703 ms. The persisted error identified `SQLITE_BUSY` and did
not distinguish the caller at that time. The worker and camera feed now
log and retain their original fault code and the function where SQLite
raised. The browser freshness notice also describes the source frame's
age and whether the check took place before or after saving the result.
The new notice was present in the built bundle for the 65-second run.

[Rollback duration trace](research/2026-12-15-evidence/acceptance/tracking/tracking-4991d6338eee/browser/result.json.gz)

The [contention charter](../tests/acceptance/tracking/README.md#sqlite-contention-during-a-hosted-tracking-session)
compared two more disposable native deployments using SQLite 3.53.1.

| Journal and held lock | Original hosted app evidence |
| --- | --- |
| Rollback, 350 ms read transaction | The original and independent readers both saw sequence 31. The host logged `SQLITE_BUSY` from the camera feed's `publish`. The browser's terminal error was `TRACKING_FRAME_GAP` at 647 ms against the 600 ms limit. |
| WAL, 350 ms read transaction | The original reader retained sequence 29 while the independent reader saw sequence 30 commit. |
| WAL, 350 ms write reservation | The host logged contention in camera `publish` and the worker logged contention in inference `_publish`. The stored terminal fault came from inference and the browser showed `TRACKING_STORAGE_BUSY`. |

Both browsers returned from the historical tracking view to Camera and
both owned deployments cleaned up. These deliberately injected cases
verify the lock paths and error attribution. The spontaneous 65-second
failure has no recorded owner of the competing lock. The native default
journal mode remains unchanged. Fleet continues to use its existing WAL
overlay for the local tracking store.

[Read transaction, rollback journal](research/2026-12-15-evidence/acceptance/tracking/tracking-storage-injection-2VnVz31s/delete.json)
[Read and write reservations, WAL](research/2026-12-15-evidence/acceptance/tracking/tracking-storage-injection-2VnVz31s/wal.json)
[Camera feed log](research/2026-12-15-evidence/acceptance/tracking/tracking-1cf6792f9f85/host.log.txt)
[Cutie worker log](research/2026-12-15-evidence/acceptance/tracking/tracking-a8af1abc7a9b/worker.log.txt)

The December 5 native duration repeat selected `PUPPYPI_EVIDENCE_WAL=1`
with the same explicit CPU placement and original tracking profile. The
deployment fingerprint confirms WAL with full synchronization. This run
completed 300 seconds, reached normal operator Stop, and recorded no
SQLite contention diagnostic. It published **1,436 fresh results, 4.79
FPS**, against the unchanged 5 FPS requirement. An independent check
joined every credited SQLite record to its exact browser paint and
rehashed all 671 unique source PNGs and 480 unique masks. The paired
capture-to-display P95 was **702 ms**. The maximum pending count was
one, and all owned runtime resources were released.

The camera counter bounds show 1,494–1,496 admissions during the window.
Even with two admissions carried in, that is fewer than the required
1,500 fresh results. Fifty-seven skipped admissions were recorded in
the credited transitions, with 50 later selected sources admitted while
the preceding model step was still running. The model's median and P95
were 191 ms and 235 ms. The full window and display age passed. Cadence
and the overall duration case remain **FAIL**.

[Full duration browser trace](research/2026-12-15-evidence/acceptance/tracking/tracking-8ac437d088e6/browser/result.json.gz)
[Independent database, image and browser verification](research/2026-12-15-evidence/acceptance/tracking/tracking-8ac437d088e6/duration-verification.json)
[Matrix receipt](research/2026-12-15-evidence/acceptance/matrix/matrix-pxw39vzn/matrix.json)

### Per-result service budget in the completed five-minute runs

The comparison uses the credited original Cutie records within each
300-second live window. Model wall time spans the recorded model call.
Worker time spans claim completion through the saved precommit publication
stamp, including image decoding, inference, mask persistence and the
publication work recorded before that stamp.

| Admitted sources | Fresh results | Model alone over 200 ms | Additional calls that exceeded 200 ms with worker overhead | Median recorded non-model work | Total worker time before commit |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1,490–1,492 | 1,417 | 427 | 228 | 9.42 ms | 280.68 s |
| 1,494–1,496 | 1,436 | 527 | 189 | 8.79 ms | 289.59 s |

The bounds allow at most one pending input and one running input to carry
into a window. Reaching 1,500 results would therefore require at least
1,498 new admissions, even with immediate downstream processing. The
observed upper bounds leave at least six and two missing admissions in
the two runs. The worker timing is a separate constraint. In the
1,436-result run, 50 skipped-input transitions had the next selected input
admitted during the previous model call. The previous call exceeded 200 ms
in 49 of those 50 transitions. Faster calls can absorb some jitter. The
over-budget count measures service-time pressure, while the source
sequence records actual skips. Both timing constraints remain relevant to
the 5 FPS gate under the unchanged profile.

[Two-run timing comparison](research/2026-12-15-evidence/acceptance/tracking/tracking-worker-budget-kOSbueNX/comparison.json)

Eight archived Fleet motion probes also retained 342 original Gazebo
camera-clock messages over short intervals between 8.4 and 15.1 seconds.
Every probe preserved consecutive publisher sequences. For each interval,
an offline check examined 20 phases of a 200 ms grid and used the latest
causally available clock message at each slot. Every phase in every
interval had at least one slot without a newer source message. The best
interval missed one to three slots across phases. The worst missed 42
to 43 slots and recorded a maximum gap of 686 ms. This is source-supply
evidence for the sampled Fleet motion workloads. The native Tracking
duration profile needs its own raw camera measurement alongside actual
JPEG admission and worker results.

[Fleet source-clock grid analysis](research/2026-12-15-evidence/acceptance/tracking/camera-clock-slot-analysis-Dumwc4Kj/comparison.json)

### Native camera supply in a complete hosted Tracking window

The read-only ROS clock subscriber covered the whole 300-second native
Tracking window. Gazebo emitted **2,273 original camera clock events**
inside that window, with consecutive source sequences. Receipt gaps had a
median of 129.2 ms and a maximum of 196.7 ms. All 20 tested phase offsets
offered a newer native camera event at every retrospective 200 ms slot.
The run used the original CPU models, 640 × 480 source, current 5 Hz
admission policy, WAL and the previous two-socket CPU placement. A
separate Compose deployment was recording Telemetry on the same host.

All 1,372 credited Cutie results joined to the stored observations and
their original ROS sequence, capture time and simulator clock. Exact clock
comparison used the integer values in SQLite. Browser JSON uses JavaScript
numbers and rounds these nanosecond integers. The regular admission counter
bound was **1,496–1,498**. The credited sequence skipped 125 admissions.
For 104 of those skips, the next selected input's admission stamp fell
inside the preceding inference call. Model median and P95 were 204 and
248 ms. Chromium painted 1,370 matching pairs, with a capture-to-display
P95 of 725 ms. Stop acknowledged and the owned observer and simulator
closed. The observed **4.57 FPS** still failed the duration requirement.

The source probe establishes that the native camera supplied enough
events in this window. It records ROS clock receipt. The JPEG transfer,
inbox admission and Cutie measurements are separate product stages. A future
slot scheduler would still need to preserve the source pair and clear
the service-time requirement on the actual worker.

[Source sequence join and slot analysis](research/2026-12-15-evidence/acceptance/tracking/tracking-native-source-probe-IJT6sAAp/comparison.json)
[Hosted Tracking browser result](research/2026-12-15-evidence/acceptance/tracking/tracking-eaa2e99def59/browser/result.json.gz)
[Observer and launcher receipt](research/2026-12-15-evidence/acceptance/tracking/tracking-native-source-probe-IJT6sAAp/receipt.json)

The rebuilt Fleet Tracking lifecycle and source-restart journeys also
passed. Admin stopped an original SAM preview, handed the CPU slot to
Camera Registration, restarted Tracking on a fresh frame and recovered
after supervisor loss. In the separate camera interruption journey,
approval received HTTP 503 while the source was unavailable. The original
Tracking session expired and the replacement source supported a new SAM
preview. Both deployments reported clean teardown. These cases verify
ownership transfer and source recovery on the tested build. The sustained
5 FPS criterion remains open.

[Rebuilt Fleet model lifecycle matrix](research/2026-12-15-evidence/acceptance/matrix/matrix-81hezo8y/matrix.json)

### Fixed-slot admission experiment

The opt-in `fixed_slots` schedule uses profile 3 at 5 Hz. After each
persistence attempt the feed waits for the next future monotonic boundary.
It admits the latest pending capture if present. The model inbox remains
bounded at one pending capture and the original inference, source identity,
temporal limits and display gates still apply. The default
`minimum_interval` profile is preserved in configuration and historical
evidence. The [fixed-slot charter](../tests/acceptance/tracking/README.md#fixed-slot-admission-comparison)
uses the normal native matrix entry point.

The fixed-slot run used actual Gazebo RGB, the approved orange-block
selection, pinned SAM 2.1 and Cutie checkpoints, FP32 CPU inference,
WAL, and the 16-thread channels-last/interleaved configuration. It completed
300 seconds with 1,408 credited observations at 4.693 FPS and 1,407
matching browser paints. Display-age P95 was 715 ms. The pending inbox
peaked at one and explicit Stop completed. The acceptance result is **FAIL**
on processed FPS. The live admission bounds were 1,495–1,498, and 77 of
the 89 skipped admissions fell during the preceding model call. Cutie
wall time was 197 ms median and 242 ms P95. It exceeded 200 ms in 656 of
the 1,408 credited observations. Claim-to-precommit time was 206 ms median
and 250 ms P95. The run separates the admission cap from the serial
inference budget. Both constrain the usable throughput on this host.

[Fixed-slot matrix](research/2026-12-15-evidence/acceptance/matrix/matrix-2oed8xzr/matrix.json)
[Fixed-slot browser evidence](research/2026-12-15-evidence/acceptance/tracking/tracking-2afae7b43ae0/browser/result.json.gz)
[Fixed-slot cleanup](research/2026-12-15-evidence/acceptance/tracking/tracking-2afae7b43ae0/teardown-status.json)

The new minimum-interval control used the same supported model, scene, CPU
configuration, WAL and acceptance criteria. Both were full 300-second
runs with scoped cleanup. Host load was shared, and the fixed-slot trial
ran first.

| Camera admission | Credited results | Exact browser pairs | Results/s | Display-age P95 |
| --- | ---: | ---: | ---: | ---: |
| Minimum interval | 1,403 | 1,403 | 4.677 | 720 ms |
| Fixed 200 ms slots | 1,408 | 1,407 | 4.693 | 715 ms |

The control admitted 1,495–1,497 sources in the measured window. Both
profiles failed on processed FPS and passed the duration, source identity
and browser pairing gates. The observed five-result difference is small
compared with variation across prior shared-host runs. The experiment leaves
the default schedule unchanged and does not qualify sustained 5 FPS.

[Minimum-interval matrix](research/2026-12-15-evidence/acceptance/matrix/matrix-npzb0e0h/matrix.json)
[Minimum-interval browser evidence](research/2026-12-15-evidence/acceptance/tracking/tracking-c8abc5c3add4/browser/result.json.gz)
[Minimum-interval cleanup](research/2026-12-15-evidence/acceptance/tracking/tracking-c8abc5c3add4/teardown-status.json)

A separate CPU-affinity replay used 25 saved entries from the fixed-slot
native run and the retained Fleet clip with their original seeds. Each
condition ran both clips twice with the same FP32 weights and storage layout.
All compared masks matched their archived pixels. The larger configurations
reuse the same Torch/Cutie code. These timings are offline model steps.

| CPU placement | Median model step | Slowest step | At or below 200 ms |
| --- | ---: | ---: | ---: |
| 16 physical cores, first | 173 ms | 219 ms | 38 / 50 |
| 24 physical cores across sockets | 153 ms | 194 ms | 50 / 50 |
| 32 logical CPUs on 16 physical cores | 128 ms | 171 ms | 50 / 50 |
| 16 physical cores, repeat | 176 ms | 226 ms | 39 / 50 |

[Saved-input CPU results](research/2026-12-15-evidence/acceptance/tracking/tracking-slot-comparison-ZNu03X/)

The 24-physical-core hosted rerun kept fixed-slot scheduling and the original
model and criteria. It completed the full duration with 1,460 credited
results at 4.867 FPS and 1,458 matching browser paints. Display-age P95 was
663 ms. Admission bounds were 1,492–1,496, and 29 of 33 skipped admissions
fell during the preceding model call. The throughput criterion still failed,
and teardown returned zero.

[24-core matrix](research/2026-12-15-evidence/acceptance/matrix/matrix-luohg2ba/matrix.json)
[24-core browser evidence](research/2026-12-15-evidence/acceptance/tracking/tracking-70b5e85af308/browser/result.json.gz)

The first hosted 32-logical-CPU placement stopped after 52.29 seconds on a
614 ms capture gap against the original 600 ms limit. Two model calls
immediately before the rejected gap took 359 and 406 ms. The browser paired
all 252 credited results before the terminal state; display-age P95 was
696 ms. The gap remained visible and the scoped host and worker closed.
The offline replay timing did not predict this shared-host tail behavior.

[32-thread matrix](research/2026-12-15-evidence/acceptance/matrix/matrix-tnocf7jv/matrix.json)
[32-thread browser evidence](research/2026-12-15-evidence/acceptance/tracking/tracking-78e3427699dc/browser/result.json.gz)

With the 32 worker threads moved to the other CPU socket and Gazebo kept
on separate physical cores, the final fixed-slot run completed the full
300 seconds. It credited 1,493 original Cutie results at 4.977 FPS.
Chromium painted 1,492 exact pairs and the capture-to-paint P95 was 574 ms.
The model step was 151 ms median and 190 ms P95. The window contained
1,492–1,494 distinct admissions, with zero skipped admissions between the
credited selections. Even allowing two observations carried into the
window, the input supply was below 1,500. The 5 FPS gate remains **FAIL**.
The run ended with explicit Stop and no test listeners or containers
remaining. The result applies to the measured shared-host placement.

[Final fixed-slot matrix](research/2026-12-15-evidence/acceptance/matrix/matrix-aylah5yi/matrix.json)
[Final fixed-slot browser evidence](research/2026-12-15-evidence/acceptance/tracking/tracking-5b05ce5edb5c/browser/result.json.gz)
[Final fixed-slot cleanup](research/2026-12-15-evidence/acceptance/tracking/tracking-5b05ce5edb5c/teardown-status.json)

### Experimental 6 Hz camera admission

The native duration launcher accepts 6 Hz only for the opt-in fixed-slot
profile. It checks the selected schedule and rate against the actual
Tracking API response. The evaluated output target is still 5 results/s
for 300 seconds. SAM 2.1 Tiny and Cutie Base Mega, CPU FP32 inference,
source identity, the single pending slot, the 600 ms gap check, the 1 s
age limits and the required Stop and return to Camera all apply.

The first 6 Hz attempt failed after 6.04 live seconds. The rejected source
gap was 737 ms against 600 ms. A preceding model call took 673 ms. The
repeat passed the live measurement with 1,612 valid results and 1,611
matched paints over 300 seconds. It failed the scenario's later historical
evidence check. Two model results committed after the last live status
read and before Stop. The last painted pair matched sequence 1643 in the
post-Stop response. The check had searched only through sequence 1641.
The repaired journey collects those terminal records, reads the displayed
sequence and both digests atomically, verifies Stop, and returns to Camera.

| Fixed-slot configuration | Live window | Results/s | Painted pairs/s | Capture-to-paint P95 | CPU seconds in model calls per live second |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5 Hz control | 300 s | 4.977 | 4.973 | 574 ms | 22.93 |
| 6 Hz repeat | 300 s | 5.373 | 5.370 | 601 ms | 25.28 |

The full 6 Hz run admitted 1,631–1,634 sources and recorded 19 skipped
admissions. The pending inbox peaked at one. Model calls consumed about
10% more process CPU time per elapsed second in this comparison, with
roughly 27 ms higher display-age P95. These are shared-host runs from
different times. The comparison measures the Gazebo tracking workflow.
It leaves held-out mask quality, physical-phone latency and run-to-run
repeatability open. The default 5 Hz configuration stays in place.

[First 6 Hz matrix](research/2026-12-15-evidence/acceptance/matrix/matrix-wb6cxy2q/matrix.json)
[Full 6 Hz measurement with the terminal-check failure](research/2026-12-15-evidence/acceptance/matrix/matrix-9s7ph8rn/matrix.json)
[Measurement comparison](research/2026-12-15-evidence/acceptance/tracking/tracking-six-hz-YUiAo2/comparison.json)

The final rerun passed the complete native `tracking-duration` case at
6 Hz. Over 300 seconds it credited 1,615 original Cutie results (5.383
FPS) and painted 1,614 exact pairs (5.380 FPS). Display-age P95 was
595 ms. Compared with the 5 Hz control, the measured P95 rose by 21 ms
and model CPU time per live second rose by about 8%. It admitted
1,626–1,629 distinct sources and skipped 13 between selected results.
Pending depth peaked at one. Stop acknowledged, the correct historical
pair remained visible, and the browser returned to Camera. An independent
SQLite and asset check confirmed 1,371 unique PNG digests for the credited
results and terminal pair. All owned test resources closed. The first
6 Hz failure remains relevant when evaluating shared-host reliability.

[Passing native matrix](research/2026-12-15-evidence/acceptance/matrix/matrix-_x_9ck1t/matrix.json)
[Passing browser journey](research/2026-12-15-evidence/acceptance/tracking/tracking-3c3ab764d09c/browser/result.json.gz)
[Independent asset verification](research/2026-12-15-evidence/acceptance/tracking/tracking-six-hz-YUiAo2/verified-assets.json)
