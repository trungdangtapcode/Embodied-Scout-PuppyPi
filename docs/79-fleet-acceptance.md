# Fleet operator and Admin acceptance

Date: 2026-12-03, Asia/Tokyo. The [operator charter](../tests/acceptance/fleet/README.md)
and [Admin charter](../tests/acceptance/fleet/admin/admin.md) ran on an isolated
Linux rootless Compose deployment. Chromium used the actual product builds.
Each target used Gazebo/ROS camera and pose with the original Hiwonder
joystick/autogait SDK under ARM64 QEMU.

## Fleet matrix isolation and interruption

The [Fleet matrix](../tests/acceptance/fleet/README.md#run-the-fleet-browser-matrix)
reads the same scenario catalog as the single-case launcher. Each selected
case gets its own Compose project and data store. The historical `all`
argument ran only registration and the core Fleet/Admin sequence. It is
an alias for `registration-and-fleet`.

In the controlled interruption in `runs/fleet-matrix-interruption-mInduINT/`,
the matrix received SIGTERM after Chromium began the session-expiry walk
against a live three-robot deployment. It waited for the launcher's cleanup
and exited 130. The report marked session-expiry `INTERRUPTED` and Library
`UNRUN`. Both published ports were open before the signal. Afterwards,
the test found no containers, network or listeners owned by the interrupted
deployment. The separate launch with provider credentials removed marked
the selected memory-readiness case `BLOCKED` and returned nonzero.

The repeated-stop charter reproduced an early return in
`runs/fleet-matrix-repeat-interruption-1RteAidO/before/`. A second
SIGTERM arrived after cleanup had started. The matrix returned while its
launcher, eight containers, network and one listener still existed.
The launcher removed them later. The matrix now records stop requests
without interrupting its wait and sends one interruption to the launcher.
The same live retest in `runs/fleet-matrix-repeat-interruption-1RteAidO/after/`
recorded the second signal and found zero owned resources when the matrix
returned. The interrupted case kept its exit code and artifact path.

The failure-progression repeat in `runs/fleet-matrix-progression-Gr8YfYxA/retest/`
ran the repaired matrix. Without a provider key, Memory was `BLOCKED`.
A separately owned listener on the operator port made Compose reject the
Library deployment with `bind: address already in use`, and it was
recorded as `FAIL`. After the test released that listener, Checklists
hosted successfully and passed its Chromium journey. The matrix kept all
three outcomes, returned 1, and closed its test listeners.

The [cross-deployment fingerprint charter](../tests/lifecycle/README.md#fingerprint-from-a-different-fleet-deployment)
showed the original collector could report PASS with a different
deployment's fingerprint. The revised matrix rejected the mismatched
fingerprint after successful real Sign out and teardown, then accepted
Checklists on a new deployment on the same ports. The Compose private
Engine repeat verified the inner Scout fingerprint and the outer
cleanup receipt across a real Engine restart.

### Fleet public launcher SIGKILL

The [lifecycle charter](../tests/lifecycle/README.md#fleet-launcher-killed-without-an-exit-trap)
killed the public process of a live mixed Fleet. In the original run
`runs/lifecycle-fleet-interrupt-lp6yfuzw/`, all four containers, both
listeners, both networks, both per-run image tags and both management
sockets remained after 15 seconds. The harness saved the result and
performed scoped rescue afterwards.

The Fleet launcher now holds an exclusive lifetime pipe to a separate
owner. When the pipe closes, the owner interrupts the already-running
shell and waits for its single teardown path. It writes a separate
`owner-exit.json` receipt after the shell exits. A normal signal preserves
the original public exit status. The matrix snapshots the owner helper
with its launcher and waits for the receipt if a case launcher dies.

The startup reproduction in `runs/lifecycle-fleet-interrupt-qiyhvmk2/`
killed the public process while SDK and Gazebo were present and before
Scout opened its ports. All owned resources and the owner receipt were
observed within 7.93 seconds. The ready reproduction in
`runs/lifecycle-fleet-interrupt-v5y32mvl/` released both published ports
and the remaining owned resources within 3.40 seconds. The existing
SIGINT-then-SIGTERM case passed in
`runs/lifecycle-fleet-interrupt-u7caa024/` with public exit status 130.

The matrix test in `runs/lifecycle-fleet-owner-jkul3vrl/` killed only the
first case launcher. The matrix kept its SIGKILL exit and FAIL result,
read the detached owner's teardown receipt, then started Checklists on
the same two ports in a fresh Compose project. Chromium passed Checklists
with the actual Gazebo camera, including historical evidence export and
reopening it after switching robots. The matrix exited 1 for the injected
failure. Both test projects released their containers, networks, image
tags, management sockets and published ports.

The [registration launcher-loss charter](../tests/lifecycle/README.md#fleet-launcher-loss-after-a-live-registration-save)
extends this to the optional managed CPU SAM worker. Chromium reopened
Bravo's saved reference and displayed its real camera provenance. The
test killed the public launcher while the model processes were present.
The owner released the eight containers, four tracked processes and both
ports in 5.38 seconds. Reading the Bravo store after teardown confirmed
the same frame and three matching source, mask and crop digests.

The [fresh Fleet Library recovery](../tests/lifecycle/README.md#reopen-the-saved-reference-on-a-fresh-fleet)
then ran on the same loopback ports against a separate copy of that store.
Chromium painted the new Bravo camera, reopened the original saved
reference and read the three matching byte digests. Alpha's Library was
empty and its three blob requests returned 404. Returning to Bravo in the
same paired browser reopened the original item. The original SQLite
files matched their earlier hashes after teardown.

### STOP during Gazebo command preparation

The [Drive dispatch charter](../tests/acceptance/fleet/operator/drive/drive-dispatch.md)
holds a real prepared Forward RPC between serialization and socket dispatch.
Chromium requests STOP with the original pointer still down, confirms that
authority has been revoked and then releases the test barrier. The packet
observer records successful writes on the original socket. The relay,
Gazebo, QEMU SDK and acknowledgement paths all remain active.

In the original run `runs/acceptance-fleet-1ad118443e66/drive-dispatch.json`,
the host wrote one Forward command at 16 cm/s after the browser had received
the STOP response, followed by a halt on the same transport. This establishes
the ordering defect at the host socket. The saved SDK snapshot does not
establish that the out-of-order command moved the simulated robot.

Gazebo now commits the prepared nonzero write under the same state lock as
authority revocation. A revoked command is dropped before writing and
does not clear the pending zero request or count as a new acknowledgement.
The lock is released before network I/O. Commands already committed to I/O
remain ordered with the following halt. The independent 1 cm stopping
distance gate and physical PuppyPi remain outside this ordering check.

The revised run `runs/acceptance-fleet-491381f1808b/drive-dispatch.json`
recorded only the halt after revocation and a fresh zero acknowledgement.
An explicit new Arm reached the original SDK and advanced Alpha 1.10 cm
before a second acknowledged STOP. Both runs used hosted Chromium and
Alpha's optional 20 ms CPU quota period. Their matrix records retain the
failure, the passing repeat and successful teardown receipts.

The same build passed all four directional-input cases and the SDK
timeout/recovery journey in `runs/acceptance-matrix-2dk58ybt/matrix.json`.
Its separate `cleanup-verification.json` found no remaining test
containers, networks, per-run image tags, sockets or listening ports.

### Restart only Scout while driving and recording

The [restart charter](../tests/acceptance/fleet/operator/recovery/scout-restart.md)
keeps Admin and the three Gazebo/Hiwonder SDK pairs running while stopping
only the Operator service. A published browser motion command and independent
Gazebo displacement establish that Alpha was moving while Forward was held.
The browser stays on the same tab through the outage and restart.

The graceful repeat in `runs/acceptance-fleet-a39646ab04ac/` captured exit code
zero, a closed operator WebSocket and 0.007 cm peak movement in the sampled
offline window. Admin stayed paired and reported its failed Scout dependency
in the open module pane. After restart the old Operator cookie returned 401.
The same tab offered a new pairing, and the operator explicitly selected
Alpha. Alpha and its peers retained their original camera sessions and the
new control context was disarmed. Replay reopened the 19-sample recording
with `host_shutdown`. The first frame's identity and SHA-256 matched the
pre-restart evidence. A fresh Arm, Forward and STOP worked on Alpha.

The SIGKILL run in `runs/acceptance-fleet-b79bc00d2602/` captured Docker
exit code 137 and 0.006 cm peak movement in the window that began 500 ms
after Scout was offline. Admin remained authenticated and the same module
pane recovered. Scout rejected the old Operator cookie and presented a
new pairing form. Replay restored the first frame byte for byte from an
11-sample recording marked `interrupted` with reason `host_restart`.
Both surviving camera sources continued and received no motion commands.
Alpha moved again after a fresh explicit Arm and stopped on the verified
SDK Stop counter.

The hosted repeats selected the optional 20 ms Alpha CPU quota period.
The independent offline pose window starts after the Operator service exits.
In the first 500 ms from the Compose request, separate sampled excursions
reached 4.13 cm in the graceful repeat and 5.18 cm in the SIGKILL run.
Those intervals use the host receipt clock and include the shutdown
transition. The active-motion stopping-distance gate remains open.
Both hosted cases and the initial graceful run released their containers,
image tags, networks, management sockets and ports. See
`runs/acceptance-matrix-y4ulwxe2/` for the transition measurements and
teardown inventory.

### First complete-catalog run and isolated repeats

The first fleet matrix report is
`runs/acceptance-matrix-kx2aeh29/matrix.json`. During
`registration-and-fleet`, Bravo's archive start returned before the next
independent Live sample. The test compared two reads of the same sample
and exited. The archived Bravo database in
`runs/acceptance-fleet-6LIX0oMm/` shows the new archive filled from
the same camera session. Its first host record arrived 59.8 ms after
the new archive started. The regression now waits for a newer timestamp
and frame on the same Live stream and checks Alpha independently.

The first Replay run and the first combined-registration repeat failed
when the third Gazebo service became unhealthy before Scout or Chromium
started. Both Charlie logs show controller feedback ready followed by
a startup failure with an SDK-side socket error. The logs did not
identify the failing health assertion or prove its cause. The runner
now saves Docker's health state and recent health attempts before it
removes containers.

Room queries in the first matrix stopped before Scout startup with a
corrupted shell command after the shared launcher file was edited
during its use. Each matrix now records and executes a private copy of
its launcher and case catalog. Normal CLI launches still use the repo
entry point. Each case separately fingerprints its built product files.

The snapshot-based retest in `runs/acceptance-matrix-ppbghobc/` passed
Room queries and Replay. Room queries kept the same selected answer
through a delayed response and verified the export. Replay exercised
the real recording writer fault, preserved evidence through reload and
kept a delayed replay response scoped during a robot switch. The
expected simulator health checks passed in the Replay repeat with the
same controller and time limits. The earlier unhealthy startup is
retained as a separate observation.

The combined-registration repeat in `runs/acceptance-matrix-3i5u9zug/`
passed the asynchronous Live check, original SAM retry, browser Drive
handoff, SDK loss and Admin budget cases. The earlier repeat in
`runs/acceptance-fleet-rhzVTCeu/` had passed registration but then blocked
Arm with a simulator controller timeout. The latest repeat used the
same command deadlines. This does not establish a general fix for the
earlier simulator timeout.

The first matrix's Tracking worker fault was a shared-slot collision
with another live registration test. Its worker log recorded
`Another admin-managed worker owns the host CPU model slot.` Matrix
instances now coordinate their model cases with a test-owned lock.
In `runs/fleet-model-case-admission-8uzMZtxS/`, Tracking reported
`WAITING` until the registration matrix finished cleanup. A separate
waiting case accepted interruption and exited before starting a launcher
or opening a test port.

The first catalog run passed 20 of 24 cases. The copied-launcher
repeat passed Room queries and Replay. The serialized model repeat
passed registration-and-fleet and Tracking. All 24 therefore have a
passing run across the original and corrective runs. The combined
`runs/acceptance-matrix-kx2aeh29/retest-summary.json` preserves each
failed first result and the passing repeat. It verifies that the 24
passing cases share the same product source and browser bundle
fingerprints and that their owned containers, networks and image tags
were gone after testing. Tracking here qualifies the managed worker
lifecycle. The [300-second hosted duration gate](80-observation-acceptance.md#december-4-tracking-entry-point-repeat)
remains failed.

## Mixed Fleet with both physical entries offline

The mixed registry starts the existing RelayRobot adapter for Pi A and
Pi B and one original Gazebo/Hiwonder SDK pair. Scout owns one store per
configured ID. Only Operator and Admin publish loopback HTTP ports.
The separate physical overlay mounts two owner-only Unix sockets per Pi
inside Scout. The Gazebo supervisor only owns the simulator.

The first launch rejected an out-of-date Gazebo runtime image before
opening the app. The repeat built a dedicated matching image and used
four containers on the test network. Chromium paired once in Scout,
selected the live Gazebo target, switched to Pi A and Pi B, then returned
to the same advancing Gazebo stream. Both Pi entries reported offline and
kept Arm locked. Their scoped image requests returned HTTP 409. The
separately paired Admin showed both physical entries without simulator
actions. A direct start request for Pi A returned HTTP 404. The mixed
run exited normally and cleaned its owned test ports and containers.
Screenshots, exact last frames, image IDs and logs are in
`runs/acceptance-fleet-4eFyvOqX/`.

The separate transport check started actual OpenSSH with temporary
loopback-only credentials, two independent masters and the real Scout
relay protocol. It sent one acknowledged zero to the matching relay.
Attempts to prepare the command channel under another kit ID reached no
command callback. Stopping the command master caused an actual socket
failure while the camera continued reading the test image. A Scout
container with networking disabled decoded that same image through a
read-only bind mount of the camera Unix socket. The test keys and socket
paths were temporary. See
`runs/acceptance-mixed-fleet-build/relay-transport-container/result.json`.
This evidence covers software transport. Live Pi RGB, installed Android
and measured hardware movement remain in the
[mixed commissioning charter](../tests/acceptance/fleet/physical/physical.md).

The three-Gazebo regression also exited successfully on the updated
deployment. It exercised measured simulated movement, held-input
handoff, recovery after relay loss, Admin Stop/Start, the SDK-only fault
and the resource admission limit. The results and full teardown log are
in `runs/acceptance-fleet-Y7Cd2yQC/`.

### Mixed Fleet simulator restart while Pi B is selected

The first December 4 retest in `runs/acceptance-fleet-863d1a969c85/` passed
both offline Pi selections and a Scout-only restart. Admin returned HTTP 503
while Scout was stopped, then recovered in the same tab. The re-paired
Operator returned to the original advancing simulator camera.

The [extended charter](../tests/acceptance/fleet/physical/physical.md#restart-the-simulator-while-a-physical-target-is-selected)
passed on a fresh deployment in `runs/acceptance-fleet-37293bb904f8/`.
With Operator parked on Pi B, Admin stopped the simulator and recorded
a matching SDK zero receipt for the original session. The simulator lost
camera freshness. Admin Start reported a new SDK session with its own
matching startup zero. Both physical rows stayed offline without simulator
actions. Pi B displayed no camera and Arm stayed locked during both checks.

The same paired Operator tab switched to Simulator and painted frame 20
of the new camera source. Drive awaited explicit Arm and the new SDK
reported zero movement commands. The screenshots
`mixed-simulator-stopped.png` and `mixed-new-simulator-source.png` show
the stopped Admin and the restarted Operator views. The JSON records the
request IDs, camera IDs, SDK sessions and separate statuses. This run
qualifies the offline branch. The live Pi and Android branches remain open.

The final repeat in `runs/acceptance-fleet-df93365407d7/` also passed. Its
intermediate JSON records `connected: false`, `fresh: false` and locked
Drive after the simulator stopped. After Start, the browser painted frame
30 from the new source and the SDK still counted zero movement commands.
The inventory in `runs/acceptance-matrix-1ce664yv/` checked all three
disposable runs and found no remaining test container, network, image tag,
management socket or published test port.

## Observations from the eight-container run

Run: `runs/acceptance-fleet-Hv9pRntx/`. The operator and Admin listeners
published 18581 and 18584 on loopback. The other six containers published no
host port. The host supervisor ran separately from the browser-facing
containers, with an owner-only Unix socket and a fixed registry. The log
`deployment.txt` records the runtime images and port mappings.

The original run records bridge-level stop acknowledgements. The later
[SDK-only failure case](#sdk-only-failure-during-drive) qualifies the stronger
Admin maintenance receipt.

| Charter | Observed on the hosted app |
| --- | --- |
| A02, three simulation targets | One operator pairing, one origin and three distinct camera session IDs. Chromium switched Alpha → Bravo → Charlie → Alpha. The observed operator request origins stayed local to the same listener. |
| A03, held drive during a switch | Alpha advanced 6.15 cm according to Gazebo model states. Switching to Bravo returned an Alpha zero request ID and adapter acknowledgement. Both other SDK command counters stayed unchanged. The surviving Alpha tab stayed disarmed. An old Alpha socket returned `ROBOT_SELECTION_REVOKED`. Bravo rejected Alpha's frame with `FRAME_UNAVAILABLE`. |
| A03, lost source relay | After Alpha's relay stopped during a separate Drive run, Bravo displayed fresh video with Arm locked. The stop result had no acknowledgement. After Alpha restarted, an explicit retry received a new, correlated zero acknowledgement and Bravo awaited explicit Arm. |
| A06, evidence isolation | A captured Alpha JPEG returned HTTP 404 under Bravo's scoped asset route. After returning to Alpha, Replay decoded the original frame and its SHA-256 matched. |
| A04, Admin target lifecycle | The operator session alone produced HTTP 401 on Admin. Admin stopped Bravo's Gazebo and SDK through the host supervisor, which first received the exact zero acknowledgement. Alpha and Charlie continued publishing. Restart produced a different Bravo camera ID with disarmed control. An overlapping Admin operation received HTTP 409. |
| A04, Admin stop without transport | Killing only Bravo's Gazebo service left the SDK running. Admin Stop preserved its failed zero receipt and kept the maintenance hold. Admin Start restored the actual bridge and released the hold only after Scout reported fresh, ready camera and control state. |
| A07, fleet archive toggle | The Bravo Telemetry module was stopped and started in Fleet Admin against its real running archive service. |

The repeat under `runs/acceptance-fleet-3YDMZquK/` also checked that an exact
Bravo Capture survived stopping both target containers and restarting them.
Its separate budget run lowered the host supervisor budget to 20 CPU.
Starting Bravo while Alpha and Charlie were running requested 30 CPU and
14592 MiB and failed with both Bravo containers still down. After stopping
Charlie, Admin admitted Bravo at 20 CPU and 9728 MiB. Alpha's camera source
remained the same and its frame sequence advanced from 261 to 412.
See `admin-results.json` and `admin-budget-results.json` for operation IDs,
observations and terminal states.

Intermediate artifacts are in `results.json`, `admin-results.json`, the
screenshots, per-service logs and `cleanup.log`. Cleanup removed the eight
containers, the two owned networks and the local test app tag. Both browser
ports were closed after exit. The separate running single-robot session
continued answering its health endpoint.

The first exploratory run lost a captured HTTP response when the browser
navigated. The second switched immediately after just one accepted SDK command
and measured 0.02 cm. Both previous artifacts remain under
`runs/acceptance-fleet-vB9KSBrt/` and `runs/acceptance-fleet-hFpGlu6P/`.
The test now consumes the actual HTTP body before navigation and waits for
Gazebo to measure movement while Forward remains held.

Bridge acknowledgement establishes the adapter accepted zero. Displacement in
this run comes from Gazebo, and the original SDK was used for the gait.
Hardware, APK and durability under full host failure require separate
qualification.

## Camera registration under Fleet Admin

The [registration charter](../tests/acceptance/fleet/perception/registration.md) ran
with the same eight containers and separate browser sessions. The optional
host supervisor launched the original SAM 2.1 tiny CPU worker in
`.venv-tracking`. Scout qualified its PID and protocol-2 heartbeat with the
authoritative host profile. The browser selected a Gazebo camera frame at
640×480. The method uses an operator-drawn box and a subsequent positive
point. The second SAM job consumes the first mask's saved logits.

| Variation | Observed result |
| --- | --- |
| Bravo starts a worker, then Alpha asks to start | Admin returned HTTP 409 for Alpha and kept the same live Bravo process. |
| Admin Stop while the editor is open | Admin returned HTTP 409. Browser Back paused the draft and cancelled the pending selection. Stop then exited the worker. |
| Transfer the CPU slot to Alpha, then back to Bravo | Alpha launched a different worker, froze its own camera frame and produced SAM masks after a Chromium touch event. Bravo's draft stayed paused. After stopping Alpha, Bravo reopened its previous frozen image. |
| Restart and resume | The same frozen source reopened. The cancelled job could not provide an approvable preview. A fresh prediction and a parent-bound refinement produced decoded masks. |
| Save and restart | Bravo retained the operator-approved reference and exact JPEG, mask and crop hashes. Alpha returned HTTP 404 for those same asset IDs. |
| Kill the host registration supervisor | The worker and both recorded child processes exited. Scout reported unavailability. Alpha and Bravo continued to supply camera frames, and the saved assets still resolved on Bravo. |

Run `runs/acceptance-fleet-z4cNHPRP/` records these checks. On this input the
first completed CPU selection took 1.84 s in the model process and the cached
same-frame refinement took 71 ms. These are the recorded model metrics for
one image. They exclude startup, network, decode and user actions.

The first harness run, `runs/acceptance-fleet-9dCvrJ4b/`, used pointer
coordinates outside the actual 640×480 image. The editor correctly rejected
the gesture. The repeat maps the operator-observed target into the actual SVG
view box. A later teardown inspection found the stopped operator had left a
Unix socket file in the test's management directory. The original pass
recorded the cleanup gap. Uvicorn replays termination signals after HTTP
shutdown. The operator now keeps an explicit termination handler until its
private listener closes. The repeat in `runs/acceptance-fleet-0hiLauNs/`
passed after relocating the registration modules and left no management
socket, test container, image tag, private network or test port.

The complete `all` run in `runs/acceptance-fleet-qyFzKPNe/` used one
deployment for registration, operator handoff, Admin Compose operations and
the resource-budget test. It exited successfully. The Alpha touch screenshot,
Bravo refinement, operation IDs, frame identities, actual zero receipts,
image hashes and cleanup log are retained there.

### SAM child exits during a selection

The [native process loss charter](../tests/acceptance/fleet/perception/registration.md#native-model-process-loss-during-selection)
killed the identified SAM child after a real selection was claimed. The
pre-fix run `runs/acceptance-fleet-28uCCp2U/` showed `SAM_EXECUTION_FAILED`
and a raw local connection reset in Scout. Admin showed that the worker
exited but lacked the selection's diagnostic. The editor retained the
frozen frame and hid the selection actions, displaying instructions to
start a registration-enabled host. `registration-operator-failure.png`,
`registration-admin-failure.png` and the Bravo worker log preserve this state.

The worker now distinguishes an exited SAM process from a broken connection
to a still-running process. Admin only accepts a terminal worker report
whose PID and timestamp match its last launch. That report supplies the
fault code without marking the worker ready. Scout keeps the draft and
selection on screen, disables model actions while the worker is absent,
and offers an explicit retry of the same prompt after Admin restarts SAM.

Run `runs/acceptance-fleet-i3hXZfk4/` observed `SAM_PROCESS_EXITED` in both
the operator dialog and Admin. Both approval and retry stayed disabled
while the worker was absent. The archive stopped and started independently,
but the earlier archive ended `incomplete` with three explicit gaps.
Its stored events identified `OperationalError: database is locked`
during worker heartbeat inspection. The same cycle had also discarded
independent psutil measurements because both collectors shared one
exception handler. The collector now retains process measurements if the
worker database is locked and records the worker gap separately. The
Stop/Start check verifies the actual terminal reason and retains partial
archive history when the run records gaps.

The full box-selection repeat `runs/acceptance-fleet-57q7WYOO/` passed.
It restarted the worker through the same Admin page and used **Retry
selection** on the original draft in the still-open editor. The new job
produced masks from the original SAM 2.1 tiny checkpoint on the same
frozen image. Bravo's previous Telemetry archive retained 1,033,701
bytes and completed with zero drops in this run. Admin created a new
archive while the registration worker was down. The run subsequently
killed the registration supervisor, verified its worker and children
exited, and retrieved the earlier saved assets by their original hashes.

The refinement variation exposed another request boundary error in
`runs/acceptance-fleet-TxygEXpU/`. The browser sent the stored parent
metadata as request fields, so FastAPI rejected Retry with HTTP 422.
The client now sends the two fields in the selection request schema.
The server resolves the original parent mask and logits from the durable
job record. The refinement charter checks the complete stored recipe and
prompt before and after retry.

The revised refinement run `runs/acceptance-fleet-fiupauAy/` passed. The
failed job and the new ready job have byte-identical stored recipe and
prompt JSON, identical source image IDs, and the same parent candidate,
mask and logits hashes. The original SAM worker produced a replacement
mask in 1.78 s of recorded model work. The previous Bravo archive closed
with 1,042,660 bytes and zero drops, and Admin started a different archive
while registration remained faulted. Cleanup removed all scoped services
and resources. In a separate read-only walk on the same deployment, the
worker action fit within touch-enabled Chromium at 844×390 and 390×844
after scrolling, with no horizontal document overflow. Its measured
button was 91×42 CSS pixels in both viewports. See `admin-compact-results.json`
and `admin-compact-844.png` in the run.

The registration test proves the reviewed original model path and observable
software behavior on these inputs. Physical device operation, Android
installation, held-out segmentation quality, continuous tracking, automatic
identity decisions and the other model-worker profiles require separate evidence.

## Cold Fleet start through Admin

The [cold-start charter](../tests/acceptance/fleet/admin/cold-start.md)
uses the documented order. Scout, Admin and the host supervisor start before
the first Gazebo/SDK pair. The launcher records the empty initial simulator
inventory and Chromium selects offline Alpha in the real Operator UI.

The initial run in `runs/acceptance-fleet-4bf335c03dae/` confirmed Alpha had
no simulator containers at the time of pairing. Admin Start admitted one
pair, recorded an original SDK zero receipt, and produced a fresh Gazebo
image in the same operator tab. All 36 sampled Alpha observations while
its Start operation was running showed unavailable control. The operator
explicitly armed Alpha, measured 1.80 cm of signed Forward travel, stopped
and captured a frame. Admin then started Bravo, stopped Alpha and started
Alpha again. Bravo's original camera advanced, Alpha received new camera
and SDK sessions, and the first capture's SHA-256 remained unchanged.
The paired UI and original runtime were used at each transition.

The complete repeat in `runs/acceptance-fleet-75a680bf9e32/` used the default
CPU periods and completed the same journey. The supervisor reserved 10,
20 and 30 CPUs as the first, second and third simulator pairs were admitted.
Alpha remained disarmed after restart and its old capture reopened with the
same SHA-256. The operator then used Admin to stop all three targets.
Each stop returned an original SDK zero receipt with the matching request
ID, and the final Admin screenshot shows every target stopped. The browser
still showed disabled Arm. A Docker inventory before teardown found no
running simulator services. The scoped teardown inventory after both
runs found no test containers, tag, network, management socket or listener.

## SDK-only failure during Drive

The initial run in `runs/acceptance-fleet-29eR6Icx/` killed only Bravo's original
SDK while Forward was held. Gazebo continued rendering RGB and its bridge
accepted Halt. Admin reported Stop succeeded and stopped the surviving
Gazebo container. The original SDK was already dead and could not confirm
zero. See `observed-stop.json` and the failed browser result.

Fleet Admin now keeps the bridge receipt separate from a correlated
maintenance SDK receipt. The original guest handles the existing forced
halt request. Gazebo reports the valid new SDK sample, session, sequence
and increased stop count against the maintenance request ID. A missing
confirmation keeps the hold and leaves the surviving camera available.

The first repair attempt confirmed actual SDK zero, then misread a blank
line from Compose as a running service. The exact stdout and the failed
outcome are in `runs/acceptance-fleet-NpeLQN3k/observed-empty-compose-state.json`.
The service parser now handles the observed empty stdout.

The complete repeat in `runs/acceptance-fleet-wBtNRtx7/` exercised the new
runtime image and the actual operator and Admin builds:

| Action | Observed result |
| --- | --- |
| Stop Bravo during a healthy held input | Bridge receipt followed by a matching original SDK zero sample, then both target containers stopped. |
| SIGKILL only Bravo SDK during a subsequent held input | Gazebo and fresh Bravo camera stayed active. Original SDK socket closed and Drive locked. |
| Admin Stop after the crash | Bridge receipt present, SDK receipt absent, maintenance kept. Bravo's surviving Gazebo container stayed active. |
| Admin Start after the crash | Only Bravo's pair restarted. The camera source changed and the new SDK acknowledged maintenance request `42555954-25e0-4e24-b7be-5bf922bd158f` at sample 40 and stop count 1. Only then did Admin release the hold. Alpha and Charlie kept their original containers and camera sessions. |
| Explicitly Arm after recovery | Bravo moved 9.17 cm forward in Gazebo and acknowledged a new stop. |

The complete run also repeated registration, target handoff, relay loss and
budget admission. The runner removes its owned containers, network, ports,
management sockets and unique application and Gazebo image tags.

## Supervisor loss during Compose Start

The [Admin charter](../tests/acceptance/fleet/admin/admin.md) pauses Bravo's actual
Compose CLI and kills the host supervisor after Admin has accepted a Start.
In `runs/acceptance-fleet-4EiNALS0/supervisor-loss-results.json` the
replacement dropped the original operation ID, reported `busy: false` and
accepted an overlapping Stop with HTTP 202 while the previous CLI was alive.
Scout still showed disarmed Drive. The failure screenshot and teardown log
are in the same directory.

The supervisor now writes the accepted operation to its owner-only management
directory before dispatching Compose. A file lock is held by the supervisor
and inherited by the mutating Docker CLI. The replacement reconciles only
after it acquires that lock. It marks the interrupted operation failed and
keeps the target in maintenance. A new explicit Start can release maintenance
only after the original SDK confirms zero and the successful operation is
recorded.

The retest in `runs/acceptance-fleet-bfJfs4PY/` exited successfully. The
replacement returned the original Start ID with `busy: true` and rejected
the competing Stop with HTTP 409. Bravo stayed disarmed and Admin displayed
the interrupted result once the Compose CLI exited. A new Start obtained
actual SDK zero at sample 38, stop count 1. Bravo's fresh camera returned and
Drive awaited explicit Arm. Alpha and Charlie retained their container and
camera session IDs and advanced to later frames. The failure state
screenshot, operation records and resource cleanup are captured in that run.
Both test listeners closed. This run faults the supervisor process under a
running Docker host.

### Supervisor loss during Compose Stop

The [interrupted Stop charter](../tests/acceptance/fleet/admin/admin.md#supervisor-loss-after-the-sdk-acknowledges-stop)
uses the same host supervisor journey, starting with Bravo moving under
the original SDK. Chromium requests Stop in Admin. The runner pauses the
owned Docker CLI only after it reaches the actual Compose Stop call, then
kills its supervisor. An independent browser session inspects the exact
SDK zero and the operation ID.

In the baseline `runs/acceptance-fleet-efabb21b4f1e/`, Bravo moved 2.50 cm
before Admin Stop. Scout observed a correlated zero at SDK sample 1,637,
stop count two. The replacement retained the operation ID, rejected a
competing Start while the old CLI held the lock, and later marked the
interrupted Stop failed with the hold intact. The operation had lost its
confirmed SDK receipt and Admin could not show it. An explicit Start
then recovered disarmed Drive without changing Alpha or Charlie.

The supervisor now persists the confirmed receipt in the running operation
before it continues the lifecycle action. Reconciliation retains the same
receipt with the interrupted outcome. A receipt records the SDK stage,
while a terminal Stop success still requires Compose to finish and no
target service to remain running.

The first rebuilt Stop run passed in `runs/acceptance-fleet-553e4d642e22/`.
The same correlated zero was present in the running operation before the
crash and in the interrupted result afterwards. Admin displayed the
receipt. The companion Start run in `runs/acceptance-fleet-79390233db5c/`
stopped at its initial Ready checkpoint. Bravo showed an original SDK
timeout before any lifecycle action was sent. The failed result and
screenshot retain this startup fault separately from journal recovery.

The extended Stop repeat in `runs/acceptance-fleet-9d65ba65b44c/` also
passed. It verified the same request ID, SDK session, sample sequence and
stop count before and after the supervisor loss. Admin showed both the
interrupted result and the exact SDK zero receipt in the Bravo row.
The competing Start returned HTTP 409 while the original CLI was paused.
An explicit Start revalidated the surviving simulator and returned Drive
disarmed with a separate SDK zero. A fresh Arm and Forward moved Bravo
1.36 cm, and STOP increased the same SDK's stop counter from three to four.
The run preserves the Bravo row screenshot and the independent peer frame
and Telemetry transitions.

The companion Start regression in `runs/acceptance-fleet-d7b64d2efc40/`
passed on the same configuration, including the original operation ID,
HTTP 409 while its CLI still owned the operation, and recovery after an
explicit Start. It does not resolve the earlier SDK startup timeout.
The final two results and scoped teardown are in
`runs/acceptance-matrix-ym5rzzuq/`. All five runs released their owned
containers, networks, image tags, test ports, sockets and host supervisors.

### Live Admin during deployment service loss

The December 3 baseline at `runs/acceptance-fleet-1naKJFQw/` reproduced
the dashboard's dependence on the simulator supervisor. Killing that host
process made the entire Admin robot endpoint return HTTP 503. The operator's
Scout API and the other camera streams could still respond.

Admin now reads live robot state from Scout's private socket and operation
state from the simulator supervisor. The read of operations has its own
deadline. If it fails, the API marks lifecycle availability separately
and the UI locks simulator Start and Stop. The independent module controls
still use Scout. If Scout itself is unavailable, the UI labels retained
robot rows **Live status unavailable** and locks simulator actions.

The hosted supervisor-loss retest in `runs/acceptance-fleet-FJMjZ8WR/`
kept the original paused Docker Start, returned HTTP 503 for a competing
action while the supervisor was absent, and showed advancing Alpha and
Charlie in the same Admin tab. Admin stopped Alpha's archive and opened
a new one. The saved store contains the old session closed as
`operator_stopped` and a separate session with committed bytes.
The restarted supervisor returned the same Start ID, rejected an
overlapping request with HTTP 409, and let an explicit retry restore
Bravo with its original SDK zero receipt.
The repeat in `runs/acceptance-fleet-f7Lkcj4C/` checked both archive
IDs in Scout and waited for a committed JPEG in the replacement archive
before restarting the simulator supervisor.

The separate mixed Fleet run in `runs/acceptance-fleet-L9E7WBXu/` stopped
only Scout while Admin and the simulator supervisor stayed up. The
dashboard marked all retained entries unavailable and locked actions.
After restarting only Scout, the same Admin tab recovered both offline
Pi entries and the original advancing Gazebo camera session. No physical
kit was connected. A repeat in `runs/acceptance-fleet-2UoJM1bu/` also paired
the operator again in the same browser, opened the Gazebo camera and
verified Drive remained disarmed.

## Paused simulator capacity and lifecycle

The [paused simulator charter](../tests/acceptance/fleet/admin/paused-simulator.md)
runs the actual Gazebo and Hiwonder SDK pairs with a 20-CPU admission
budget. After a normal Bravo Stop, the runner independently inspected the
two live Alpha containers and paused them through Docker. The baseline
in `runs/acceptance-fleet-594d074e29e1/` then admitted Bravo with a
reported 20-CPU reservation for three resident pairs that reserve 30 CPUs.
It also recorded Alpha Stop as succeeded with no SDK zero receipt while
both Alpha containers kept their original paused PIDs. Charlie kept its
camera generation. The baseline is preserved as FAIL.

The Compose adapter now reads all service states in one inventory per
pair. Paused, restarting and removing containers continue to reserve
their pair's configured budget. The supervisor keeps the separate
running-state checks for readiness and SDK recovery. A lifecycle
action on a paused target reports why it cannot proceed and retains the
maintenance hold. Normal Stop still needs the correlated SDK zero and
checks the Docker state after the shutdown command.

The final repeat in `runs/acceptance-fleet-333d13f7aa81/` passed.
Admin showed the 30/20 CPU rejection and kept Bravo stopped. Both
Start and Stop on paused Alpha reported the actual service states
and kept Drive locked. Charlie's frame sequence advanced from 96 to
119 in the same generation. Its normal Stop produced the correlated
SDK receipt and released capacity. Bravo then started at a 20 CPU and
9728 MiB reservation, painted a new camera generation and acknowledged
zero through the SDK. It stayed disarmed.

The SDK startup diagnostics regression in
`runs/acceptance-fleet-d4550017f8ae/` also passed. Admin identified the
missing SDK socket, kept Drive locked, and recovered through the
existing isolated SDK retry. The hosted walk then exercised all three
simulators and shut them down from Admin. Teardown left no test
containers, networks, image tags or listeners.

## Fleet Admin operation journal failure

The [journal failure charter](../tests/acceptance/fleet/admin/journal-failure.md)
uses the normal Fleet deployment and both browser consoles. It prevents
atomic replacement of the disposable operation journal after Bravo has
persisted a correlated Hiwonder SDK zero receipt and begun a real Compose
Stop. No relay, camera or API response is replaced.

The baseline in `runs/acceptance-fleet-595c3d4e7452/` stopped Bravo and kept
its Drive locked while Alpha and Charlie continued supplying new frames.
The Fleet inventory marked deployment unavailable and a competing Admin
request returned `JSONDecodeError`. The supervisor log captured
`IsADirectoryError` at the journal replacement. The browser journey
reported FAIL and preserved the original journal and the screenshot.

The journal now reports a write failure to the supervisor. The private
supervisor API returns a structured HTTP 503, and Admin carries the
diagnostic alongside live Scout inventory. A failed terminal journal
write leaves the maintenance hold in place. Once storage is restored,
reconciliation marks the same operation interrupted and retains the
durable zero receipt. Any later Start uses the existing readiness and
zero-confirmation gates before releasing maintenance.

The repeat in `runs/acceptance-fleet-2c3560f60794/` passed. Admin showed
the write diagnostic and the action returned HTTP 503 with that same
detail. Bravo stayed locked, while Alpha and Charlie advanced in their
existing camera sessions. Restoring the journal exposed the interrupted
operation with its original zero receipt. An explicit Start then produced
a new Bravo camera session and a zero receipt from the new SDK session.
The browser enabled Arm and the host still reported disarmed Drive. The
report is `admin-journal-failure.json`. This journey did not exercise a
physical PuppyPi or an installed Android app.

The final repeat in `runs/acceptance-fleet-d4f163c0004a/` also passed.
While Bravo was in maintenance, Alpha's frame sequence advanced from
315 to 327 and Charlie's from 71 to 83 within their original sessions.
The browser captured the visible diagnostic in
`admin-journal-unavailable.png` and all three ready rows in
`admin-journal-recovered.png`. Teardown succeeded and the test's
containers, networks, image tags and listeners were gone.

The `supervisor-stop-loss` regression passed separately in
`runs/acceptance-fleet-e820e877daaa/`. The operator moved Bravo in Gazebo
through the original SDK before Admin requested Stop. The journal retained its
correlated zero receipt across supervisor replacement. Alpha's
Telemetry stayed operable, Bravo recovered on explicit Start and
disarmed until the operator explicitly armed it, and a later Forward
and Stop produced fresh pose and SDK evidence.

## Fleet Admin response ordering

The [Admin ordering charter](../tests/acceptance/fleet/admin/admin-ordering.md)
ran the real Compose supervisor from the separately paired dashboard. Its
Chromium routes held complete responses from Admin before delivering them.
The browser trace recorded the row label and the actual buttons' disabled
state each time either changed.

In `runs/acceptance-fleet-mO9ZSicR/`, a pre-Start inventory response
changed a running operation from **Starting** to **Stopped** and enabled
Bravo Start and Alpha Stop. Later, a delayed HTTP 202 changed a completed
**Stopped** row back to **Stopping**. The supervisor's operation IDs and
journal states confirmed both discrepancies.

Fleet Admin now reads simulator status from the inventory endpoint.
Finishing a request discards the pending inventory read and starts a new
one. Controls stay locked until the new read completes. Only that read
may publish its result. The browser times out an inventory read after
four seconds and an action acknowledgement after thirty seconds.
The existing journal remains responsible for operation lifetime.

The same charter passed on the rebuilt image in
`runs/acceptance-fleet-jCwXILrA/`. The delayed pre-Start response
left **Starting** in place with the lifecycle buttons locked.
The delayed Stop acknowledgement preserved **Stopped**.
Reloading Admin before another Start acknowledgement arrived followed
the same operation ID to **Ready** with exactly one Start request.
Bravo returned disarmed with a new camera source. Alpha and Charlie
kept their original containers and advancing camera sources.
`admin-ordering.json` contains the browser traces and journal
observations. The run preserved screenshots and removed its owned
Compose services and listeners.

The same image passed the supervisor-loss regression in
`runs/acceptance-fleet-1JLTkBNk/`. Live inventory and Alpha's
Telemetry Stop/Start remained usable during supervisor loss. The
replacement supervisor preserved the accepted operation, refused a
competing Stop and recovered Bravo on an explicit retry. Bravo returned
with the original SDK and disarmed Drive. Cleanup removed the test
containers, networks and management sockets, and closed the two ports.

### Robot-scoped Modules with two Admin sessions

The [module ordering charter](../tests/acceptance/fleet/admin/module-ordering.md)
stopped an actual Alpha Telemetry writer from one paired Admin browser and
started a replacement from another. The first browser had already observed
the running replacement when the original Stop response arrived.
`runs/acceptance-fleet-7Z1825su/` shows the old dashboard reverting to
**Stopped** and offering **Start recording**. Opening Bravo's Modules
rendered the panel outside the robot row. Stopping only Scout also left a
recording control enabled after the module refresh returned HTTP 503.

The Modules panel now sits inside the selected robot's row. It uses the
same request lifecycle as Fleet inventory. Action acknowledgements trigger
a current read. A newer read supersedes the previous one. Leaving a robot
row cancels its browser requests, and a failed read keeps the last
snapshot visible with module actions disabled.

The first retest in `runs/acceptance-fleet-z7EwJzhx/` passed all three
checks but collapsed the open Telemetry row on Scout recovery. The final
build preserves the disclosure through inventory and warning changes.
In `runs/acceptance-fleet-NQ5WjVVu/`, releasing Alpha's older response
left its replacement archive recording. Bravo's controls stayed scoped
to Bravo after releasing the prior Alpha read. Bravo locked its actions
after the 503 and kept the Telemetry row open when Scout returned. The
same Admin tab could again stop and start the archive. The Operator API
still listed the previous archive IDs.

The Admin lifecycle ordering regression passed after sharing the request
code in `runs/acceptance-fleet-EmmjNkp1/`. The final build also passed the
standalone Admin archive recovery in `runs/acceptance-compose-7yIDp25H/`.
That run used a 1 MiB quota, retained the original JPEG SHA-256 and
observed Live advance after reopening the archive. The test sessions
removed their owned containers and closed their listeners.

### Module actions with details closed

The Admin rows now put the applicable recording or worker action beside
the module summary. The native disclosure still holds the supporting
runtime, storage and diagnostic information. Buttons use the existing
authenticated Admin operations and retain their robot scope, pending
state and stale-inventory lock. An action error stays visible below its
row even when diagnostics are closed.

The first hosted layout run in `runs/acceptance-fleet-56bb5d9b435a/`
found a 42 px recording action because the standalone Admin style
overrode the shared control height. The Admin entry now imports the
shared disclosure styles and the module action uses the 44 px
control-height token.

The rebuilt browser journey in `runs/acceptance-fleet-3f2df4a81c39/`
confirmed touch targets of 146 × 44 px at 1160 × 780 and 667 × 375,
and about 110 × 45 px at 390 × 844. Two Admin sessions stopped and
started the Alpha recorder from collapsed rows. The original archive
remained available and Alpha's frame sequence advanced from 290 to
349 in the same camera session. The stale action reply, robot switch
and Scout outage/recovery checks also passed.

In `runs/acceptance-fleet-968f4abf67f2/`, the same collapsed-row controls
started and stopped Bravo's original CPU SAM/Cutie worker. Scout painted
the tracked frame while Alpha moved 8.19 cm during the measured inference
interval and Charlie wrote a matching archive JPEG. Stopping Bravo from
Admin produced `TRACKING_WORKER_STOPPED`, a closed stream and no pending
inputs. This verifies the concurrent workload and module action. The
sustained 5 FPS tracking gate remains failed.

The archive isolation regression in `runs/acceptance-fleet-05684360b238/`
also passed. Bravo reached the test archive quota while its live camera
advanced. Admin retained the failed archive and started a new writer.
The test compared the recorded JPEG bytes before and after retention,
checked independent peer archives and preserved all three live source
sessions. The three completed deployments released their test resources.

## Recording storage fault and Replay

The [recording charter](../tests/acceptance/fleet/evidence/replay.md) first downloaded a
completed Alpha session from Replay and saved the first stored JPEG's
checksum. It then held an actual SQLite write reservation during a new
recording. Alpha displayed `database is locked` while live frames advanced.
After release, the recorder had no active ID but Replay still called the
failed session `recording`, with five committed samples. The baseline run is
`runs/acceptance-fleet-LoWz1yiZ/`.

The recorder now closes sample admission on the first writer failure and
retains one pending terminal update for that robot. It retries only that
update at the normal recorder cadence. Camera and control have no dependency
on retry progress. While the database still holds the previous recording
row, the browser displays **Finalizing recording** and disables starting
another session. Once the writer can commit, Replay reports the failed
session with its original samples and admits a later recording.

The retest in `runs/acceptance-fleet-vA92Rycp/` exited successfully. During
the write reservation, Alpha live advanced and the camera tools showed a
disabled **Finalizing recording** action. Bravo had no recorder error.
After release, Alpha's failed session retained five samples, and a new
session completed with six. The original browser export matched the
subsequent response, and the source JPEG retained the same SHA-256. When
delivery of a real Alpha Replay detail response was delayed across the
switch, Bravo opened its empty Replay list and returned HTTP 404 for
Alpha's export. Alpha and Bravo were disarmed. The screenshot, recorder
status, export and cleanup are retained with the run. This case covers a
temporary SQLite writer reservation. Disk exhaustion is a separate case.

The final `all` rerun in `runs/acceptance-fleet-EKplCBco/` also passed the
existing registration, operator handoff and relay-loss, Admin lifecycle,
SDK-only loss, and CPU-budget charters against the current build. No owned
container, private network, image tag, management socket or listener
remained after exit. The separate `supervisor-loss` and `replay` modes
provided the two fault results above.

After the camera buffer extraction, `runs/acceptance-fleet-d78ba30d5bef/`
repeated the real writer-reservation workflow with an explicit live eviction
check. Scout returned `FRAME_UNAVAILABLE` for the original frame ID on the
live JPEG endpoint. Replay still returned the original SHA-256 for that
image and the same complete metadata as the browser's first export. The
Drive latency charter also passed on the rebuilt buffer in
`runs/acceptance-fleet-708f09f894f0/`, including continued camera paints
and explicit re-arm after expiry.

### Recording across an Admin Stop and Start

The [recording restart charter](../tests/acceptance/fleet/evidence/recording-restart.md)
keeps Scout running and records Bravo while Admin stops and starts only
that simulator. The original deployment kept appending the last frame ID
while the camera was disconnected. Replay displayed the previous JPEG
at a sample inside the outage. The recorder now exports
`CAMERA_DISCONNECTED` samples without a frame ID, while the recording
continues with accepted events and later images from the new source.
Replay keeps the scrubber below a fixed viewport across images, gaps,
loading and retry states.

## Telemetry quota and recovery in Fleet

The [archive isolation charter](../tests/acceptance/fleet/evidence/archive-isolation.md)
ran three Gazebo/Hiwonder simulators with separate Telemetry stores and a
1 MiB logical quota per robot. The baseline in
`runs/acceptance-fleet-8izoaz0a/` passed archive isolation and recovery but
failed the Admin diagnostic. Bravo's quota stopped its writer while the
Admin row reported the general `TELEMETRY_UNAVAILABLE` code.

The Telemetry row in **Fleet Admin → robot → Modules** now reports Live
collection and Archive recording independently. Scout returns the exact
writer error code when available. The Admin status query reads the in-memory
collector and archive state without touching archive history.

The hosted retest in `runs/acceptance-fleet-9F3jPasr/` showed
`TELEMETRY_STORAGE_QUOTA`, **Live collection · Running**, and
**Archive recording · Fault** for Bravo. The Operator browser painted a
new frame from Bravo's original camera during the fault. Alpha and Charlie
started distinct recordings from Admin and committed new JPEGs during
Bravo's outage. Alpha returned HTTP 404 for Bravo's archive ID.

**Keep archive & start recording** retained Bravo's failed session and
its original JPEG SHA-256, then created a recording that committed a new
JPEG. Admin returned to **Archive recording · Recording**. All three Live
stream IDs and both peer recording IDs survived Bravo's recovery.
`archive-isolation.json`, `bravo-archive-full.png`,
`bravo-archive-resumed.png`, and `cleanup.log` accompany the run.

The final build repeated the charter in `runs/acceptance-fleet-rpdLoyNr/`
with no browser errors. The Telemetry and mobile component suites passed
37 tests. Both hosted sessions cleaned up their own containers, networks,
image tags and management sockets, and the two browser ports closed.
This case exercises the per-robot archive quota in simulation.

## Checklists and exported observations

The [checklist charter](../tests/acceptance/fleet/evidence/checklists.md) uses an
operator-selected crop from an Alpha Gazebo camera frame to create a
Library reference. The operator then creates a checklist and records
assertions. The assessment uses the existing recorded-evidence rules.

In `runs/acceptance-fleet-3f84KwBp/`, the first captured observation and
the painted JPEG had the same frame ID but different capture timestamps,
separated by 1 ms at JavaScript date precision. The relay client computes a
host-clock estimate on each read. The camera loop was replacing the
buffered record when a poll returned the same source identity. The buffer
now retains the original timestamp, pixels and JPEG for that identity.
The repeat cannot extend the capture's freshness. A conflicting repeat
disconnects the camera and exposes `CAMERA_SOURCE_CONFLICT`.

The previous Checklist button used host frame readiness. An empty
frame ID could reach the runtime's latest-frame lookup. The button now
requires a fresh displayed image and the observation API requires a
nonempty source ID. New observations retain the captured frame ID in
their provenance.

The built Fleet in `runs/acceptance-fleet-aL3e4Rp4/` passed these
operator transitions in Chromium:

- The initial assessment was **Unknown** with an enrollment reference
  and no recorded observation. A clear operator assertion produced
  **Pass**. A later view marked **Obstructed** produced **Unknown**.
  The historical Pass remained available.
- The browser downloaded the historical report ZIP. Its JSON matched the
  selected report and the exported observation image matched its stored
  SHA-256. Bravo showed an empty report list, and Alpha reopened its
  original report after switching back.
- With a real JPEG response held before delivery, the host reported a
  fresh frame and the browser had no painted image. **Capture & record**
  stayed disabled. An explicit empty frame ID returned HTTP 422 and the
  observation count stayed at two. Releasing camera delivery let the
  operator save a new record whose frame ID and capture timestamp matched
  the paint event.

See `checklists.json`, `alpha-delayed-camera.png`,
`alpha-historical-pass.zip` and `cleanup.log`. The disposable run
closed its browser ports and removed its Compose containers and network.

The same image build passed the Drive browser-loss charter in
`runs/acceptance-fleet-sg8xerHL/`. Gazebo displacement over each
500 ms settling window was 0.64 cm after direct browser loss, 0.21 cm
after lease expiry on a half-open control connection, and 0.42 cm after
explicit Stop. The old input was rejected. The browser armed again
explicitly and measured a new movement before the final Stop. Its
Compose services and ports were also cleaned up. The full pytest
suite passed all 341 cases.

## Library history, rename and archive

The [Library charter](../tests/acceptance/fleet/evidence/library.md) created two
operator-labelled reference crops from Alpha's live Gazebo view. It
recorded separate observations through Missions, then assessed the first
object and retained its report.

In `runs/acceptance-fleet-wVDlyhe2/`, the browser held the successful
rename response for the first object. After the operator closed that
dialog and opened the second object's history, releasing the response
replaced its title with the renamed first object. The second object's
image and station were still displayed. In the next case, failed
delivery of a valid history response left the dialog in
**Loading evidence…** with no retry control.

Library now mounts a separate history dialog for each selected object.
The dialog owns its reads and visible mutations. Leaving it cancels
history loading. A rename or archive may still complete on the host and
refresh the gallery. It cannot change a different object's dialog. A
failed history read shows a local error and a Retry action.

The first retest in `runs/acceptance-fleet-kNkoWAV1/` exercised the
fixed dialogs, but the uploaded reference crops were black. The
browser test read a live image element without waiting for the specific
source image to decode. Both charters now obtain the JPEG via
Scout's Capture action and decode that immutable input before cropping.
The Library test checks the colors and distinct stored reference hashes.

The corrected run in `runs/acceptance-fleet-56JxYTt0/` retained
`library-reference-frame.jpg` and both reference crops. The delayed
rename kept **Orange block**, its original history image and
**Present · Table** visible. The same dialog retried its failed history
read successfully. Archiving the renamed object removed it from the
active gallery, and the original evidence PNG and saved report remained
unchanged after switching to Bravo and back.

Checklists also passed with the corrected capture source in
`runs/acceptance-fleet-WqeFUuuh/`. The same app build passed the
11-view landscape walk at 900 × 420 and 667 × 375 in
`runs/acceptance-fleet-ltexwoDl/`. These runs removed their own
Compose containers and closed their listeners.

### Reference upload rejection and a late save

The expanded [Library charter](../tests/acceptance/fleet/evidence/library.md) used
two actual Gazebo reference crops. One request included the original Blue
PNG and a deliberately truncated copy. In
`runs/acceptance-fleet-BMZw69o4/`, Scout rejected the entire request with
HTTP 422 and the library stayed empty. The native upload dialog did
not display the server's reason. The same run held the genuine successful
save response for Orange. The operator closed that upload and opened a
new draft. When the old response arrived, the new draft closed too.

The upload feature now owns one in-flight request per operator document.
Each open dialog owns its draft and rejection message. An acknowledged
save refreshes the gallery even if its original dialog closed. Completion
can close only the dialog that submitted it. The API composition now mounts
dedicated Library and Room routers for both single-robot and Fleet
deployments. The raw model sighting read lives beside the other model
history readers.

The repeat in `runs/acceptance-fleet-799SnqLg/` displayed the reason
inside the dialog. Retrying with the original file created one reference
whose decoded 100 × 100 PNG matched pixel for pixel. The new draft kept
its name and selected file after the old save updated the gallery.
History retry, rename, archive, evidence and report checks also passed.
At 900 × 420, the screenshot still showed the Save action below the
viewport. The next two runs measured that zero and then 28% of the
button intersected the viewport after rejection.

The final repeat in `runs/acceptance-fleet-hZfaP6U7/` passed all six
Library stages. At 900 × 420, the compact form kept both the error and
the entire Save action visible. The screenshot is
`library-invalid-reference-batch.png`. A new draft kept Save disabled
while the old request was outstanding, then became actionable with its
name and file intact. The saved evidence still matched the original
decoded crop. The run closed its two listeners and removed its three
Gazebo/SDK pairs, Scout, Admin, test network and image tags.

The extracted Room router passed the existing six-stage browser walk in
`runs/acceptance-fleet-tYkhPdHX/`, including delayed answers, export,
recorded timing uncertainty, and Alpha/Bravo store isolation.
The final browser build also passed the 11-view landscape walk at
900 × 420 and 667 × 375 in `runs/acceptance-fleet-aaR34aqB/`. The
full Python suite passed all 341 tests.

## Recorded Room query ordering and export

The [Room query charter](../tests/acceptance/fleet/evidence/room-queries.md) captures
a real Alpha Gazebo frame, fully decodes its JPEG before cropping, and
records distinct operator assertions through Missions. Its point and
interval queries use the recorded-evidence service.

In `runs/acceptance-fleet-RpFDgqev/`, the browser held the successful
Blue query while the operator opened Orange's previously saved answer.
Releasing the Blue result replaced the chosen Orange card. Changing the
question left an older answer beneath the form, and the answer omitted
its question type. The actual stored results and the browser screenshot
are retained under that run.

The question workspace now associates a result with the submitted draft
or explicitly selected saved answer. Editing a query clears the previous
answer. The server still stores a completed query when the operator has
moved on. Each displayed result names its question type. Opening a saved
answer cannot be overridden by an earlier request.

The retest in `runs/acceptance-fleet-jO0Hq0iu/` kept Orange's selected
answer while Blue's completed query appeared in Saved answers. The
downloaded Orange JSON retained the same answer and observation IDs, and
the referenced PNG matched its stored SHA-256. The **Seen during** and
**Stayed throughout** questions both returned **Unknown**. The relay's
host-clock estimate had no verified capture interval. Changing the
region hid the previous interval result. Bravo had no Alpha answers,
and returning to Alpha restored the original saved result.

The same build passed the 11-view landscape walk at 900 × 420 and
667 × 375 in `runs/acceptance-fleet-YyiIBx3S/`. A separate export
repeat in `runs/acceptance-fleet-PpafJR0u/` passed at 900 × 420.
Its screenshots also showed the earlier layout problem at a wider
browser viewport. The Room pane was narrow despite the wide window,
so side-by-side regions and query controls clipped the date fields.

The Room workspace and time controls now wrap according to their own
available width. The final repeat in `runs/acceptance-fleet-j6kWuQsT/`
observed a 263 px Room workspace at both tested browser sizes. The
question panel used the full 263 px row, and each date field used its
own 237 px row. The operator exported the same selected answer in
the 900 × 420 viewport. The 11-view landscape regression passed on the
final build in `runs/acceptance-fleet-Uc8Z7hMa/`. Both hosted sessions
cleaned up their test containers and listeners.

## Reverse, turns and the touch joystick

The [directional input charter](../tests/acceptance/fleet/operator/drive/drive-directions.md)
uses the actual Drive UI at 1200 × 720 and an 844 × 390 Chromium
touch context. Reverse, keyboard Turn left, Turn right interrupted by
global STOP, and a diagonal touch interrupted by touch cancellation
all require actual signed Gazebo movement and an original SDK command.
The charter measures the native 500 ms endpoint and verifies both
Fleet peers retain their original camera and SDK sessions.

The first run `runs/acceptance-fleet-1107daf194d5/` measured
2.52 cm of reverse travel and 5.58 cm of forward travel with
0.059 rad of yaw from the diagonal control. The initial harness
incorrectly expected a global Stop receipt during armed neutral and
pressed the left key before the button became enabled. The actual
neutral stream after Reverse advanced SDK stop count from 3 to 29
in under two seconds while the relay remained armed. The SDK was
reexecuting the acquired zero callback on already neutral input.

The guest now executes the first moving-to-zero input and coalesces
subsequent idle neutral intents. Host lease and acknowledgement
handling remain unchanged. Explicit forced halt still executes from
idle. The [wire observation](72-simulation-calibration.md#observe-the-original-servo-packet-boundary)
confirmed that the original Stop path can request a 100 ms target on
the physical driver interface. The software capture does not measure
the board, actuator response or physical stopping distance.

The original SDK probe `runs/sdk-stop-order-2za_xi7v/` confirmed one
moving-to-zero command and one new stop count. Two further neutral
intents left both counts fixed. A later explicit halt from idle
incremented only the stop count. The browser repeat
`runs/acceptance-fleet-fbb54fcf3c27/` confirmed stable SDK counts during
the three armed-neutral intervals. Left and diagonal touch passed,
while Reverse exceeded the 1 cm endpoint at 1.16 cm. Turn right
stopped at 0.81 cm but its explicit halt triggered a second SDK stop
when the command owner connection closed after receipt.

After the simulator admits an authority-revoking command, the relay
now clears that connection's disconnect ownership. An armed neutral
retains ownership, and losing that connection still invokes the
disconnect halt. The isolated TCP test exercises both cases over the
normal relay wire protocol. Regular physical relay handlers retain
their existing ownership behavior.

The final hosted repeat `runs/acceptance-fleet-1ac8ecc684a3/` passed
all four journeys with the standard Fleet CPU profile. Original command
and stop counts stayed unchanged after each first observed zero. The
two peer cameras advanced with the same SDK sessions and no new motion
commands. Native endpoint results follow.

| Gesture | Measured motion while held | 500 ms planar endpoint | Signed yaw endpoint |
| --- | --- | ---: | ---: |
| Reverse and pointer release | 2.69 cm backward | 0.044 cm | +0.0005 rad |
| Turn left and keyboard release | +0.050 rad | 0.138 cm | +0.0011 rad |
| Turn right and global STOP while held | −0.065 rad | 0.419 cm | −0.0569 rad |
| Upper-left joystick and touch cancellation | 6.65 cm forward with +0.063 rad yaw | 0.376 cm | +0.0158 rad |

The 1 cm bound here covers planar motion. The yaw values are
observations. The touch case used Chromium's real input pipeline with
a touch emulator. Physical Android and actuator acceptance remain
separate.

The watchdog-latching build repeated all four successfully in
`runs/acceptance-fleet-0181fc9acad5/`. The largest planar endpoint
was 0.47 cm during the right-turn global STOP. All SDK stop counts
remained unchanged between the first observed zero and the end of
each measurement window. The directional, timeout recovery and
browser-loss deployments released their owned resources.

The current Compose rebuild passed another four-input repeat at
`runs/acceptance-fleet-aa9741b71926/`. The native 500 ms planar
endpoints were 0.127 cm for Reverse, 0.229 cm for Turn left,
0.471 cm for Turn right and 0.126 cm for diagonal touch cancellation.
The prior failed directional repeat and the separate 25 cm/s stop
sweeps remain part of the evidence for the same controller.

## Wall and cube contact on the Drive console

The [obstacle charter](../tests/acceptance/fleet/operator/drive/drive-obstacles.md)
turned the earlier near-contact investigation into a repeatable hosted
Fleet journey. It uses the current room from the running Gazebo service,
native contact and pose observers, and the original joystick SDK.
Each sandboxed placement uses the Gazebo pose service once with Drive
disarmed. The motion after placement comes from holding the actual
Forward button in Chromium.

The latest standard matrix run, `runs/acceptance-matrix-iglity9v/`,
passed both approaches on the combined runtime. The test samples
Gazebo's original contact manager inside the physics process to avoid
per-step telemetry load. The unchanged wall and cube checks observed
27 and 29 contact samples, measured body origins short of each
fixture's boundary, and confirmed new SDK zero receipts. The run and
comparison against the original global observer are in the
[native contact observer report](../tests/acceptance/fleet/operator/drive/drive-obstacles.md#sample-the-native-contact-manager-in-the-simulator).

The first run `runs/acceptance-fleet-e71b22b2783d/` used the standard
8-CPU quota period and reached the disarmed wall fixture. An original
SDK RPC then completed its guest send 43.7 ms before the deadline,
but the bridge completed its read 53.7 ms after that send. Arm stayed
locked and neither held contact trial ran.

The short-period repeat `runs/acceptance-fleet-ab98c98d3949/` passed
both trials with an 8-CPU cap and a 20 ms Alpha quota period. The rear
wall registered 15 sampled contacts with the wall trim, and the signed
body-origin limit remained 8.80 cm short of the nearest collision
plane at its farthest sample. The orange cube registered 21 contact
samples and the origin stayed 9.12 cm short of the cube's projected
collision plane at its farthest sample. The original SDK stop counts
advanced and both peers kept their camera and SDK sessions.

Manual review of `rear-wall-held.png` and `orange-cube-held.png`
shows the contacted surface occluding the world behind it. This is
paired camera and simulation-body evidence for those approaches.
The origin bound does not measure the minimum mesh clearance.

The repeat with the supported `prepare-compose --cpu-period-us 20000`
entry point in `runs/acceptance-fleet-e24fc7107311/` passed both
approaches. Docker reported `CpuPeriod=20000` and `CpuQuota=160000`
on Alpha Gazebo, and the supervisor counted ten CPUs per pair
including the two-CPU SDK. It recorded 15 wall contacts and 16 cube
contacts. The closest sampled body-origin projections were 9.07 cm
and 9.51 cm short of their respective box boundaries. The run retains
the native observations, both held-input screenshots and
`contact-body-clearance.png`.

With the same CLI-prepared quota, the hosted
`runs/acceptance-fleet-542a839fbc9b/` recovery repeat also passed.
The original session recovered after the recorded 120.1–120.3 ms
pause. The 450.0–450.2 ms pause kept Drive disarmed and retained
the SDK heartbeat-expiry fault. These tests released their owned
Docker resources and listeners.

## Abrupt browser loss during Drive

The [browser-loss charter](../tests/acceptance/fleet/operator/drive/drive-loss.md) used a
real SIGKILL while Alpha was moving and the Chromium pointer still held
Forward. The first hosted run, `runs/acceptance-fleet-DfHNdQ1U/`, observed
disarm with reason `operator_disconnected` and a new bridge zero
acknowledgement within 27 ms of the kill signal. The original SDK stop
counter advanced on a later camera diagnostic. The first cached pose and
the pose 500 ms later were 1.83 cm apart. The cached pose timestamp can
precede the bridge ACK, so the measurement covers the window around ACK.
The result exceeded the charter's exploratory 1 cm bound.

The Drive header now reads **Zero command acknowledged**. The SDK stop
counter and sampled Gazebo pose describe separate stages of the same
shutdown path. The copy change preserves the existing drive lease, command
path and controller. Exact physical stopping distance requires a different
test environment.

An intermediate half-open run, `runs/acceptance-fleet-Q4YN27a9/`, observed
`command_expired` with the original upstream still connected, then
`NOT_CONTROLLER` on the retained heartbeat. It also revealed a sampling
gap in the assertion: the ACK response still contained a previous SDK
snapshot, and the next camera poll showed one more counted command and a
newer stop counter. Those samples do not locate the last SDK command
relative to the bridge ACK. The retest checks SDK activity against a fresh
stop snapshot and separately retains the ACK timing.

The complete repeat in `runs/acceptance-fleet-ytJc4wO6/` passed on the same
original-SDK profile. It records bridge timing, SDK status and measured
pose separately.

| Transition | Actual observation |
| --- | --- |
| Direct Chromium SIGKILL | Scout observed the new bridge zero ACK in 23.6 ms, with `operator_disconnected`. Distance around the ACK was 0.16 cm. The first measured sample timestamped after ACK to the end of the window was 0.02 cm. |
| Chromium SIGKILL with the original upstream retained | Scout reported `command_expired`. The observer saw bridge zero 411 ms after retaining the browser heartbeat and saw the newer SDK stop counter at 465 ms. The configured lease was 450 ms since the last accepted motion command. |
| Deliver the held heartbeat | The original connection returned `NOT_CONTROLLER` and the host recorded the same sequence in its rejection diagnostics. The SDK command counter did not increase after the fresh stop snapshot. Gazebo changed 0.20 cm across the later sample window. |
| Open a new browser | Drive displayed **Zero command acknowledged** while disarmed. Explicit Arm allowed movement. Release returned the command to zero, and explicit STOP obtained a new ACK. |

Both peer cameras advanced on the same source IDs with unchanged SDK
motion counters. The earlier windows of 1.83 cm and 1.53 cm around ACK
remain counterexamples to a universal 1 cm bound. The successful repeat
qualifies the observed authority and browser recovery path and provides
a timestamped pose comparison for that trial.

The recovery prompt now follows the same readiness state as the Arm
button. In `runs/acceptance-fleet-0bj1jm9V/` Chromium showed **Press Arm
controls to continue** once available. Copy error
returned `command_expired: Control lease expired.` with the same visible
hint. The direct and retained-connection cases both passed again. The
observer saw bridge zero in 31.6 ms after the direct kill and 356 ms after
withholding the heartbeat in the half-open case. The earlier failed pose
windows remain recorded.

The separate synthetic browser suite passed all 11 teleoperation regressions.
In the denied-clipboard case, the manual selection kept its existing report
and focus when the live hint changed from waiting to explicit Arm. That
fixture checks presentation only. The actual Fleet clipboard result is in
the hosted run above.

### Timestamped stop windows and STOP while Forward is held

The [Drive loss charter](../tests/acceptance/fleet/operator/drive/drive-loss.md)
now retains the distinct pose samples around the actual adapter ACK.
It checks coverage and the existing 500 ms endpoint bound separately.
The browser also presses the visible STOP button by keyboard during a
held Forward pointer gesture and verifies that releasing the pointer
afterward cannot restore motion authority.

On the three-robot Compose run `runs/acceptance-fleet-18FTfi3R/`,
keyboard STOP returned HTTP 200 and Scout observed the zero ACK after
28 ms. The input event log had only `pointerdown` at ACK. The SDK stop
counter advanced later. The disarmed state remained after pointer
release and no additional SDK motion command was counted.

The same run preserved a failure of the original exploratory 1 cm bound.
After direct Chromium loss, the endpoint comparison around ACK was
1.84 cm. The last pre-ACK pose was received 49 ms before ACK and the
first post-ACK pose 53 ms after ACK. The observed peak displacement
from that first post-ACK sample was 0.17 cm. Camera-relayed observations
therefore leave the motion within the 102 ms bracket unresolved.
The original test result remains failed. The half-open case rejected
the unchanged retained input and the other simulator cameras advanced
through the test.

The independent ROS observer repeated the four cases in
`runs/acceptance-fleet-kAwsbBM0/`. It saved 338 original callback
snapshots and exited cleanly. Each post-ACK window contained 26
distinct native samples, with a maximum gap of 29 ms. All four
original endpoint checks passed on this repeat.

| Case | Trigger to adapter ACK | Trigger to sampled window end | Sampled peak from first post-ACK pose |
| --- | --- | --- | --- |
| Direct Chromium loss | 9 ms | 0.48 cm | 0.48 cm |
| Retained socket with no further heartbeats | 486 ms | 8.41 cm | 0.27 cm |
| Explicit Stop after release | 47 ms | 0.51 cm | 0.56 cm |
| Keyboard STOP with Forward held | 19 ms | 0.23 cm | 0.23 cm |

The trigger is the test runner's local dispatch or the point where it
stops forwarding heartbeats. The holdout case traversed most of its
distance before the bridge ACK and within the existing lease shutdown
path. Each displacement uses sampled poses. It cannot locate motion
inside the remaining observation gaps or establish physical braking.

The [direct-loss sweep](../tests/acceptance/fleet/operator/drive/drive-loss.md) ran
in `runs/acceptance-fleet-rUmOriIR/` with the denser observer. All eight
windows had both relay and native coverage. The four extra trials
each exceeded the existing exploratory endpoint bound. The native
observer also measured more than 1 cm of residual displacement after
its first post-ACK pose in two trials.

| Additional hold observed | Trigger to adapter ACK | Original endpoint check | Sampled peak from first native post-ACK pose |
| --- | --- | --- | --- |
| 55.7 ms | 11.2 ms | 1.06 cm | 0.46 cm |
| 105.0 ms | 11.7 ms | 2.08 cm | 1.35 cm |
| 181.5 ms | 8.4 ms | 1.53 cm | 1.17 cm |
| 255.4 ms | 10.5 ms | 1.73 cm | 0.27 cm |

For the two larger native residuals, the first pose arrived 18.3 ms
and 3.3 ms after ACK, respectively. These samples establish residual
motion on the native simulator after the adapter ACK. They do not
isolate when the vendor SDK changed its targets within that interval.
The held-heartbeat rejection, peer continuity, independent STOP and
explicit rearm still passed. The sweep exited 1 for the endpoint failures,
the observer wrote 692 samples and exited zero, and teardown removed
the owned containers, image tags, network and listeners.

### Original SDK callback and Gazebo target publication

The host now records three bounded observations for a moving stop.
The relay records the halt that revokes an armed epoch. The pinned OEM
callback wrapper records entry and return for the transition to zero.
The Gazebo bridge records its first joint-target publication carrying
that transition, with the same SDK session and stop counter. An idle
zero callback leaves the most recent moving transition available for
correlation. The timestamps use the host's wall clock.

The [Drive loss sweep](../tests/acceptance/fleet/operator/drive/drive-loss.md) on the
rebuilt SDK-backed Fleet in `runs/acceptance-fleet-BVkQbbUj/` matched
all seven moving stops. The existing release-then-STOP case measures
its new bridge ACK and pose as an already-neutral case. Across the
seven moving stops:

| Stage | Measured range |
| --- | --- |
| Bridge ACK to original zero callback entry | 9.5–23.1 ms |
| Original zero callback entry to return | 0.4–3.3 ms |
| Callback return to first matching joint-target publication | 6.1–9.3 ms |

The +95 ms direct loss exceeded the original threshold with 1.57 cm
around ACK. Native samples measured a 1.27 cm peak from the first
post-ACK pose and a 0.85 cm peak from the first pose after target
publication. Each peak has its own reference pose. The wrapper calls
the existing `VelocityAutogaitFun`, whose zero branch requests
`move_stop(servo_run_time=100)` followed by the stance configuration.
Callback return and the subsequent ROS publication do not establish
that the joints or body have settled. Four original endpoint checks
failed in this run. The rejection of a retained input and the explicit
recovery checks remained observable.

The final repeat `runs/acceptance-fleet-quxqxIdk/` matched all seven
moving stops again and retained 773 ModelStates samples. The three
original endpoint failures were 1.48 cm (+95 ms), 1.26 cm (+170 ms)
and 1.75 cm (+240 ms). Across the two runs, ACK preceded callback
entry by 9.5–23.4 ms, the callback took 0.4–5.7 ms, and publication
followed its return by 6.1–16.5 ms.

The observer measured more than 1 cm even from the first pose after
publication in three cases on the final repeat. These were the
half-open connection (1.04 cm), +95 ms direct loss (1.12 cm), and
+240 ms direct loss (1.03 cm). The first publication carries the stop
event and the snapshot's pulse sequence. A snapshot can still contain
held per-servo targets. The measurements locate residual motion past the
recorded publication and leave the first post-stop pulse for each joint,
joint convergence and physical braking separate. A shorter dispatch
interval alone has no demonstrated 1 cm guarantee.

### Accepted servo pulses and measured joint response after Stop

The original board rejects a pulse of 499 µs and keeps its previously
accepted target. The previous adapter advanced that target's timestamp
and the global freshness clock anyway. The focused regression loads the
actual board method from the pinned device backup. It fails on the adapter
copied into the previous Fleet run and passes with the current adapter.
The virtual board now stamps only accepted writes, including genuine
clamps. Rejected attempts still count as rejections. The before and after
logs and source fingerprints are saved in
`runs/acceptance-fleet-DgRmpPQa/`.

The same run hosted three SDK-backed Gazebo robots and drove Scout through
the [stop charter](../tests/acceptance/fleet/operator/drive/drive-loss.md). It matched
all seven moving stops to the first actual publication and native world
and joint observations. Six first publications contained zero
board-accepted writes after the zero callback returned. The half-open
transport case contained six of eight. This timing comparison describes
the age of each latched target.

Five cases reached a published snapshot with all eight target writes
after callback return, 14.3–24.4 ms after their first publication. Their
measured maximum joint error relative to that refreshed snapshot reached
0.025–0.033 rad on the best observed samples, within the existing 0.04 rad
joint tolerance. Against the initial publication, none of the seven
windows contained an observed sample with all joints inside that
tolerance. The +45 ms and +170 ms direct-loss cases had no observed
all-eight refreshed publication in their windows. The SDK may hold
targets without writing them again.

The raw joint record for those two cases still shows maximum sampled
joint-angle changes of 0.252 and 0.253 rad after the initial publication.
The analysis compares each joint with its first measurement after that
publication. See `joint-excursion-from-raw.json` in the run directory.

The original endpoint check failed in three direct-loss windows
(+45, +95 and +170 ms), at 1.65, 1.35 and 2.14 cm. The +170 ms case
still moved 1.72 cm from the first native pose after the initial
publication. The independent observer saved 710 samples with
`JointState` and `ModelStates` provenance. The full-refresh timestamps
and measured joint errors remain simulator evidence.

The separate SDK-only loss repeat `runs/acceptance-fleet-M3HyFZfj/`
passed on the same adapter. After killing Bravo's SDK under Drive, its
camera kept advancing and Admin preserved the maintenance hold with
only a bridge receipt. Admin Start obtained a correlated zero receipt
from the replacement SDK and a new Bravo camera source. Explicit Arm
then moved Bravo 11.07 cm forward and obtained a new Stop ACK. Alpha
and Charlie retained their original sessions and containers. Both
test deployments released their owned resources. The full Python suite
passed 342 tests.

### Requested servo duration and the last changed stop target

The acquired `PWMServoControl.setPulse` clamps the requested duration
before calling the original board interface with seconds. The virtual
board now retains that accepted duration along with each pulse and its
write time. A rejected pulse preserves the prior duration and timestamp.
The original driver applies its per-index conversion to those pulse
positions. Scout records the first and the latest changed publication
for each moving SDK stop, together with the requested durations and
the monotonic publication clock. This is additional evidence on the
existing control path. The Gazebo bridge still publishes its joint
position targets through the original controller interfaces.

The [duration charter](../tests/acceptance/fleet/operator/drive/drive-loss.md) compares
native joint feedback and body poses with the latest changed target in
the sampled stop window. The board's duration field describes the
request to the firmware. It does not identify the firmware execution
time or Gazebo's joint trajectory. The accepted command and controller
callback therefore remain distinct from the measured joint response.

The hosted sweeps `runs/acceptance-fleet-mm11RDOO/` and
`runs/acceptance-fleet-7eJ0tsbA/` each recorded seven moving stops and
one already-neutral Stop. Their independent observers saved 689 and 702
native pose and joint samples. All fourteen moving stops had complete
SDK publication and duration evidence. The first stopped publications
held 0 ms durations for all eight servo writes. The latest changed
publications appeared 11.9–36.8 ms later and carried at least one
100 ms request in each case.

| Browser-loss case | Original endpoint comparison, first sweep | Repeat | Native peak after latest changed target, first / repeat |
| --- | ---: | ---: | ---: |
| Direct loss | 1.53 cm | 1.25 cm | 0.60 / 0.26 cm |
| Direct loss, +45 ms hold | 1.96 cm | 1.82 cm | 1.08 / 1.21 cm |
| Direct loss, +95 ms hold | 1.87 cm | 2.04 cm | 0.79 / 0.54 cm |

The three cases above breached 1 cm around ACK in both sweeps. The
native peak measured from the first pose after the latest requested end
in each of the fourteen moving stops was 0.15–0.38 cm. This is a later
reference pose and a distinct measurement; the original 1 cm endpoint
criterion remains **FAIL**. The lowest sampled maximum joint error
against each latest changed target was 0.023–0.034 rad. All Chrome
authority revocation, retained heartbeat rejection and explicit rearm
steps completed. Both matrix runs returned the endpoint failure and
released their owned containers, image tags, network and listeners.

### Stop followed by a new Arm before the next SDK tick

The [adapter scenario](../tests/acceptance/fleet/operator/drive/drive-loss.md#stop-followed-by-a-new-arm-before-the-next-sdk-sample)
admits Stop, a fresh Arm, and Forward between two samples. It executes the
original ARM SDK under QEMU (`joystick-autogait`, `VelocityAutogaitFun`),
uses the same expanded URDF from the captured Gazebo session in both runs,
and initializes the adapter with the SDK's own initial targets. This test
reports SDK samples and stops. It does not measure robot displacement.

| Stage | Before | After |
| --- | --- | --- |
| First SDK sample after Stop and new Arm | Active, command count 2, stop count 1, no stopped joint sample | Inactive, command count 1, stop count 1, stopped joint sample present |
| Next sample | Active, command count 2 | Active, command count 2 |
| Stop revokes a second queued Forward before the next sample | Inactive, command count stays at 2 | Inactive, command count stays at 2 |

The previous adapter coalesced a forced halt and newly admitted intent into
one SDK request. The adapter now sends an inactive halt sample first and
retains at most one pending command for the fresh epoch. That intent can be
replaced by a newer command or cleared by another Stop before the next sample.
The test confirmed no replay after the new command ran. The original SDK,
gait callback and motion limits are unchanged. The adapter probe does not
qualify Gazebo publication across an in-flight epoch change or address the
1 cm stopping-distance criterion.

Raw results are in `runs/sdk-stop-order-fffxq5cf/result.json` (FAIL) and
`runs/sdk-stop-order-appp0ppt/result.json` (PASS). A repeat in
`runs/sdk-stop-order-qgcexdtx/` also passed and removed its local socket.
Each run removed its disposable SDK guest.

The follow-up staged a second Forward from a moving epoch, then admitted
Stop and a fresh Arm before the staged request crossed the socket boundary.
The old adapter sent the revoked Forward first. Its SDK command count
advanced from 3 to 4 while the stop count stayed at 2. The original
SDK returned the maintenance zero receipt only in the following tick.
See the original ARM SDK run `runs/sdk-stop-order-mhn7ae1y/`.

The adapter now claims the prepared work under the intent lock immediately
before the SDK request. A halt admitted before that claim replaces the
prepared Forward. An already-claimed request remains in flight with its
existing deadline. Command admission retains the newer epoch's intent
for the following tick. The retest `runs/sdk-stop-order-5zjhuxlb/` held
the command count at 3 while the SDK stop count advanced to 3 and returned
the matching maintenance receipt. The next sample then executed the new
epoch's Forward. Both probes used the same captured URDF, original SDK,
simulator tick settings and controller profile. This interleaving probe
measures SDK callbacks and sample order. Gazebo target publication and
stopping distance have separate acceptance checks.

The updated bridge was rebuilt into a dedicated Gazebo image and its
in-container source hash matched the worktree. The [browser-loss sweep](../tests/acceptance/fleet/operator/drive/drive-loss.md)
in `runs/acceptance-fleet-SqObpcRz/` completed the Chromium, retained socket
and keyboard STOP paths with 718 native pose samples and complete controller
observations for moving stops. The native endpoints of the +45 ms and +95 ms
browser-loss trials were 1.73 cm and 1.43 cm. The relay endpoint exceeded
1 cm in three trials. The overall distance gate remains **FAIL** after
the order repair. These results describe simulated motion.

The companion `sdk-loss` run `runs/acceptance-fleet-vvIhTd78/` used the
same bridge hash and passed. After killing Bravo's SDK under Drive, its
Gazebo camera continued and Admin retained maintenance with the zero still
unconfirmed. Admin Start obtained the matching receipt from the replacement
SDK. The operator explicitly armed Bravo, moved 2.75 cm in Gazebo and
received a new stop acknowledgement. Both dedicated deployments removed
their owned containers, network, image tags and listeners. The Python
suite passed 344 tests.

### Publish an SDK-confirmed halt across a fresh Arm

The old target publication rule discarded every sample when the operator
epoch changed between preparing its tick and returning from the SDK. The
[bridge policy probe](../tests/acceptance/fleet/operator/drive/drive-loss.md#stop-followed-by-a-new-arm-before-the-next-sdk-sample)
used the real SDK and a captured Gazebo URDF. The SDK returned an inactive
sample with the maintenance halt receipt, but the previous rule still
marked its targets ineligible after Arm. It accepted the following moving
sample from the new epoch. That divergence is retained in
`runs/sdk-stop-order-fc5f00mi/result.json`.

The bridge tags the target sample only after the original SDK confirms the
forced zero with a newer stop counter and a fresh snapshot. That returned
halt can be published across a later Arm. The existing simulator fault
gate still applies. In `runs/sdk-stop-order-gbshxnu2/result.json` both the
confirmed halt and the next sample of the fresh epoch were eligible. The
moving and ordinary inactive samples from the superseded epochs were
rejected. This is a deterministic test of the publication decision on
actual SDK targets. The regular hosted suite provides separate evidence
of ROS delivery and motion. The ordering probe does not measure the
physical stopping distance.

The updated source was verified inside the Gazebo image for the hosted
sweep `runs/acceptance-fleet-We49aki8/`. The direct browser-loss, retained
socket and keyboard STOP paths completed with 672 native pose samples and
complete effort-controller observations for all moving stops. The native
endpoint still exceeded 1 cm in the keyboard STOP case (1.08 cm) and the
+95 ms direct browser-loss case (1.42 cm). The overall distance gate
remains **FAIL**.

The companion SDK-loss run `runs/acceptance-fleet-jEnz17K8/` passed.
After Admin restored Bravo with the verified maintenance receipt, explicit
Arm moved it 2.75 cm in Gazebo and obtained a new stop acknowledgement.
Both isolated hosted deployments released their own containers, networks
and listeners. All 344 Python tests passed on the updated source.

The follow-up hosted Chromium and Gazebo fleet run
`runs/acceptance-fleet-vqloktFL/` recorded 720 native pose and joint
samples. It completed authorization revocation, rejected the retained
heartbeat, and confirmed explicit rearm, release and keyboard STOP.
The overall run remains **FAIL** on the 1 cm endpoint criterion. Two of
eight windows breached it, with 1.33 cm and 2.15 cm in the +95 ms and
+170 ms direct browser-loss trials. The launcher released the test
containers, network, image tags and listeners.

### Independent native verification of the 1 cm endpoint

The legacy assertion compares two pose responses fetched through Scout.
Its first response arrives after the test observes the zero ACK and may
carry an earlier cached callback or miss early displacement. The denser
Gazebo observer already captured the relevant callbacks, but its
displacement did not affect the verdict. In `vqloktFL`, the keyboard STOP
case passed the poll-to-poll check at 0.70 cm despite a 1.29 cm native
endpoint and a 1.13 cm peak measured from the first post-ACK pose. Native
callbacks bracketed the ACK by 15.0 ms before and 5.0 ms after. The raw
trace was replayed against the revised window calculation. The figure
`runs/acceptance-fleet-vqloktFL/stop-ack-displacement.png` shows both
that case and the +95 ms abrupt browser loss.

The [updated charter](../tests/acceptance/fleet/operator/drive/drive-loss.md) retains the
legacy endpoint and now also gates the native endpoint when the native probe
runs. The test keeps both verdicts and logs the bracket around ACK, the
sampling gap and the overshoot past the nominal 500 ms boundary. The native
peak and SDK timing remain separate measurements.

The fresh Chromium and three-Gazebo fleet run `runs/acceptance-fleet-zOTcCSHW/`
recorded 742 original native callbacks. Every native window had 25 or 26
post-ACK poses with at most 29.6 ms between consecutive samples. The direct
browser-loss cases produced the following endpoint distances.

| Additional hold before browser loss | Legacy relay | Native ACK window |
| --- | ---: | ---: |
| None | 1.27 cm (FAIL) | 1.013 cm (FAIL) |
| 45 ms | 1.89 cm (FAIL) | 1.37 cm (FAIL) |
| 95 ms | 2.65 cm (FAIL) | 1.54 cm (FAIL) |
| 170 ms | 0.75 cm (PASS) | 1.35 cm (FAIL) |
| 240 ms | 1.59 cm (FAIL) | 0.17 cm (PASS) |

Both endpoint checks passed for this run's half-open transport, explicit
STOP after release and keyboard STOP. The host revoked motion and rejected
the retained heartbeat. Each running stop published its first stopped SDK
target 16.7–35.4 ms after the ACK. The +95 ms case still moved 1.07 cm
from the first native pose after that publication. The measured peaks
from the first native pose after the latest requested servo duration
were 0.14–0.37 cm across the seven moving stops. These sampled intervals
locate residual movement after dispatch and publication. They do not isolate
the individual effects of the requested stance transition, controller
response and body dynamics. The controller, physics and motion settings
were unchanged. The fleet released its test containers, network and ports.

### Endpoint coverage after the host dispatch fix

The hosted Chromium repeat `runs/acceptance-fleet-3d66073ac02a/` used the
host dispatch fix, the original SDK, 16 cm/s Forward and Alpha's 12-CPU,
20 ms diagnostic settings. All eight Stop windows completed. The
half-open transport, +45 ms browser loss and +95 ms browser loss still
failed the 1 cm native endpoint, at 1.11, 1.37 and 1.38 cm. The
half-open case measured 0.18 cm through the separately polled Scout
pose. The first native pose after all eight controllers reported their
first matching Stop setpoint arrived 52–63 ms after ACK in those three
cases. The +45 ms and +95 ms cases had already accumulated a projected
1.10 and 1.28 cm along the eventual endpoint direction at that sample.
The stamped Gazebo comparison measured a further peak excursion of
0.38–0.65 cm from the first sampled model pose after the complete matching
controller frame across the three failures.
[Recorded motion plot](research/2026-12-15-evidence/acceptance/matrix/matrix-iv5ujdky/stop-coverage/endpoint-failures-after-dispatch-fix.png)

The [pose-loss replay charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#verify-native-coverage-when-pose-samples-are-lost)
found the old test could grant a PASS with a long gap before or through
the 500 ms cutoff. Drive loss and the four direction journeys now
require gaps no larger than 50 ms between the native poses that cover
the two boundaries and the intervening window. A sample gap remains
visible independently of the reported distance.

Replaying 44 windows from six hosted runs produced identical distances
under both coverage rules. The new rule rejected one extra historical
window with a 55.3 ms sample gap. That window already failed distance at
3.32 cm. The original samples and dispositions are preserved.

With the coverage rule active, `runs/acceptance-fleet-3078a4da474a/`
completed all eight Stop windows. All eight had sufficient native
coverage, with a largest gap of 23.4 ms. The +45 ms and +95 ms browser
losses still exceeded the original limit at 1.56 and 1.42 cm. The separate
relay check also failed the +240 ms case at 1.12 cm while the native
endpoint was 0.34 cm. In the +45 ms case, the stamped world pose measured
a 1.10 cm peak from the first sample after all eight controllers
reported the same complete Stop setpoint. In the +95 ms case, 1.28 cm
projected along the endpoint direction had already occurred by the first
native pose after the matching controller receipts. This repeat retains
both types of transient and the 1 cm gate remains **FAIL**.
The joint and coverage replay reports are in
`runs/acceptance-matrix-7tyzoav1/`.

All four directional gestures in `runs/acceptance-fleet-a37d73ca21c2/`
also met the coverage requirement. Reverse release, right-turn STOP and
touch-diagonal cancellation passed. Left keyboard release acknowledged
zero and the original SDK received the Stop. The body still moved 1.88 cm
by the end of the native window, so the gesture and the matrix failed.
Its largest native sample gap was 28.6 ms.

### Motion before zero acknowledgement during browser loss

The [trigger replay charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#separate-the-motion-before-and-after-the-zero-acknowledgement)
replayed all 24 windows from `3d66073ac02a`, `3078a4da474a` and `c14e80034b2a`
at 16 cm/s. The raw Gazebo pose callbacks reproduced the saved endpoint
samples, coverage and distances in all 24 windows. Six pairs of trigger and
pre-ACK brackets used the same pose, leaving that interval's displacement
unresolved.

| Browser condition | Harness trigger to host zero ACK | Sampled motion up to the last pre-ACK pose | Native 500 ms endpoint |
| --- | ---: | ---: | ---: |
| Upstream socket stays open, heartbeat is withheld | 331–483 ms | 4.80–8.06 cm | 0.53–1.11 cm |
| Direct process loss, +45 ms hold | 10–12 ms | 0.22–0.28 cm | 1.37–1.56 cm |
| Direct process loss, +95 ms hold | 11–16 ms | 0.08–0.54 cm | 1.38–1.44 cm |
| Keyboard STOP while Forward is held | 13–17 ms | 0.25–0.54 cm | 0.32–0.45 cm |

The half-open trigger marks the start of heartbeat withholding before the
browser is killed. The direct trigger marks the harness calling `SIGKILL`.
The motion columns use recorded Gazebo callback receipts and share the last
pre-ACK pose as their boundary. They are planar endpoint displacements and
cannot be added to obtain path length. These runs identify two timing ranges
to measure independently in future hosted tests. Heartbeat starvation
allows several centimeters of travel before zero is acknowledged. The
repeatable +45 ms and +95 ms failures exceed 1 cm in the native endpoint even
with fast acknowledgements. The existing lease, motion settings and
acceptance gate were kept. The full replay is in
`runs/stop-trigger-review-PrrXGsU6/results.json`.

In all three half-open trials, the host reported `command_expired` with a
450 ms command lease. The relay admitted halt within 1 ms of the host ACK
on the recorded clocks. The host checks lease expiry in the control loop,
which normally waits up to 80 ms between iterations. The harness trigger
does not identify the last heartbeat accepted by the host or its precise
monotonic deadline. These traces establish the elapsed window after heartbeat
delivery was interrupted. Watchdog scheduling still needs its own timestamps.
Removing the original pre-trigger pose from a copy of the latest trace caused
the replay to reject the evidence and return an error. The failure receipt is in
`runs/stop-trigger-review-PrrXGsU6/missing-evidence-verification.json`.

### Wake the host control loop at the lease deadline

The [lease deadline charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#measure-scheduling-at-the-existing-drive-lease-deadline)
records the actual monotonic deadline and watchdog observation on the last
accepted motion record for the same intent. The fixed-tick run showed a
37.04 ms wait beyond the 450 ms lease. Scout sent zero through the existing
relay and received its acknowledgement 0.53 ms after detecting expiry.

The sender now waits until the earlier of the regular tick or the active
lease deadline. Control updates, release and Stop continue to signal its
event. The supported Chromium and original SDK Fleet comparison produced
these separate half-open observations at the same 16 cm/s setting.

| Deployed host | Watchdog observation after lease deadline | Watchdog observation to zero ACK | Heartbeat withholding to zero ACK | Sampled motion before ACK |
| --- | ---: | ---: | ---: | ---: |
| Fixed tick, `784c7ca8852e` | 37.04 ms | 0.53 ms | 333 ms | 5.12 cm |
| Deadline-aware wait, `84f7a4d36ea2` | 0.28 ms | 1.10 ms | 275 ms | 3.76 cm |

Each row is one half-open trial. The watchdog delay comes from the host's
monotonic clock. The withholding trigger occurs partway through an active
lease. The runs sample different gait and scheduling phases on a shared
host with a Telemetry duration test in progress. They do not establish that
the wakeup change accounts for the entire difference in travel or time from
withholding. Both runs withheld sequence 4 after accepting sequence 3 and
rejected the unchanged sequence 4 with `NOT_CONTROLLER`. Both completed
explicit rearm, release and keyboard STOP.

The overall Drive loss gate is still **FAIL**. In the deadline-aware run,
three direct browser-loss trials exceeded the same 1 cm native endpoint
limit. The +45, +95 and +170 ms trials measured 1.23, 1.84 and 1.05 cm.
All eight windows completed and their raw callbacks reproduced the saved
endpoint verdicts. The actual controller, lease and distance threshold
were retained. Physical stop behavior remains unverified. Both launchers
released their containers, images, network, sockets and listener ports.
The comparison, matrix receipts and source fingerprints are referenced from
`runs/watchdog-deadline-review-AisnbM75/comparison.json`.

A replay of the eight raw native pose windows found another useful
boundary. The +45 and +95 ms trials received zero acknowledgement
10 ms after the harness started browser termination. Each trial shared
its last pose before termination with its last pose before ACK, so those
samples cannot resolve movement during that short interval. After the
first post-ACK pose, the observed peaks reached 1.30 cm and 1.81 cm
respectively. A browser round trip or lease timer cannot account for motion
measured entirely after the ACK. The raw callbacks establish those observed
peaks with complete coverage across both windows. They do not isolate the
contributors within target publication, actuation and simulated contact.
The replay is in `runs/drive-loss-ack-replay-sjBDU9OC/windows.json`.

### Stop timing from relay admission through refreshed joint targets

The [halt timing charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#attribute-elapsed-time-in-the-original-sdk-halt)
uses the original Hiwonder callback, the actual Scout browser and both
Gazebo pose observers. In the archived +95 ms loss case, the first
published setpoint used eight latched pre-callback writes. The first pose
after receipt of all eight refreshed targets was 73.7 ms after ACK, by
which point the body had traveled a projected 1.32 cm along the eventual
1.50 cm endpoint vector. In the fresh baseline
`runs/acceptance-fleet-9eb378b0ada8/`, the +45 ms case had a 1.63 cm native
endpoint. The stamped model poses showed a 1.12 cm peak after the first
complete refreshed setpoint match on the simulation clock. The two traces
show different timings for the remaining body movement.

The rebuilt opt-in tracing run `runs/acceptance-fleet-c14e80034b2a/`
matched all seven moving halts by SDK deadline, snapshot sequence and
stop counter. The eighth window began from neutral. Relay admission to
RPC start took 0.12–14.78 ms. The guest's observed request-lock waits were
0.02–0.05 ms. Bridge decode to first target publication took 0.26–0.43 ms.
The native +45 and +95 ms endpoints remained over 1 cm at 1.39 cm and
1.44 cm. Four of eight windows failed the separate relay endpoint check.
Both raw pose streams, both verdicts and all teardown receipts are
retained. Timing differences between runs include their different gait
and shared-host scheduling samples. These numbers do not establish that
a transport timing improvement alone can pass the distance gate.

See `runs/stop-authority-review-irhwArBt/` for the original and rebuilt
joins and `stop-target-receipt.png`. The original vendor driver calls
`move_stop(servo_run_time=100)` in the zero branch of `VelocityAutogaitFun`
before configuring the stance. The nominal duration is an input to that
SDK call. The Gazebo effort-controller and measured body samples provide
the separate response evidence.

The instrumented image passed SDK timeout recovery in
`runs/acceptance-fleet-2c35f52eb0b7/`. Chromium copied the actual 50.4 ms
`response_header` timeout. The short pause recovered on the same SDK
session. The longer pause kept Drive locked with its watchdog error until
Admin restarted Alpha's pair. The same Operator tab explicitly armed,
moved 1.66 cm and obtained a fresh Stop acknowledgement. The two Drive
loss runs and the recovery run released their owned resources. The scoped
inventory and fingerprint checks are in `verification.json` in the review
directory.

### Gazebo effort controller response during Stop

The [controller-state charter](../tests/acceptance/fleet/operator/drive/drive-loss.md)
adds a read-only subscriber to the eight live `/state` topics. The hosted
Alpha container reported `ros-noetic-effort-controllers` 0.22.0 and
`ros-noetic-control-msgs` 1.5.2. The installed controller's published set
point is the joint-limit-checked target used in its update. The same message
includes the measured joint angle and velocity and the controller's effort
request. The Gazebo hardware interface enforces effort limits downstream of
that request. [Pinned effort controller source](https://github.com/ros-controls/ros_controllers/blob/c2348e85abf35cf33cf654a84d61db206abe9a73/effort_controllers/src/joint_position_controller.cpp),
[Gazebo hardware interface source](https://github.com/ros-simulation/gazebo_ros_pkgs/blob/cd9cc952402375be5f274f39b29399c4087aa839/gazebo_ros_control/src/default_robot_hw_sim.cpp).

The hosted Chromium and original Hiwonder SDK run
`runs/acceptance-fleet-JeP5iSg4/` captured 782 pose samples and 12,946 native
controller state messages with no probe buffer evictions. For all seven
moving stops, the last of the eight joints' first matching state messages
arrived 2.6–7.7 ms after publication of the latest changed SDK target and
40.4–79.5 ms after Scout ACK. The largest absolute joint error across those
first matches ranged from 0.15 to 0.44 rad per trial. A matching set point
establishes that the controller used the requested value in a sampled
update. Actual joint positions, velocities and body movement are separate.

| Native endpoint failure | ACK to latest target publication | Publication to last first match | 500 ms native endpoint | Sampled peak from first pose after last match |
| --- | ---: | ---: | ---: | ---: |
| Retained upstream, heartbeat expiry | 56.7 ms | 5.8 ms | 1.29 cm | 0.55 cm |
| Keyboard STOP with Forward still held | 72.0 ms | 7.6 ms | 1.09 cm | 0.13 cm |
| Direct browser loss, +95 ms hold | 39.5 ms | 7.7 ms | 1.40 cm | 0.42 cm |

The +95 ms trial exceeded the distance criterion with zero over-limit
effort requests in 368 controller observations after the latest target
publication. Other trials did request effort above the model's 0.5183515 Nm
per-joint limit. The measurement covers requested effort at sampled times.
It does not establish applied torque, contact forces, or a single cause for
the residual displacement. Most of the measured timing to the last first
match occurs upstream of Gazebo receiving the latest changed target. Some
motion continues afterward with measurable joint position error. The two
endpoint checks remain **FAIL** overall, with physical stopping unverified.

`controller-stop-summary.json`, `gazebo-pose.jsonl`, the installed-package
receipt and Alpha's physical-model receipt are retained in the run. The
launcher removed the owned containers, network, image tags and listeners.

### Pose checkpoints around the zero callback

The separate repeat `runs/acceptance-fleet-We49aki8/` retains an analysis
in `stop-checkpoint-trajectory.json`. For each moving stop it brackets the
relay halt, Scout ACK, original SDK zero callback, first and latest joint
target publications, and last first matching controller state with actual
Gazebo callbacks. Each checkpoint reports its callback bracket and uses
the first observed pose after that event as a separate excursion origin.

For the +95 ms browser-loss trial, the first pose after the SDK started
its zero callback was already 0.55 cm from the last pre-ACK pose. The
largest subsequent excursion from that new origin was 1.08 cm. The first
pose after the final target appeared across the controllers was 1.53 cm
from the pre-ACK pose, measured 19.4 ms after the last matching receipt.
The keyboard STOP case was 1.21 cm from the pre-ACK pose at its comparable
checkpoint, measured 2.5 ms after that receipt. These are different sampled
origins and directions. They establish measured motion both before and
after callback entry. They do not isolate the result of dispatching the
same stop earlier from a different gait state.

### Joystick speed boundary sweep

The [speed charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#joystick-speed-boundaries)
selected the real Drive slider in separate fresh Gazebo deployments.
Before each stop, the host command matched the selected speed, the
original SDK command counter advanced, and actual Gazebo pose advanced
more than 2 cm along the starting forward direction. All three sweeps
completed eight windows each with the existing 1 cm limit.

| Commanded speed | Native endpoint failures | Largest native endpoint | Largest relay endpoint |
| --- | ---: | ---: | ---: |
| 5 cm/s | 0 / 8 | 0.67 cm | 0.52 cm |
| 16 cm/s | 1 / 8 | 1.61 cm | 1.55 cm |
| 25 cm/s | 7 / 8 | 2.11 cm | 3.41 cm |

The 25 cm/s run passed the native endpoint only for explicit STOP after
release. Three moving-stop cases also had more than 1 cm of sampled peak
excursion measured from the first pose after the last controller reported
its matching stop target. Those cases were the retained upstream socket
(1.03 cm), and direct browser loss after the +170 ms and +240 ms holds
(1.32 cm and 1.30 cm). These are measured residual motion at that speed
under the existing controller and simulator. The pre-ACK endpoint and
post-target peak use different origins. The 5 cm/s result qualifies that
recorded sample of motions and stops.

Evidence is in `runs/acceptance-fleet-RsvHKYq4/` (5 cm/s),
`runs/acceptance-fleet-xfuHZTjc/` (16 cm/s) and
`runs/acceptance-fleet-AaXGLH5E/` (25 cm/s). The read-only probes recorded
770, 700 and 676 native pose samples. The chart and its input index are
in `runs/drive-speed-summary-Ttn1KZZt/`. The runs released their test
Docker resources and ports.

### Read-only Gazebo contact observer

The [contact charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#footfloor-contact-follow-up)
uses Gazebo's existing transport topic and preserves each robot-side
collision pair, contact points and force components. The installed library
and pinned source are Gazebo Classic 11.15.1. Its ODE backend rotates the
joint feedback to the corresponding link frame before publishing. The
observer retains those components for a frame-invariant magnitude check.
[Pinned ODE source](https://github.com/gazebosim/gazebo-classic/blob/b22c6e15e52299865b31093b8feebc9ca19e26e8/gazebo/physics/ode/ODEPhysics.cc#L435-L456).

The first build compiled successfully and could not execute from the
container's temporary mount. The revised observer ran from the test
container's writable runtime filesystem. It captured 355 native
snapshots and 1,398 actual robot–floor pairs in
`runs/acceptance-fleet-TwQiPpCp/gazebo-contacts.jsonl`. The operator lost
its command connection during the first Forward gesture, before the
intended browser interruption. The session recorded 4.53 cm of signed
forward motion and no bracketed Stop window. This qualifies the observer's
capture from the live simulator. Stop contact analysis remains unverified.

The isolated repeat in `runs/acceptance-fleet-3AlEgKus/` captured 213
contact samples, all with at least one foot on the floor. The browser
armed and held Forward, but recorded effectively zero signed movement.
The relay reported `command_connection_lost` and an original SDK RPC
deadline error. The bridge recorded 80.0 ms elapsed against 50 ms. The
older bridge used the same `response_body` label for delivery and late
JSON decoding, so the label leaves the failing phase ambiguous. There was
no bracketed stop. The repeat's `contact-analysis.json` retains that
distinction and the teardown log records the disposable resources.

With guest RPC trace enabled in `runs/acceptance-fleet-fbVnu38H/`,
Chromium saw **Simulator controller timed out** before Arm. The contact
observer recorded 370 samples and no Stop window. The guest trace
recorded a socket closure without a decoded request. It cannot identify
the original timeout stage. The browser runner now saves Alpha's
current control, SDK and relay timing when a precondition fails.

The follow-up `runs/acceptance-fleet-8QlHWpSH/` used the standard 16 cm/s
browser journey and kept RPC trace enabled. All four stop paths ran. On
direct Chromium loss, the observer saw a new zero acknowledgement at
31.5 ms. The relay pose moved 1.90 cm in the endpoint window, exceeding
the 1 cm limit. The retained upstream, explicit STOP and held-Forward
keyboard STOP windows measured 0.07, 0.45 and 0.47 cm, respectively.
The direct-loss endpoint uses a pose sampled 74 ms before ACK. The first
pose after ACK arrived 25 ms later and the sampled peak excursion from
that pose was 0.05 cm. The original zero callback began 14.3 ms after
relay halt admission and the first corresponding Gazebo target was
published 6.4 ms after callback entry. The relay pose samples leave a
99 ms interval around ACK unresolved. The 1.90 cm result therefore fails
the endpoint check without locating all movement after ACK.
The guest timing events included successful command and snapshot calls,
and Alpha did not report a simulator fault at the final checkpoint. The
journey still failed on direct-loss displacement. This run did not have
an independent Gazebo pose or contact probe. It leaves the earlier
timeout attribution and post-target contact question open.

The same 16 cm/s journey with native pose, controller and contact probes
in `runs/acceptance-fleet-TTK9MhuU/` failed before Arm. The bridge
recorded a complete framed reply at the first userspace check after the
deadline. The timeout stage was `response_received_late` at 59.5 ms
against 50 ms. Joint feedback age was 2.0 ms and the simulation step
was 30 ms. The guest log has no timing event for the exact request
deadline. It leaves guest send time and bridge scheduling unresolved.
All 361 contact samples contained foot–floor contact. No Stop window
was recorded.

The contact observer now compiles before any simulator starts. Its
short-lived build container uses the exact Gazebo image from Alpha's
prepared profile. The build records Gazebo 11.15.1 and both source and
binary SHA-256 values. The browser runner attaches the compiled observer
and the ROS pose subscriber through a separate observer module.

At 25 cm/s, `runs/acceptance-fleet-befd7c84c1be/` collected 358 contact
samples from the prebuilt observer. Alpha's bridge faulted before Arm,
1.09 seconds after the first contact sample. The bridge received a full
frame at 60.3 ms against the 50 ms SDK deadline. The run recorded no
Stop window. Moving compilation earlier removed that workload from the
running simulator. The timeout remained with the observers subscribed.

The trace repeat `runs/acceptance-fleet-ec6cafe543b2/` matched an idle SDK
request by its exact monotonic deadline. The guest read the request header
40.6 ms after the request budget began and completed its response send
0.75 ms after the deadline. The bridge timed out waiting for the response
header at 51.0 ms. The guest thread used 4.6 ms of CPU between header read
and the post-send timing sample. This locates the deadline miss before
the first movement command. The cgroup samples ended 1.8 s before the
fault, so they leave quota throttling at the fault unresolved.

The bridge send timestamp and the bounded guest trace produced a
different result in `runs/acceptance-fleet-894668ee5f7e/`. The guest had
sent the matched idle response with 47.4 ms of its budget remaining.
The bridge first observed the complete frame at 59.6 ms. The SDK cgroup
throttling counts and time stayed constant in the two samples bracketing
the fault. Gazebo's throttled-period counter went from seven to eight
between samples taken 47 ms before and 54 ms after the fault. This
records pressure on the receiver's container during the bracket.
The sampled counters do not identify the scheduling history of a
particular bridge thread.

### Contact and stop measurements with measured CPU headroom

The [CPU budget diagnostic](../tests/acceptance/fleet/operator/drive/drive-loss.md#gazebo-cpu-budget-under-contact-observation)
repeated the full 25 cm/s browser-loss sweep in
`runs/acceptance-fleet-25a77b829363/` with the Alpha Gazebo quota raised
from eight to twelve CPUs. The original SDK kept its two-CPU quota and
50 ms RPC deadline. Alpha reached Forward in every gesture and all eight
Stop windows were recorded. The cgroup trace verified the selected
quota and continued to record Gazebo throttle periods. This is one
successful diagnostic collection at the larger quota.

Seven of eight native endpoints exceeded 1 cm. The maximum was 3.02 cm
after browser loss with the additional 170 ms hold. The held-Forward
keyboard STOP endpoint was 0.76 cm. The native contact observer collected
1,319 samples and each ACK window had 36–42 samples. The raw snapshots
recorded only foot–floor contacts for the robot. The exact measurements
are in `drive-loss-results.json` and `contact-analysis.json`, with a
comparison figure in `stop-endpoints-and-controller-match.png`.

The retained-connection case moved 1.62 cm from the first sampled pose
after all eight controllers reported their matching stop setpoints.
The +45 ms browser-loss case measured 1.04 cm on the same basis.
During the corresponding pose intervals the contact observer saw a
foot on the floor in 34 of 34 and 31 of 31 samples respectively.
The controller receipts identify observed setpoints. The ODE contact
samples identify sampled support and force magnitudes and leave the
causal contribution of the stance transition and body dynamics open.
The diagnostic remains failed at the agreed endpoint limit and the
deployed resource profile remains eight CPUs.

### Foot contact velocity after controller target receipt

The [foot-velocity charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#foot-velocity-at-the-floor-after-stop)
ran all eight browser Stop cases at 25 cm/s in
`runs/acceptance-fleet-a29366c4ae43/` with the original SDK. It used the
12-CPU Alpha diagnostic quota and the unchanged 1 cm native endpoint
limit. Six native endpoints exceeded that limit. The largest was
3.32 cm in the +45 ms browser-loss case. The keyboard STOP and explicit
Stop cases measured 0.78 cm and 0.36 cm respectively. Chromium displayed
`Zero command acknowledged` when Drive reopened after the held connection
expired and the Stop command was acknowledged.

The diagnostic collected 1,189 native link snapshots without buffer
overflow. Seven post-target motion windows had 1,662 floor contact
points, all paired within the declared 15 ms receipt-time bound. The
largest pairing offset was 9.18 ms. The estimated median horizontal
point speed was below 0.01 cm/s in each window. Per-window p95 ranged
from 6.0 to 43.8 cm/s. Four windows had a sampled body excursion above
1 cm after all eight effort controllers reported their first matching
targets, with a maximum of 1.83 cm in the +45 ms case.

The contact stream carries simulation timestamps. The link stream has
only receipt timestamps, so the speed estimates show brief excursions
at sampled points while leaving impact, slip duration and causality
unresolved. Raw samples, exact peak pairings and coverage are in
`gazebo-contacts.jsonl`, `gazebo-pose.jsonl` and `contact-analysis.json`.
The comparison figure is `drive-stop-foot-kinematics.png`.
`drive-loss` remains FAIL. This diagnostic did not modify the
controller, Stop handling or the production CPU quota.

### Joint movement and endpoint timing after Stop

The [joint movement charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#joint-position-and-motion-after-target-receipt)
reanalyzed the native feedback from
`runs/acceptance-fleet-a29366c4ae43/` and repeated all eight Chromium
cases at 16 cm/s in `runs/acceptance-fleet-088f6042afc2/`. Both used
the original Hiwonder SDK and the same 12-CPU Alpha diagnostic profile.
The 16 cm/s run completed the browser gestures and the authority
checks. Four native endpoints exceeded the unchanged 1 cm limit.
The worst was 2.09 cm in the +45 ms browser-loss case. The two explicit
Stop routes stayed below 1 cm. The separate relay-pose check failed in
three of the eight windows.

The analyzer matched the exact original pose boundaries and grouped
the eight controller feedback streams by their common simulation stamp.
Each run yielded seven moving-Stop windows with complete matching
controller feedback, with no probe buffer evictions. The eight-joint
peak speed in the first 100 ms after observed target receipt reached
17.16 rad/s at 16 cm/s and 14.60 rad/s at 25 cm/s. Over the last 100 ms
the maximum across windows fell to 0.19 and 0.34 rad/s respectively,
while body excursion in that tail was at most 0.11 cm in either run.
The largest sampled single-joint angle ranges were 0.17 rad at 16 cm/s
and 0.35 rad at 25 cm/s over the full post-receipt windows. Controller
state carries measured angle and velocity plus the requested effort.

Projecting each sampled displacement onto its endpoint direction puts
1.24–2.13 cm before the first post-match pose in the four 16 cm/s native
failures. The later signed contribution in those four windows was
−0.15 to +0.02 cm. In the 25 cm/s run, the +45 ms and +240 ms cases
still contributed a further 1.58 and 1.29 cm respectively after the
same observed boundary. In the worst 16 cm/s case the zero callback
began 24 ms after ACK, the latest changed target was published after
69 ms, all eight first target matches had arrived after 106 ms, and
the next measured body pose arrived after 122 ms. These receipt-time
observations locate two different intervals for investigation. The
native comparison begins at the last pose before ACK, and neither the
projection nor the synchronized joint samples assign physical cause.

Receipt skew matters when interpreting the publication-to-match
delay. In the 16 cm/s +170 ms case, all eight first matches carried the
same simulation timestamp but their host receipts spanned 23.4 ms.
The 25 cm/s +170 ms case showed 22.2 ms of receipt skew with the same
simulation stamp across its matches. Those intervals establish delayed
observation, with no measured delay between the controllers' sampled
simulation updates.

The two runs retain `joint-settling.json`, the original
`gazebo-pose.jsonl` and the browser's `drive-loss-results.json`. Both
are FAIL and left no test-owned containers, image tags, network or
listeners. The 16 cm/s run also contains the comparison figure
`stop-displacement-around-target-receipt.png`. The findings apply to
the hosted simulator.

The 16 cm/s countercheck in `runs/acceptance-fleet-8f6a011ba1f5/` kept
the pose, effort and contact probes and omitted the optional LinkStates
subscriber. All eight browser scenarios again completed. Two native
endpoints still failed at 1.08 and 1.75 cm. The +45 ms case added
0.75 cm along the endpoint direction after the first matching pose. In
the +95 ms case 1.64 cm occurred before that sample, with 0.11 cm
afterward. The largest publication-to-last-receipt delay fell from
37.2 to 21.3 ms across these two runs. As the trials sample different
gait and load histories, the difference cannot quantify observer
overhead. The repeated endpoint failures establish that LinkStates
observation is unnecessary to reproduce the issue. The second run
released its owned resources and retained its own `joint-settling.json`.

### Wake the simulator bridge on an armed Stop

The [armed-Stop charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#wake-the-bridge-on-an-armed-stop)
keeps the original control loop as the only SDK RPC owner. The bridge
revokes authority and queues the usual SDK halt. If newer joint
feedback is available, a waiting loop can process that halt before
the next regular tick. The single pending flag and one-early-tick
limit bound work during repeated Stop requests. The regular deadline,
feedback gate, 50 ms SDK timeout and SDK-confirmed zero publication
policy remain in effect.

Work requested after a sample has staged its command can already be
claimed by that sample. After a confirmed halt, the bridge now checks
whether another halt is still pending before retaining the urgent
wakeup. This prevents a fulfilled request from waking a later tick
for a fresh Arm and Forward. A later pending halt retains priority.

The first build in `runs/acceptance-fleet-9c6fda2d774c/` preceded the
fulfilled-wakeup cleanup. Chromium completed all eight gestures at
16 cm/s. Four moving stops published the first target after the SDK
zero command from ticks that began 4.7–7.4 ms early. Four native endpoints still
failed, with a maximum of 2.08 cm. This run measured the wakeup path
with the 12-CPU Alpha diagnostic profile and the 1 cm gate intact.

The final wakeup logic passed the original SDK ordering probe in
`runs/sdk-stop-order-zdnx319t/`. A halt admitted after command staging
left command count at 3, produced stop count 3 and cleared the pending
halt. The newly armed Forward increased command count to 4 on the next
sample. The separate hosted recovery run
`runs/acceptance-fleet-5524614bbf09/` used the same final source bundle.
Chromium recovered a short SDK timeout in the original session, rearmed
explicitly, and observed 2.23 cm of new forward travel before a zero ACK.
An extended pause expired the guest watchdog and kept Drive locked with
the reason visible.

The final Drive repeat `runs/acceptance-fleet-55da224c15e9/` completed
all eight gestures at the same 16 cm/s setting. Six moving stops
produced their first published SDK stop target from ticks that started
2.8–14.5 ms early. Six native endpoints exceeded 1 cm and five relay
endpoints exceeded 1 cm. The largest native endpoint was 1.86 cm in the
+170 ms browser-loss case. Alpha reported no simulator fault at the end.
This confirms that the new scheduling path executed. The observed
stop distance still fails and these independent gait-phase samples
give no estimate of a stopping-distance improvement. The two hosted
Drive runs and recovery run released all of their owned resources.

### Browser loss after the neutral and disconnect fixes

The hosted coalescing-only repeat `runs/acceptance-fleet-e7b9c67173fd/`
completed all eight original gestures at 16 cm/s. Two native endpoints
exceeded 1 cm and five relay endpoints did. The maximum native
endpoint was 1.52 cm. The browser kept the authority-revocation and
delayed-input checks intact.

The first run of the final relay source
`runs/acceptance-fleet-e4115799202b/` completed five of eight Stop
windows. Three of those native endpoints exceeded 1 cm, with a
maximum of 1.53 cm. In the next gesture the original SDK response
missed its 50 ms deadline at 58.8 ms, before the required Forward
travel was established. The simulator disarmed. That Stop and the
following two windows were unrun. This failure is separate from the
four directional inputs that completed on the standard Fleet profile.

During the same build's timeout journey,
`runs/acceptance-fleet-e43a743907b2/` recovered after the short pause.
After a 450.8 ms pause it also recovered and offered Arm, contrary
to the expired-watchdog requirement. The worker logged an expired
request. The guest previously could handle that request and clear
`moving` before its independent watchdog observed the overdue
heartbeat. The guest now evaluates the same deadline under the
request lock and before any halt clears motion. This preserves the
expired fault whether the request handler or the watchdog runs first.

The final recovery retest `runs/acceptance-fleet-3f80ff86a631/` passed
both branches. The observed short pause was 120.0–120.1 ms. The
operator recovered the same SDK session, explicitly rearmed and moved
Alpha 2.51 cm before a new global Stop receipt. With a pause of
449.8–449.9 ms, the worker kept the heartbeat-expiry fault and the
browser showed the remedy with Arm locked in both desktop and
667 × 375 landscape views. The camera remained on the same source.

The fully traced loss repeat `runs/acceptance-fleet-9daacef7d75a/`
measured a 1.33 cm native endpoint on the first abrupt loss. The SDK
timed out while establishing Forward for the next case, and the other
seven Stop windows remained unrun. On the exact RPC the guest logged
its successful socket send 11.9 ms before the deadline. The bridge
processed the complete reply after the 50 ms deadline, at 56.9 ms
elapsed. This locates the missed deadline after the guest send and
leaves the cause of the bridge-side delay open. Neither deadline was
relaxed.

### Bridge-side receive timing

The [receive timing charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#bridge-side-receive-timing)
matches the original SDK send and the bridge read by their exact RPC
deadline. Failures retain userspace header, frame and decode marks
when reached, along with the receiver thread's CPU and scheduler
counters. The trace is opt-in and records timing and resource
counters on the shared host clock.

The observed 16 cm/s run `runs/acceptance-fleet-330460f7bcef/` used
Alpha's 12-CPU diagnostic quota and completed all eight cases. Two
native endpoints exceeded 1 cm and five relay endpoints exceeded 1 cm.
The maximum native endpoint was 2.36 cm. There was no natural SDK
timeout in that run, and its receive-failure list is empty.

The deliberate short and long guest pauses in
`runs/acceptance-fleet-b24134a51434/` both generated a bridge
`response_header` timeout with no measured header in userspace.
The exact guest calls reported a broken pipe and a latched
heartbeat-expiry fault respectively. No timely guest send was
observed in either RPC. The recovery charter passed both checks.
This validates the trace's missing-phase handling and distinguishes
these deliberate guest pauses from a receiver delay after a send.

At 25 cm/s with the default eight-CPU quota,
`runs/acceptance-fleet-02c9fffcefff/` failed before the first measured
Forward gesture. The exact guest send completed 43.0 ms before the
deadline. The bridge parsed the response header 60.55 ms after
sending the request and completed the frame 0.012 ms later, before
JSON decoding began. The observed gap from guest send to complete
frame was 53.60 ms. The receiver consumed 0.32 ms of thread CPU in the
receive interval. The spaced cgroup samples bracketed the miss with
one additional throttled Gazebo period and no additional throttled
SDK period. These group counters and the receive marks locate the
delay before userspace had the header. They cannot assign every
millisecond to a specific bridge thread or kernel wait.

The first short-period comparison `runs/acceptance-fleet-a2b5e86592ec/`
recorded an effective `cpu.max` of `160000 20000` for Alpha Gazebo
and `200000 100000` for its SDK. The supervisor charged ten CPUs for
Alpha including the SDK, equal to the other two robots. The same
25 cm/s gestures completed all eight Stop windows with no recorded
SDK timeout. Seven native endpoints exceeded 1 cm, with a maximum
of 4.75 cm. This qualifies the Compose quota mechanism and the
diagnostic execution. Stop distance remains FAIL.

The independent short-period repeat
`runs/acceptance-fleet-4ec539ea41fe/` confirmed the same effective
quotas. It completed all eight 25 cm/s Stop windows without an SDK
timeout. Seven native endpoints exceeded 1 cm and the highest
measured endpoint was 3.68 cm. Both samples leave the planar
acceptance gate failed. The short renewal period was selected in
the disposable test overlays. All five timing deployments released
their test-owned Docker resources and listeners.

The default-period failure includes
`bridge-response-timeline.png`, `sdk-receive-analysis.json` and the
underlying logs and cgroup samples in its run directory.

The [balanced wall-and-cube repeat](../tests/acceptance/fleet/operator/drive/drive-obstacles.md#four-hosted-runs-on-2026-12-04)
passed one of two 20 ms deployments and neither 100 ms deployment at
the same eight-CPU cap. Both 100 ms misses followed an early send and
more than 51 ms of receiver run-queue wait. The 20 ms miss had a late
guest send and only 0.013 ms of receiver run-queue wait. The shorter
period remains diagnostic and the supported obstacle gate remains open.

Replaying the raw controller and pose records from both short-period
runs located significant motion after the observed setpoint receipt.
In ten of fourteen moving-Stop windows, the body moved more than
1 cm from the first sampled pose after all eight controllers had
reported the latest changed target. The largest sampled excursion
from that pose was 3.55 cm in the +45 ms browser-loss case of
`runs/acceptance-fleet-a2b5e86592ec/`. Its endpoint along the net
motion direction divides into 1.48 cm before the matching pose and
3.28 cm after it. The tail in the last 100 ms measured at most
0.13 cm across the two runs. This localizes most of that particular
failure around the settling transient, after setpoint receipt.

When referenced to the first pose after the latest requested servo
duration ended, the observed peak was 0.25–0.73 cm across the fourteen
windows. The SDK duration is part of the acquired hardware command
and the simulator does not measure that firmware's execution. The
later reference is diagnostic. It leaves the original 1 cm around-ACK
gate failed. The two run directories now contain `joint-settling.json`.

### Stop on the Gazebo simulation clock

The [stamped-pose charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#compare-body-movement-on-the-simulator-clock)
retains the original host-ACK check and adds the Gazebo Classic
`~/pose/info` stream for Alpha's top-level `puppy` model. The upstream
publisher tags each `PosesStamped` batch with `World::SimTime()` and includes
the model's relative pose, which is world-relative for this top-level model.
The downloaded Gazebo 11.15.1 source, revision and hashes are in
`runs/gazebo-world-pose.R8RRM3RO/`. [Gazebo Classic upstream World implementation](https://github.com/gazebosim/gazebo-classic/blob/b22c6e15e52299865b31093b8feebc9ca19e26e8/gazebo/physics/World.cc)

The eight-CPU Alpha run `runs/acceptance-fleet-48883198787d/` collected
375 stamped poses. The first browser-loss case measured a 2.64 cm endpoint
around relay ACK and 0.87 cm peak excursion from the first model pose after
the full eight-joint Stop target matched. The second browser-loss case
hit a natural SDK timeout with the 20 ms CPU period selected. The original
guest parsed the request header 22.35 ms after the bridge send. The guest
then spent 29.93 ms wall time and 7.23 ms thread CPU reaching the failed
response send. The bridge had already timed out in `response_header`.
This miss differs from the earlier run in which the guest completed its
send before the bridge deadline. The timestamps do not identify the
scheduler or lock history behind either delay.

The 12-CPU Alpha diagnostic repeat `runs/acceptance-fleet-63bf5dbad01a/`
kept the 20 ms period, 50 ms RPC deadline and original SDK. It completed
eight Stop windows and collected 962 stamped poses. Seven of eight native
endpoints exceeded 1 cm, with a maximum of 3.07 cm. Seven moving-Stop
windows had a complete eight-joint match and a model pose bracket on the
same simulation clock. Their brackets were 0–17 ms and the largest
subsequent pose interval was 18 ms. In the +170 ms browser-loss case, the
body reached a further sampled 1.05 cm from the first post-match pose.
The other six post-match peaks were 0.40–0.84 cm. Explicit Stop had a
0.05 cm native endpoint and lacked a correlated changed-target comparison.

This locates real simulated displacement after reported target receipt
independently of ROS message arrival order. Target receipt is a setpoint
observation. The trace leaves settling, actuator fidelity and physical
PuppyPi behavior open. `stop-on-simulator-clock.png`, `joint-settling.json`,
the raw stamped poses and both SDK/bridge traces are retained. Drive loss
remains FAIL against the original endpoint gate.

### Forward and Reverse stop sweep at 25 cm/s

The [Reverse charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#reverse-at-the-same-stop-limit)
ran all eight hosted Chromium gestures in
`runs/acceptance-fleet-9a01d3904a20/`. The independent Forward repeat ran
the same set in `runs/acceptance-fleet-746832f26b74/`. The deployments
had identical backend source and web bundle fingerprints. Both used
the Alpha diagnostic quota of 12 CPUs with a 20 ms period, the
original Hiwonder SDK, and the same unchanged endpoint checks.

| Input | Native endpoints at or above 1 cm | Largest native endpoint | Largest sampled peak after the full joint target matched |
| --- | ---: | ---: | ---: |
| Forward | 6 / 8 | 3.33 cm | 1.97 cm |
| Reverse | 7 / 8 | 4.93 cm | 3.08 cm |

The Reverse run required measured backwards travel before each gesture
ended. Its eight signed observations ranged from −5.07 to −2.46 cm.
Its largest endpoint followed direct Chromium loss after the additional
45 ms hold. The matching eight-joint setpoint appeared within a 17 ms
model-pose bracket on the simulation clock. The 3.08 cm sampled peak
originated at the first model pose after that match. Earlier ACK delivery
alone would leave the measured post-target movement unaddressed. The two
directions were sampled independently and do not isolate the effects of
gait phase, contact, the stance transition or actuator dynamics. Physical
stopping distance remains unverified.

The Reverse run also exposed an incomplete JSON read while the runner
rewrote its live report. Drive loss now uses the shared Fleet report writer,
which publishes a completed file by renaming a temporary file in the same
directory. During the Forward repeat an independent reader observed 39
different published snapshots over 1,854 reads with no partial JSON.
The reader, derived figure and scoped teardown inventories are in
`runs/acceptance-matrix-_j4ytflv/`. Both suites still exit nonzero for the
measured displacement, and all resources owned by the two runs were released.

### Reverse Stop across the two existing dynamics profiles

The [profile comparison charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#compare-the-two-existing-dynamics-profiles)
completed eight 25 cm/s Reverse windows on each profile. The selected and
applied profiles matched. Both launches used the same Scout fingerprints,
original Hiwonder SDK, driver and board hashes, shared chassis collision,
and controller and timing configuration. Alpha used 12 CPUs with a 20 ms
period and a 50 ms SDK deadline. The two peer robots kept their normal
published-spec profiles and did not receive movement commands.

| Gazebo dynamics | Native endpoints over 1 cm | Largest native endpoint | Largest peak after the full Stop setpoint appeared |
| --- | ---: | ---: | ---: |
| `puppypi_published_specs_v1` | 7 / 8 | 4.65 cm | 3.02 cm |
| `vendor_cad_v1` | 7 / 8 | 3.58 cm | 2.36 cm |

Both runs also failed six relay endpoint comparisons. Each had seven
complete post-target model-pose observations. The explicit Stop after
release had an endpoint measurement but no changed-target interval in
either run. The vendor CAD profile reduced the largest measured endpoint
in this pair. Other gestures reversed the ordering. Both configurations
had measured displacement greater than 1 cm after a full Stop setpoint
match. Earlier command delivery alone would leave that movement in the
sampled runs. The profiles vary multiple dynamics parameters and the
manual gestures sample independent gait phases. The comparison does not
identify a specific parameter or validate physical stopping.

The actual runs are `runs/acceptance-fleet-5f5b3e4fdcef/` and
`runs/acceptance-fleet-b10bd5df4a84/`. The comparison plot, per-case JSON,
and final cleanup inventory are in
`runs/acceptance-matrix-62o5zgza/comparison/`. Both suites remain **FAIL**
at the unchanged criterion. The test-only profile selection leaves the
default Scout and Gazebo behavior intact.

### Turn stopping during browser loss

The [turn charter](../tests/acceptance/fleet/operator/drive/drive-loss.md#turns-during-browser-loss-and-stop)
exercised eight hosted Chromium paths in each direction. Each gesture began
with measured signed rotation and an acknowledged pure yaw command of
±0.3491 rad/s. The tests retained the existing host and native planar
endpoint checks and verified original Hiwonder SDK zero receipts. The
native yaw measurements use the existing around-ACK pose window. The
12-CPU diagnostic Alpha profile kept the 20 ms quota period and the
unchanged controller and motion deadlines.

| Turn | Native planar endpoints at or above 1 cm | Largest native planar endpoint | Largest observed yaw after ACK | Largest observed yaw after controller target receipts |
| --- | ---: | ---: | ---: | ---: |
| Left | 0 / 8 | 0.739 cm | 5.74° | 2.42° |
| Right | 1 / 8 | 1.042 cm | 5.52° | 3.54° |

The right-turn browser loss after an additional 45 ms hold measured
0.974 cm through the legacy relay comparison and 1.042 cm through the
native comparison, so the matrix preserved FAIL. The same trial had
3.54° of sampled yaw after the first pose following the eight individual
controller setpoint matches. The final 100 ms of that window showed
less than 0.01° of yaw excursion. This locates part of the angular
transient after reported setpoint receipt on the callback clock. The
receipts do not establish synchronized target convergence or response
on a physical robot.

The failed planar endpoint was bracketed by native pose receipts
24.61 ms before and 2.04 ms after the ACK. The largest gap between
post-ACK poses was 28.22 ms. The latest changed target was published
34.04 ms after the zero callback returned. The last of the eight first
matching controller callbacks arrived 2.06 ms after that publication.
The stamped model-pose comparison after the first complete matching
controller frame measured a 0.62 cm excursion in this trial.

The left-turn run in `runs/acceptance-fleet-5baf3aac10aa/` passed the
original endpoint gates. The right-turn run in
`runs/acceptance-fleet-0b7df4bfa704/` completed all eight measurements
and failed the native endpoint gate. Both retained one genuine held
turn heartbeat on its original upstream connection, rejected it,
and observed no new SDK movement command. The two runs released the
owned Docker resources and loopback listeners. The comparison plot
is `runs/acceptance-matrix-kc7dzzu5/turn-stop-comparison.png`. The
yaw results are measurements. No angular acceptance limit or physical
stopping guarantee has been established.

The separate `drive-directions` repeat in
`runs/acceptance-fleet-730c5bb1385d/` used the rebuilt app and shared
yaw measurement. Left keyboard release and diagonal touch cancellation
passed the original endpoint checks. Reverse pointer release and
right-turn global STOP received zero but measured respective native
endpoints of 2.067 cm and 1.00096 cm. The matrix retained both
failures and removed the test resources.

### Measured body motion on the Drive screen

The Drive footer now shows Gazebo's independently observed planar
speed and signed yaw rate next to command status, without opening the
diagnostics panel or shrinking the camera with another row. The readout
requires a fresh motion sample for the active Gazebo camera session.
After global Stop it requires a sample timestamp at or after the host
ACK. It expires using the remaining motion-age budget at WebSocket
receipt and becomes unavailable without a current sample. Physical
mode has no Gazebo readout.

The [motion-readout charter](../tests/acceptance/fleet/operator/drive/drive-motion-readout.md)
compares what Chromium actually renders to the matching production
WebSocket status in a 667 × 375 landscape viewport. In
`runs/acceptance-fleet-451f43e486c7/`, the screen showed
`Zero command acknowledged` and `Body 1.6 cm/s · -10.4°/s` at the same
time. The sample reached the Gazebo model-state callback 38.4 ms after
the host acknowledgement. Withholding status from the browser removed
the readout while the deployed Gazebo and original SDK kept running
at zero command. Restoring real statuses restored measurements without
rearming. The 1 cm endpoint failures remain open.

The final run in `runs/acceptance-fleet-76e0aa75ab5f/` passed, with
0.7 cm/s and −10.8°/s from a callback received 41.2 ms after ACK.
It restored a current `0.0 cm/s · 0.0°/s` sample after status delivery
resumed. The separate landscape run in
`runs/acceptance-fleet-ba45299945cc/` completed 44 workspace and viewport
checks. It exercised 667 × 375, 900 × 420, 1024 × 576 and 1280 × 720 with
no layout findings. All three deployments released their test-owned
containers, network, image tags, sockets and listeners.

The [transport-age repeat](../tests/acceptance/fleet/operator/drive/drive-motion-readout.md#hosted-repeat)
held a genuine status for 871 ms against the original 500 ms motion
budget. Chromium did not render that sample after delivery and resumed
the readout when fresh statuses returned. The default Drive-loss repeat
passed its four windows. The expanded eight-window sweep still failed
at 16 cm/s. In the +95 ms browser-loss case, the independent observer
measured a 1.50 cm endpoint. About 1.32 cm of the projection along
that endpoint direction had occurred by the first native pose after the
full Stop setpoint matched, 73.7 ms after host ACK. The body showed a
further 0.47 cm sampled peak from that pose. This locates displacement
relative to recorded events and does not isolate its cause.
[Joint and body analysis](research/2026-12-15-evidence/acceptance/matrix/matrix-a5j6ircr/joint-settling.json)

### Drive after sustained Observe

The [monitoring charter](../tests/acceptance/fleet/operator/drive/drive-after-monitoring.md)
leaves Alpha's actual camera open for one minute before the operator enters
Drive. It samples painted frame identity, SDK readiness and motion counters
every two seconds. The held Forward trial requires measured Gazebo movement.
Stop is witnessed separately in the host acknowledgement and the later SDK
snapshot.

The first run in `runs/acceptance-fleet-a4d9d6de72b6/` observed no fault through
the idle period and measured 1.51 cm of movement. Its Stop assertion failed
because the first state read still carried the SDK counter from before Stop.
The runner now records that first read and waits for the newer SDK snapshot
while requiring an acknowledged zero.

On the default-period repeat in `runs/acceptance-fleet-83e6e7246ab0/`, all 31
camera paints and SDK snapshots were observed in the same session. SDK
movement stayed at zero until Arm and Forward. Alpha then moved 1.09 cm, and
the SDK Stop counter advanced from zero to one. The HTTP reply was observed
at 45 ms and the newer SDK snapshot at 174 ms after the browser initiated
STOP. These times include polling and browser overhead. They do not measure
physical settling. The two cgroup quotas were `800000 100000` for Gazebo and
`200000 100000` for the SDK. Neither group added a throttled period during
the sampled minute. A separate Firefox repeat at the default period in
`runs/acceptance-fleet-226e41bfd88a/` completed its 44 layout checks. Neither
repeat captured a natural timeout.

The short-period repeat in `runs/acceptance-fleet-c4eb2d194d73/` also passed
the 31 samples, measured 2.44 cm on the following Forward input and
confirmed SDK Stop. Gazebo's `cpu.max` was `160000 20000` at the same
eight-CPU budget. It accumulated four throttled periods over the minute
while the SDK cgroup accumulated zero. There was no observed timeout in
that deployment. This is one observation per period setting.

The Linux scheduler can throttle a group after its CPU budget is consumed
until the next period. An idle run without throttling does not reproduce
the previously measured receive delay near throttling. The failed 25 cm/s
Stop-distance gate remains separate. [Linux CFS bandwidth control](https://docs.kernel.org/scheduler/sched-bwc.html)

The timeout diagnostic now freezes the SDK request elapsed time at failure
before emitting the optional trace. Drive labels this value **SDK request
elapsed**. In `runs/acceptance-fleet-57512bfea208/`, the two controlled
pauses missed the 50 ms deadline in `response_header` after 50.42 and
50.65 ms. The status durations matched the corresponding bridge trace
timestamps. The real clipboard contained the first fault, exact stage and
displayed elapsed time. Short-pause recovery admitted no motion before
explicit Arm and measured Forward travel. The longer pause left the SDK
watchdog locked while the original camera kept advancing.

The five deployments in this series released their containers, networks,
image tags, management sockets and published listeners. The inventory is
in `runs/acceptance-matrix-v9012761/teardown-inventory.json`.

### Same-session SDK timeout recovery in Fleet

The [recovery charter](../tests/acceptance/fleet/operator/recovery/sdk-timeout-recovery.md)
pauses Alpha's original QEMU SDK process while an actual Chromium
Forward gesture is moving the Gazebo robot. It checks the fault and
camera while output is locked, uses the normal Recover controller
action, and keeps peer camera and command evidence separate.

The first two executions in `runs/acceptance-fleet-bwYvv6bm/` and
`runs/acceptance-fleet-Aq5HueaG/` kept the SDK paused while collecting
fault evidence. In the second run the exact deadline matched a guest
request received after resume. The UI submitted recovery and got HTTP
202 with pending state. The zero-only attempt then failed with
`ORIGINAL_SDK_WORKER_FAULT: SDK_HEARTBEAT_EXPIRED`. The latched fault
and restart instruction were present, while the watchdog cause was
only inside the collapsed timing details and the copy payload.
The hosted charter now bounds the transient pause before collecting
browser evidence and exercises the expired-watchdog branch separately.
Drive shows the asynchronous recovery failure above the restart instruction.

The first timed Compose pause had an upper bound of 424 ms in
`runs/acceptance-fleet-OHGjntkN/`. It failed the experiment's short-pause
precondition. The runner now resolves the original process from the
disposable Compose service and brackets its suspend and resume signals.

The completed run `runs/acceptance-fleet-r4wO0WR7/` passed both branches.
The short signal interval was 120.6–120.7 ms. The SDK rejected the exact
expired request before execution. Browser recovery confirmed the same
session and increased the original Stop count from 3 to 6 while the
command count stayed at 7. The operator explicitly armed again and
measured 2.78 cm signed forward travel before release and global STOP.
Bravo and Charlie retained advancing cameras and unchanged SDK motion
counters.

The extended signal interval was 450.6–450.7 ms. The exact request
matched the guest's heartbeat expiry. Recovery remained locked and the
new reason and restart instruction fit in the 667 × 375 Chromium
landscape view. Alpha's camera kept its session and continued advancing.
The browser report, screenshots and trace ship with the deployment
fingerprints and teardown receipt in the run directory. This run
qualifies recovery behavior in the hosted simulator. The independent
1 cm endpoint, sustained tracking and physical Android/Pi gates remain
open.

### Admin Start after a latched SDK watchdog fault

The extended [SDK timeout charter](../tests/acceptance/fleet/operator/recovery/sdk-timeout-recovery.md#restart-the-faulted-pair-from-admin)
first verifies short-pause recovery on the original session. It then expires
the real guest heartbeat during held Forward and uses the Admin Start
control after the same-session recovery returns `SDK_HEARTBEAT_EXPIRED`.

The baseline `runs/acceptance-fleet-38417d036b38/` returned a failed Start
on Alpha. Docker still listed both containers running. Both process IDs
and start timestamps stayed unchanged through `compose up`. The existing
camera advanced, but the controller remained faulted and Arm stayed locked.

Admin Start now checks the current bridge fault and disarmed evidence under
the maintenance hold. It stops the owned faulted Gazebo/SDK pair and starts
it through the existing Compose path. Release requires a new camera source,
ready control, and a correlated zero on the restarted original SDK.
Healthy Start, missing-SDK Start and the Admin Stop zero check retain
their existing paths.

The first rebuilt `sdk-timeout-recovery` run in
`runs/acceptance-fleet-25a24eae0185/` passed. During Admin Start, Drive
reported disarmed and unavailable. Both process start times changed, the
camera source and SDK session changed, and the matching SDK startup zero
arrived with command count zero. The already-paired Operator explicitly
armed and moved on the new source and confirmed STOP. Bravo and Charlie
kept their process generations, camera sessions and motion counters.

The SDK-only loss regression in `runs/acceptance-fleet-cbf0a50740d5/`
also passed. Admin Stop failed with no SDK zero and preserved the hold.
Admin Start then recovered only Bravo. Explicit Drive moved 12.11 cm
before a new acknowledged Stop.

The follow-up rechecks the bridge state after acquiring maintenance so a
concurrent operator recovery cannot leave Start relying on the pre-hold
snapshot. Its first verification at `runs/acceptance-fleet-18de75c3ee14/`
failed before launching Scout or Chromium. Alpha never became healthy and
the guest logged a closed SDK socket. That startup failure does not provide
an observation of the Admin recovery path.

The next repeat at `runs/acceptance-fleet-ed9583af2d16/` exposed a separate
measurement issue in the short-pause check. The last acknowledged SDK
snapshot counted four commands. The bridge timed out waiting for the next
header. The exact guest trace completed the active sample 12.18 ms after
the bridge sent it, within the 50 ms deadline, then lost the reply when
the socket closed. Recovery observed five commands from the same SDK
session. Comparing the recovered count only to the last acknowledged
snapshot therefore misses an in-flight commit. The guest trace now records
the result's command count before the reply is sent. The browser assertion
accepts a count increase only when the exact expired RPC's pre-deadline
result accounts for the entire increase. The recovery mechanism remains
the original zero-only path.

The final rebuilt run in `runs/acceptance-fleet-ba1b23c7319b/` passed both
timeout branches and the Admin restart. The short pause did not produce
a count discrepancy in this repeat. The new SDK logs carried the actual
result counts. After the long pause, Admin showed Ready on a new camera
source with one startup Stop and zero movement commands. Explicit Arm and
Forward then advanced the new SDK counter. A new Stop brought its stop
counter to two. `runs/acceptance-matrix-o0fe2o96/teardown-inventory.json`
records that the six deployments released their owned test resources.

### Gazebo readiness diagnostics

In `runs/acceptance-fleet-18de75c3ee14/`, Alpha's SDK was healthy, and the
Gazebo probe reached the final readiness assertion on 15 consecutive
checks. It had already read a fresh JPEG from the configured backend.
Docker preserved an `AssertionError` without the original bridge state.
The guest trace shows an idle reply sent before its deadline and a later
socket close. This evidence cannot determine why the bridge was unready.

The simulator image now carries a read-only probe at
`puppypi_sim.readiness`. Compose checks the same relay payload bounds,
JPEG, camera age and backend readiness. The probe reports the bridge
fault, RPC stage and timing when available and the failed recovery reason.
An unready bridge still fails the probe even when the renderer continues.

In `runs/acceptance-fleet-b3fb2cfb0861/`, the three original SDK/Gazebo
pairs booted and Scout passed the [SDK recovery journey](../tests/acceptance/fleet/operator/recovery/sdk-timeout-recovery.md).
While Alpha's camera advanced after the 450 ms pause, the scheduled Docker
probe exited 1 and recorded `SDK_HEARTBEAT_EXPIRED` and the
`response_header` phase at 50.4 ms against the 50 ms deadline. This
matched the operator's visible fault. The shorter pause recovered in the
same SDK session. The expired-watchdog case then passed Admin Start,
verified zero in a new SDK session, and measured 1.34 cm of signed
forward travel after explicit Arm. STOP received a new acknowledgement.
The diagnostic probe addresses the missing boot evidence. Intermittent
startup timing and physical PuppyPi acceptance remain open.

The separate default-period run in `runs/acceptance-fleet-a926e0514962/`
passed the cold-start browser journey. Scout and Admin were running before
any simulator containers existed. Admin started each pair, stopped and
restarted Alpha while Bravo's camera advanced, and stopped all three with
correlated zero receipts. The Alpha capture retained its exact bytes
after restart. The intermediate Admin screenshot still shows Starting
for Alpha after the operator view has become ready. The recorded API
operation and operator checks verified the transition. Both runs
released their containers, networks, image tags, sockets and loopback
listeners.

### Failed Start from the Admin dashboard

The [failed-start charter](../tests/acceptance/fleet/admin/cold-start.md#diagnose-a-failed-simulator-start-in-admin)
uses one test-only change to the disposable Gazebo profile. Alpha requires
a camera frame at most one microsecond old for Drive. Gazebo and the
original QEMU SDK still run the deployed code. The renderer continues to
send current JPEGs, but none meet the test profile's motion threshold.

In the baseline `runs/acceptance-fleet-4a350eec3674/`, Docker recorded a
readiness failure with fresh RGB and current joint feedback. Admin showed
a truncated Compose progress log ending in `is unhealthy`. The actual SDK
motion command count stayed at zero and Drive stayed disarmed. The browser
journey failed at the missing readiness explanation on the Admin row.

On a failed Compose Start, the supervisor now reads the failed Gazebo
probe for the target Compose project and carries it to the same Admin
row. The operation retains the original Compose error separately. The
probe distinguishes a frame exceeding the configured Drive age limit
from a waiting controller or other motion feedback. The startup hold
still requires ready state and a confirmed original SDK zero to release.

The rebuilt `runs/acceptance-fleet-3adeca1130a7/` passed the full browser
journey. Admin displayed the Gazebo failure with the observed frame age
of 66.79 ms and the one-microsecond test limit. Its stored probe matched
the target container, while Scout still displayed RGB with Drive locked
and the original SDK command count at zero. Admin Stop got a correlated
zero acknowledgement from that same SDK session. After the harness restored
the original profile, Admin Start cleared the alert and confirmed zero
from a new SDK session. The operator explicitly armed and measured 9.04 cm
of signed forward travel before STOP. Starting and stopping all three
simulators, the peer camera continuity check and capture preservation also
passed. Both deployments released their scoped test resources.

In that run, the Drive screenshot still said `Robot unavailable` during
the maintenance hold. The exact startup diagnosis was only visible in Admin.

### Drive readiness while the camera is live

The simulation bridge now emits the result of the same readiness predicate
that gates simulator movement. The diagnostic names the blocking condition
and includes the recorded age and configured limit when one caused the block.
The probe uses that snapshot from the relay. Scout reports the independent
host maintenance hold, and Drive shows the hold and the live simulator
reason alongside the camera. It keeps the notice and copy text stable
across successive frames with the same reason. Latched controller faults
retain the existing recovery actions.

The hosted Chromium repeat in `runs/acceptance-fleet-4fd5cfab4863/`
showed `Simulator maintenance` together with the advancing Alpha RGB
image and a disabled Arm. The bridge recorded a 53.01 ms frame at the
observed API read against the one-microsecond test limit. **Copy error**
put the live reason and `camera_frame_expired` in the browser clipboard.
After the test restored the original profile, Admin Start confirmed zero
in a new SDK session and the notice disappeared in the same Operator
tab. An explicit Arm and Forward advanced Alpha by 1.01 cm in Gazebo
before the browser confirmed STOP. The peer transition and capture
checks passed. This test exercised the rebuilt Compose deployment and
did not exercise a physical camera or actuators.

The same source passed the independent SDK timeout journey in
`runs/acceptance-fleet-228aedbbb483/`. The timeout and expired watchdog
still surfaced as the existing controller fault, the same-session zero
recovery worked for the short pause, and the longer pause required a new
session from Admin. Scout then moved and stopped Alpha with a fresh SDK
receipt. Both deployments released their scoped test resources.

### Unlinked SDK startup socket

The idle original Hiwonder SDK experiment in
`runs/sdk-health-c6re5uu7/` measured nine alternating executions per
probe in the same QEMU container. The old passive command had a median
wall time of 1.261 s. Running that command with isolated Python startup
had a median of 1.164 s. These are complete Docker exec wall times
including QEMU startup. The experiment did not measure RPC interruption
or explain the natural controller deadline misses.

In the same disposable guest, unlinking the socket pathname left the
old probe returning exit 0. The existing listener remained in
`/proc/net/unix` while the pathname was absent. The updated SDK probe
checks the startup record, the pathname's socket type and the listener.
It does not connect to the original SDK's single RPC channel. The
startup supervisor surfaces either the SDK or Gazebo readiness
diagnosis from the failed Compose project on the matching Admin row.

The [SDK startup charter](../tests/acceptance/fleet/admin/cold-start.md#diagnose-an-inaccessible-sdk-startup-socket)
passed in `runs/acceptance-fleet-62645d807950/`. Docker ran the new
probe against the real SDK under QEMU. After the harness removed the
pathname, the same live SDK PID became unhealthy and the Admin Start
failed with that probe's reason. Gazebo remained in Docker's created
state without a PID, and Scout reported no camera and disarmed Drive.
The harness stopped the faulted SDK to clear the injection. From the
same browser tabs, Admin Start then obtained zero in a new SDK
session. Alpha moved 8.02 cm after explicit Arm and returned to zero.
Capture preservation and the three-simulator start/stop checks passed.
That run still required host intervention for the failed SDK process.

The existing Gazebo-readiness journey also passed on the generalized
Admin diagnostic path in `runs/acceptance-fleet-7dd1213b1817/`. The
healthy SDK allowed Gazebo to launch, and only the Gazebo camera-age
failure was shown during the deliberate fault. Both launcher-owned
deployments released their container, network, image-tag, socket and
loopback resources.

### Retry the SDK-only boot from Admin

The strengthened startup journey leaves the failed SDK process in
place and clicks **Start simulator** again in the same Admin tab.
The baseline in `runs/acceptance-fleet-e88c81b15c02/` failed at that step.
Compose reused the unhealthy SDK and Admin returned the missing-socket
diagnostic again.

The supervisor now verifies the disconnected and disarmed Scout state
under the maintenance hold. It replaces the SDK process only when
Docker reports that it is unhealthy and Gazebo is still created,
without a PID or a start timestamp. The remaining startup sequence
uses the normal readiness check and a new original SDK zero receipt
before releasing the hold. A previously started Gazebo container or an
unverified service state does not qualify for this SDK-only retry.

The rebuilt Compose run in `runs/acceptance-fleet-c73f021a361f/`
passed the strengthened journey. The second Start replaced the SDK
PID and session and cleared the diagnostic on the same Admin tab.
The matching startup receipt belonged to the new original SDK session
with zero motion commands recorded. The same operator tab explicitly
armed Alpha and measured 1.66 cm of forward travel before STOP. The
journey retained its capture preservation, peer-camera continuity,
and three-simulator shutdown checks.

The independent SDK-loss regression in
`runs/acceptance-fleet-29cedefaf384/` killed Bravo's original SDK while
the robot was commanded to move. Gazebo remained running with live RGB.
Admin Stop kept the maintenance hold and reported that the SDK zero
receipt was missing. The separate existing Start recovery replaced
the running scenario's pair, confirmed a fresh SDK zero and supported
explicit Arm, motion and STOP. Alpha and Charlie kept their original
camera sources. The baseline and both rebuilt deployments released
their scoped Docker and loopback resources.

## Phone Observer stop and robot switch

The [Phone Observer charter](../tests/acceptance/fleet/evidence/phone-observer.md)
pairs an independent publisher and viewer with the hosted Fleet. The
test encodes original Charlie Gazebo images as a prerecorded Y4M clip
and uses Chromium's file-backed test camera. The browser still calls
the production camera, JPEG upload, mailbox and preview paths.
[Chromium file capture implementation](https://raw.githubusercontent.com/chromium/chromium/main/media/capture/video/file_video_capture_device.cc)

The first setup trial `runs/acceptance-fleet-9502FhtQ/` obtained the
original camera frames and hit Chromium's virtual camera permission
error. Granting the browser's test camera UI allowed capture. The next
trial `runs/acceptance-fleet-o27408cA/` served a real JPEG to the viewer.
Playwright's request metadata lacked the binary upload body in that
walk. The completed reproduction measures the actual upload Blob in
the browser, passes it through to the real fetch and compares its digest
with the served bytes.

In the baseline `runs/acceptance-fleet-YJBOqV9Y/`, the byte comparison
passed. The viewer displayed the offline badge and removed the old
image after the publisher stopped. Releasing an older successful JPEG
at 865 ms inserted an image element again in the offline preview. The
DOM observer saw the insertion before decode. The record retains the
specific request and digest.

The preview now selects the active source session in the existing
bounded reader and invalidates it when availability ends. The rendered
JPEG is ordered by the real session and sequence, and object URLs are
released on that transition.

The rebuilt run `runs/acceptance-fleet-AQ1raqKT/` passed the same
browser gesture with a successful JPEG held for 875 ms. When the old
response arrived, the offline preview recorded zero image insertions.
Sharing again produced a distinct source session and a painted 640×480
image. Switching the publisher from Alpha to Bravo cleared Alpha's
mailbox, and its previous frame returned HTTP 404. Bravo and Charlie
remained without an external source. All three robot cameras kept
advancing on their original source IDs and controls remained disarmed.
The Fleet runner released its containers, network, image tags and
listeners. The browser single-host Phone Observer test and nine
frame-scheduling and Drive diagnostic tests also passed.

### Viewer status outage during active sharing

The [extended charter](../tests/acceptance/fleet/evidence/phone-observer.md) holds
the viewer's real status responses while an independently paired
publisher continues sharing into the same Fleet. The browser route
forwards to the actual host and withholds the response from the viewer.
Publisher uploads and the status reads from the second browser are
unaffected.

In `runs/acceptance-fleet-UhnZ8YFY/`, the publisher advanced from
sequence 1 to 5 during the hold. After 2.16 seconds the viewer still
showed the old image and `External camera online`. Only one status
request had reached the host through the browser route. The client
allowed one request at a time but had no deadline on that request.

The observer now bounds each status request to 1.5 seconds, skips
overlapping poll ticks, and cancels the request when the observer closes.
An unavailable status invalidates the source and clears the displayed
frame and pending reads. A later status response selects the current
source again. Viewer connection state and publisher errors are independent.

The first rebuilt run `runs/acceptance-fleet-p0duAe8q/` showed the
unavailable badge and an empty preview during the hold. The host saw a
second status poll while the publisher kept advancing. The test adapter
then failed while trying to deliver a response after Chromium had already
cancelled its request. The rerun records cancelled and delivered responses
as separate outcomes and requires both to exercise recovery.

Run `runs/acceptance-fleet-pKo7MS5E/` passed the outage and recovery.
Two status polls reached the host during the 2.15-second hold. The viewer
cleared the preview and displayed `Camera status unavailable`, while the
publisher advanced from sequence 1 to 5. Chromium cancelled the first
response. When the path reopened, the retry was delivered and the viewer
decoded a frame from the same publisher session, which had reached
sequence 6. Switching the publisher to Bravo again cleared the Alpha
mailbox and made its previous JPEG return HTTP 404. Screenshots and
response outcomes are recorded in the run directory.

The final repeat `runs/acceptance-fleet-p2mQRBWN/` passed with a
2.16-second hold and verified the same browser document time origin
before the outage and after recovery. All four runs released their
owned Fleet containers, networks, image tags and test listeners.

### Receipt age for the displayed external frame

Run `runs/acceptance-fleet-WhK95mpQ/` held the next successful JPEG
while the publisher and viewer status path continued. The same decoded
image remained visible for another 1,060 ms, but its `Arrival age`
readout fell from 309 ms to 83 ms. The readout came from the latest
mailbox status even while the displayed image had not changed.

The scoped JPEG response now carries `X-Host-Receipt-Age-Ms`. The host
reads that monotonic age and the bytes from the same mailbox entry under
one lock. The browser reuses the Drive age calculation. It adds the
whole request interval and browser-monotonic time since body receipt to
provide an upper bound at rendering. This can overestimate the age
because the request also contains time before the host took the age
sample. The metric starts at host receipt of the upload. Phone source
age, clock offset, and calibration are still unknown.

The `usePhoneObserverFeed` hook owns viewer polling, the latest-frame
reader and the preview's object URLs. A replacement decodes in one
hidden image while the old image and its age remain visible. The view
switches the image and its age together when decoding succeeds. The
viewer has one active JPEG fetch, one replaceable pending trigger, and
at most two image URLs. Stop and status loss invalidate pending and
displayed images, as before.

Run `runs/acceptance-fleet-jkSXNjP4/` held the next JPEG while the same
visible decoded image remained in place. The bound grew from 621 ms
to 1,698 ms over 1,059 ms of browser-monotonic time. The held response
carried a host receipt age of 133 ms. After release the viewer showed a
different decoded image with a bound of 1,225 ms. Byte equality, Stop,
outage recovery in the same document and the publisher's robot switch
also passed. The focused browser and Python suites and the nine scheduler
checks passed. Both Fleet runs released their owned resources.

### JPEG replaced before the viewer request reaches the host

The [Phone Observer charter](../tests/acceptance/fleet/evidence/phone-observer.md)
pauses the next real request before forwarding it to the Fleet host.
The independently paired publisher keeps using the browser camera.
Once the host reports a newer sequence in the same session, the viewer's
original request goes through the production HTTP route.

In `runs/acceptance-fleet-f2WRUcnH/`, the host had accepted sequence 4 by
the time it received the viewer request for sequence 3. The browser
received HTTP 404 `OBSERVER_FRAME_NOT_FOUND`. The preview's mutation
record contained two visible states. Both were decoded images, including
the previous image and its replacement. The same viewing and publishing
sessions continued. The existing age, Stop, status recovery and target
switch checks also passed.

The matrix repeat `runs/acceptance-matrix-5ga0vozv/` recorded PASS and
exit code 0 for `phone-observer`. Its deployment `runs/acceptance-fleet-FN9CRBXT/`
repeated the 404 on sequence 4 after the host accepted sequence 5 and
again recorded two decoded preview states. Both deployments released their
owned containers, network, image tags and listener ports.

### Publisher sign-out revokes the external camera

The [publisher sign-out charter](../tests/acceptance/fleet/evidence/phone-observer.md#publisher-signs-out-during-an-active-share)
reproduced a readable old JPEG after the host acknowledged sign-out.
The mailbox now checks the publisher's pairing authority on state and
image reads, new starts and final upload admission. The final hosted
repeat returned HTTP 404 for the old JPEG, cleared the viewer at its next
status update and ended the sender's media track. Re-pairing restored a
new publication in the same viewer document, with the uploaded and
served JPEG digests matching.

The [phone pairing-expiry charter](../tests/acceptance/fleet/evidence/phone-observer.md#publisher-pairing-expires-while-sharing)
separately observed the server's 24-second test pairing deadline during a
live share. The original cookie returned 401, while the later-paired
viewer kept access to the robot feed and received 404 for the old phone
JPEG. The viewer cleared the preview and the sender's video track ended.
Explicit re-pair and Share produced a new phone-camera source in the same
viewing document.

## Competing selections across two tabs

The [selection charter](../tests/acceptance/fleet/operator/selection/selection-race.md) passed
in `runs/acceptance-fleet-cof82wOW/`. Both tabs used generation 1. Bravo
accepted the first request while its real HTTP response was delayed. The
second tab's Charlie request received HTTP 409
`FLEET_SELECTION_CHANGED`. Its route, picker and decoded camera remained
on Alpha. After the second tab received the current generation, selecting
Charlie worked and Bravo lost its ability to Arm from the first tab.

The next six changes advanced generations 4 through 9. Each target's
camera kept its source identity, and the three original SDK motion
counters stayed unchanged. The run retains the response sequence,
generation, frame IDs and the screenshot of the conflicting selection.
The repeat in `runs/acceptance-fleet-jfMcaMC0/` checked the app's actual
paint events for the rejected Alpha view and for the six rapid switches.
Every painted camera session matched the route's expected source.

The follow-up in `runs/acceptance-fleet-d71fb56b044e/` moved Alpha before
switching to Bravo. Scout acknowledged zero on Alpha and committed the
switch, but a withheld response left the browser picker disabled after
eight seconds. The fixed product passed in
`runs/acceptance-fleet-8c5c50ee3b08/`. At 900 × 420 the picker recovered
after the five-second client deadline and offered to open Bravo using
the newer Fleet generation. Bravo's decoded camera painted with Drive
disarmed and no second selection POST. A separate dropped request left
Bravo selected until the operator explicitly selected Charlie again.

The same revision passed the companion `fleet` scenario in
`runs/acceptance-fleet-638a91ecc9d3/`. It exercised a normal moving
handoff, kept Bravo's camera available while Alpha's zero was
unconfirmed, and required an explicit Arm after the stop retry. Admin
also exercised runtime Telemetry off/on, SDK loss and recovery, and the
Compose capacity limit against the hosted deployment.

The separate synthetic browser suite in
`runs/acceptance-matrix-2anyvq5o/app-test.log` recorded 86 passes and
one `STALE_CONTROL` failure in the 400 ms round-trip fixture. The same
case passed three isolated repeats with the same bundle. The original
trace is retained in `fixture-400ms-failure/` and the cause of the
intermittent failure remains open. All three scoped Compose teardowns
exited successfully and the final `teardown-inventory.json` found no
remaining scoped resources or test listeners.

## Delayed Drive and explicit re-arm

The [Drive latency charter](../tests/acceptance/fleet/operator/drive/drive-latency.md)
separates a late control request from a late response to an old gesture.
In `runs/acceptance-fleet-c48dffa99fa4/`, the host expired Alpha's lease
and acknowledged zero. A delayed `NOT_CONTROLLER` from that gesture then
cancelled the operator's re-arm before the browser sent it.

The rebuilt Fleet passed in `runs/acceptance-fleet-169ab818f9c5/`.
With 200 ms of injected delay each way, Alpha moved and release registered
a new original SDK stop. With 650 ms injected on the uplink, the lease
expired and Alpha acknowledged zero while its camera continued to paint.
When the browser received the genuine old Drive error just after the new
Arm click, it sent one new Arm request. Scout accepted it and a new held
gesture produced measured Gazebo motion. Challenge and lease each
retained their 450 ms limits. This verifies local Chromium and Gazebo
recovery, with synthetic transport delays applied to genuine messages.
The separate 400 ms and 600 ms browser fixtures passed three repeats each
against the rebuilt bundle. The earlier intermittent over-deadline result
is still recorded. All three disposable Fleet runs and the browser test
server exited, with no matching Docker resources or test listeners left in
`runs/acceptance-matrix-wd6p8jxe/teardown-inventory.json`.

## Operator session expiry during Drive

The [expiry charter](../tests/acceptance/fleet/operator/sessions/session-expiry.md) runs the
production session clock with a declared 24-second Fleet operator lifetime.
A separately paired Admin and later operator observer verify the same live
deployment throughout expiry. The lifetime is eight hours by default.

In `runs/acceptance-fleet-YqlJ5byt/`, Alpha moved under a held Forward
input before the expiry. The original Drive socket closed 24.04 s after
pairing submission. The expired cookie received HTTP 401 on both the
session and scoped camera routes. The independent operator observed
disarm, reason `operator_disconnected` and a new bridge zero ACK. Admin
still returned HTTP 200 for its own session.

Drive reopened pairing, while the Fleet picker kept its stale selector and
displayed a generic HTTP 401 message. It had no input for re-pairing. The
original browser screenshot and failing result preserve this difference.
The UI now shares one expiry transition for an unauthorized fleet poll or
selection response. It opens the pairing form with the localized expiry
message and discards the old per-document picker state.

The repeat in `runs/acceptance-fleet-SRD92eK0/` passed. The original Drive
socket closed after 24.05 s. Scout observed a new bridge zero ACK, and the
old cookie was refused on the session and camera routes. Both browser tabs
showed pairing with the expiry message. The picker removed its old robot
selector, then accepted the pairing code via Enter. The operator explicitly
selected Alpha, saw its original live camera source, and had to Arm again
before moving and stopping. The old cookie still returned HTTP 401 after
re-pairing. Bravo and Charlie kept their camera session IDs and unchanged
SDK motion counters. The run retains both pairing screenshots and the
diagnostic timeline.

The ordinary Fleet selection rerun in `runs/acceptance-fleet-Re5Rr3kq/`
also passed with the default session configuration. A stale selection still
received HTTP 409, and all six browser camera paints matched their targets.
The two disposable deployments left no test container, network, image
tag or published port.

### Reclaim expired selections when pairing

The operator session store already removed expired sessions on successful
pairing. Fleet kept their per-session selections until explicit sign-out.
A reproduction with the real one-second session clock left two Fleet selections
for one valid session. After the fix, the next successful pairing leaves one
selection and the expired session cannot allocate another. The records are in
`runs/fleet-selection-expiry.VjygHOOi/`. Expired selections may remain in memory
while the system is idle. Motion authority still expires with the session.

The first hosted run in `runs/acceptance-fleet-49669278d8f7/` observed HTTP 401,
the Drive socket closing, and a new zero acknowledgement. It failed at the
cleanup evidence check. The private Uvicorn listener set the shared error
logger to `WARNING`, which suppressed the cleanup count. The private listener
now inherits the process logging configuration. The count excludes credentials
and selection contents.

The Compose/Chromium retest in `runs/acceptance-fleet-027d173fcfbe/` passed.
The expired Drive socket closed 24.04 s after pairing submission, stopped
with a new zero acknowledgement and opened the pairing form in both tabs.
The next pairing removed exactly one expired selection. The independently
paired observer kept Bravo at generation 1. The operator selected Alpha,
armed explicitly, moved and stopped. The old cookie still returned HTTP 401.
The parallel-tab selection journey in `runs/acceptance-fleet-47b2613afb63/`
also passed. The stale choice returned HTTP 409 and all six subsequent
switches painted their corresponding live sources. The teardown inventory in
`runs/acceptance-matrix-nqneyzb_/` found no owned containers, networks, image
tags, sockets or test ports left open.

### Explicit sign-out in a second tab during Drive

The [shared-session charter](../tests/acceptance/fleet/operator/sessions/sign-out.md)
uses the normal session lifetime and two tabs in the same paired Chromium
context. An independent context keeps Bravo selected. The second Alpha
tab signs out through Console settings while the first tab still holds
Forward on the measured Gazebo/Hiwonder path.

In `runs/acceptance-fleet-267caf2660c1/`, Alpha moved 1.35 cm before the
logout. The second tab received HTTP 200. Alpha's SDK stop counter then
advanced from zero to one, the adapter returned a fresh zero acknowledgement,
and the Drive socket closed. The Drive tab sent no Stop and recorded no
focus loss between starting Forward and logout. The independent Bravo
session and its camera kept advancing.

Both Alpha tabs returned to pairing, but the Drive tab attributed the
logout to expiry. `sign-out-drive.png` preserves the incorrect prompt.
The app now reports that the device is no longer paired when the host
rejects the established session. The message applies to both explicit
logout in another tab and natural expiry, since the client receives no
distinct reason for them. The English default and Vietnamese locale share
the same message contract.

The rebuilt `sign-out` run in `runs/acceptance-fleet-769c689d4942/` passed.
After 2.80 cm of measured Forward travel, logout closed the moving tab's
socket and produced a fresh zero with SDK stop count one. Both tabs
returned to pairing and the second tab's logout no longer appeared as a
timeout on Drive. Back to Bravo and Forward to Alpha each showed pairing
with HTTP 401 and no camera or Arm control. Chromium performed a document
navigation in both directions with `pageshow.persisted: false`. This
exercises history navigation without a back/forward cache restoration.
The independent Bravo camera advanced in the same session. A new pairing
from the old Alpha route opened the Fleet picker. After explicit selection
and Arm, Alpha moved 1.67 cm and a new Stop raised the same SDK's stop
counter to two.

The same rebuilt app bundle passed natural session expiry in
`runs/acceptance-fleet-bbab32fe81b1/`. The host denied the old session
24.06 s after submission and refused its camera request with HTTP 401.
Both tabs showed the revised message. Re-pairing reclaimed one expired
selection, kept the independent Bravo selection and rejected the old
session again. `runs/acceptance-matrix-w6dx2icg/teardown-inventory.json`
records both rebuilt runs and the baseline with no owned Docker resources,
management sockets or test listeners remaining.

## Independent operator sessions

The [two-operator charter](../tests/acceptance/fleet/operator/sessions/independent-operators.md)
used separate Chromium processes on one Fleet origin with three live
Gazebo/SDK targets. In `runs/acceptance-fleet-jDvCOkAS/independent-operators.json`,
operator A moved Alpha and received its zero acknowledgement. After B
armed Alpha and moved it 2.21 cm forward, A selected Bravo. The backend
issued a new handoff zero, and B's Alpha state changed from moving to
disarmed with reason `fleet_handoff`.

The fleet now scopes routine WebSocket stops to the driving connection.
An accepted Arm keeps its own stop receipt. A handoff can use that exact
receipt if a different operator has since armed the previous robot. The
active lease still requires a verified stop when its own operator switches.
The visible global STOP uses the independent robot-scoped emergency path.

The hosted retest in `runs/acceptance-fleet-jknNugmh/` recorded B advancing
Alpha 2.97 cm with the original SDK before A opened Source then chose Bravo.
A's handoff reused the confirmed zero from A's earlier Arm. B remained
armed on Alpha with a 15 cm/s command. Both browsers then completed 16
independent selections across the three running cameras. Each painted
frame matched its selected robot and reload restored each selection.
The retest also observed A's explicit global STOP disarming B on Alpha with
a new zero acknowledgement. Signing A out returned HTTP 401 on A's
scoped API while B remained paired with an advancing Charlie camera. The
run removed its containers, network and app image tag.

The concurrent Drive extension in `runs/acceptance-fleet-8dc9da9c1b31/`
paired two separate Chromium processes. Bravo and Alpha accepted held
Forward inputs at 15 cm/s at the same time. The original SDK counters
advanced and the measured forward displacement was 2.50 cm for Bravo and
9.27 cm for Alpha at their respective first qualifying samples. After
Bravo's explicit Stop received a new zero acknowledgement, Alpha advanced
another 1.04 cm with its existing SDK stop count. Alpha then received its
own zero acknowledgement. Charlie advanced from camera sequence 270 to
279 in one stream with its SDK movement count unchanged. The same run
completed scoped global Stop, sign-out and independent camera observation.
The run qualifies command isolation across simulated robots.

The ordinary Fleet scenarios were also repeated after the authority change.
`runs/acceptance-fleet-CnsmIaq4/` completed operator handoff, scoped Replay
and routine Admin lifecycle. In the subsequent SDK-only case, the launcher
pressed Forward directly after clicking Arm. The retained command trace
shows only idle zero commands after that Arm, with no held-input intent.
The existing workflow requires waiting for Forward to become enabled. The
browser runner now observes that transition before pressing it.

`runs/acceptance-fleet-1cl7WcDC/` then completed the full Fleet sequence.
The SDK-only case observed 3.46 cm of forward Gazebo movement after
recovery, followed by an acknowledged stop. The later budget case refused
an over-capacity Start and accepted a new Start after Charlie released its
reservation. The run contains the intermediate UI, operation receipts,
scoped camera observations and actual container cleanup.

The December 5 repeat `runs/acceptance-fleet-88105c4f888b/` passed with
the deadline-aware host loop. The two Chromium sessions completed 16
independent selections and restored their selections after reload. During
concurrent Drive, Alpha continued moving after Bravo's Stop acknowledgement
and advanced 1.00 cm in the recorded comparison. Alpha then received its
own zero acknowledgement. An explicit emergency STOP could still disarm
the other operator on the selected robot. Signing A out left B paired and
viewing Charlie. The deployment receipt verified the browser report and
teardown. This case exercises authority isolation across simulated robots.

## Landscape workspace walk

The [landscape charter](../tests/acceptance/fleet/operator/layout/landscape.md) opens the
actual Scout build in touch-enabled Chromium at 900 × 420 and 667 × 375.
Alpha uses the original vendor SDK and Gazebo RGB. The browser captures
a source JPEG, opens it in Replay and traverses the available workspaces.
This profile does not enable learned comparison, tracking or waypoint
inference. The walk verifies their visible unavailable states.

### Operator feedback without covering actions

The [Object comparison follow-up](../tests/acceptance/tracking/source-clock.md#compare-objects-immediately-after-the-same-source-recovers)
recorded a persistent library confirmation intercepting a touch at the
center of Analyze at 900 × 420. The notice now sits in the normal content
flow. Drive places it above the camera, with its command rail in a separate
column. The browser retry hit its actual endpoint with the notice still
visible. The compact and portrait checks retained Stop and allowed keyboard
dismissal.

In `runs/acceptance-fleet-a43e21697d74/`, the Library upload made the real
confirmation before the operator opened Drive. At 900 × 420 and
667 × 375, the full Arm button fit, the centers of Arm and Stop were
hit-testable, and the confirmation stayed in the camera column. An
explicit Stop at 667 × 375 received a new zero acknowledgement.

The full landscape route passed 44 workspace/viewport combinations on
each engine in `runs/acceptance-fleet-a11ec93368e0/` (Chromium) and
`runs/acceptance-fleet-f44fa11e8efb/` (Firefox). The initial Firefox run
exited before opening a browser because its pinned executable was absent.
That run remains recorded under `runs/acceptance-fleet-ef3d230f0a92/`.
Installing the lockfile-matched Firefox allowed the full route to run.

### Capture feedback and delayed acknowledgement

The [live Capture charter](../tests/acceptance/fleet/evidence/capture-feedback.md)
uses Scout's normal Capture action on the Fleet Gazebo camera. In
`runs/acceptance-fleet-ceb7662618cf/`, the live image occupied the same
339 × 254 px in Drive before and after Capture, but the confirmation
intercepted 20 of the 100 sampled points. A second capture committed
while the browser response was held. Delivering that response dismissed
Settings even though the operator had already closed the original dialog.

Scout now shows the saved state on the existing Camera tools button.
The same dialog exposes Memory, registration and dismissal actions.
The console owns one pending capture acknowledgement shared between the
dialog and Observe. Only the dialog instance that issued the action
can close itself on success. The request expires after five seconds.
An expired acknowledgement directs the operator to Replay because the
host may already have written the capture. No automatic retry is sent.

The first repair run in `runs/acceptance-fleet-a84bedb9d86b/` restored
all 100 camera hit targets and retained focus in Settings. Its readback
test still timed out waiting for a second browser network event after
Replay had rendered the cached JPEG. The revised test checks the exact
decoded image URL in each workspace and independently hashes the
immutable JPEG at that URL in the browser.

The hosted repeat in `runs/acceptance-fleet-b5b381b0aef9/` passed. The
frame stayed at 339 × 254 px with zero sampled points blocked. Camera
tools had a 44 × 44 px hit target. Settings retained focus after the late
acknowledgement, and Memory and Replay both displayed the exact scoped
JPEG with the same SHA-256 as the recording store. Drive remained
disarmed. A separate committed capture reached the browser's
confirmation deadline after 5.20 seconds measured from the touch action.
Reopening Camera tools before that deadline kept Capture disabled.
Replay reopened that committed JPEG and the browser sent one capture
request. The runner removed its Docker resources and listeners.

The first wider Chromium walk in `runs/acceptance-fleet-7aebb348ac17/`
found two clipped labels at 900 × 420 after capture. The saved label
added width to the header, leaving 73 px for the 88 px
**Compare objects** text and 67 px for the 75 px **Station search**
text. The corrected button retains its size and uses a saved-image
icon, tooltip and accessible status.

The final Chromium build passed both journeys. The landscape walk in
`runs/acceptance-fleet-08a9d3cacddf/` completed 44 workspace and viewport
combinations across four sizes with zero findings. The Capture repeat in
`runs/acceptance-fleet-f9b39c14f520/` preserved the same camera geometry,
Settings focus and matching JPEG hashes. It again sent only one request
while Replay recovered the capture with the timed-out acknowledgement.

The [session-boundary repeat](../tests/acceptance/compose/operator/session-boundary.md)
in `runs/acceptance-compose-9297b8998218/` reopened the capture from
Camera tools, signed out through a separate tab and paired again in the
same document. Settings and the transient capture indicator cleared.
The persisted Replay JPEG retained its original hash and Drive stayed
disarmed.

### Original landscape baseline and repair

The before run in `runs/acceptance-fleet-vCG2YprK/` completed the route at
both sizes and recorded 14 layout failures. Seven views at each viewport
placed some or all of the global Stop button outside the viewport. At
667 × 375 the Station Search Stop box started at x = 743 px. The rendered
task panel was also clipped on its right edge. The Phone camera screenshot
at that width showed the earlier capture notice covering the Share action.

The console grid now explicitly bounds its workspace column. Context tabs
shrink within their own horizontal scroll area so the global action group
fits. The capture notice stays in the camera workspaces. The stored
capture remains available in Replay when moving to another tool.

The first repair run in `runs/acceptance-fleet-TM2sRME3/` completed
11 views at each size. Every Stop control fit, including on Station Search
where tapping it produced an actual host zero ACK at both sizes. A
follow-up run, `runs/acceptance-fleet-UZ8eTuZV/`, kept a 667 px Missions
tab open while a second tab selected Bravo. Its retry remained clickable,
but the stacked status pushed the selected robot picker above the
viewport and over the task tabs. The before screenshot is
`667-old-mission-tab.png` in that run.

The Fleet status and retry now open below their picker without changing
the command bar's height. The narrow landscape check measures the
picker, notice, retry and Stop in the actual two-tab state.

The final run, `runs/acceptance-fleet-QdLzGwq1/`, completed all 22 viewport
and workspace combinations with no layout findings. At 667 × 375, Stop
occupied x = 585–661 px and the Drive image preserved a 318 × 239 px
contained view of the 4:3 source. The old Missions tab retained its
picker, message, retry and Stop. Tapping **Select this robot** there
restored a disarmed view of Alpha. The host also acknowledged Stop
from Station Search at both sizes.

Source opened by keyboard and returned focus after Escape. Phone camera
left Share reachable, and Replay opened the actual captured JPEG with its
export action reachable through the detail pane. While a genuine JPEG
response was withheld on reopen, Drive kept Arm disabled. After delivery,
the original camera source painted and Arm became available with no extra
SDK movement. The run directory contains screenshots and the measured
rectangles. No disposable Compose resources or listeners remained.

The initial layout repair also passed 87 browser fixture tests and nine
scheduler tests. Seven focused browser fixtures passed again after the
Fleet notice refinement. The fixture tests supplement the hosted result.
Installed Android, camera permission on a physical phone and physical
movement remain unverified by this walk.

### Discoverable Fleet tools in narrow landscape

The `667-old-mission-tab.png` and `900-phone-camera.png` images in
`runs/acceptance-fleet-5e93b52c923a/` show clipped labels in the top bar.
The original Firefox walk passed because Playwright scrolled the clipped
buttons into view when it selected them. The strengthened charter inspected
layout before scrolling. `runs/acceptance-fleet-5a1183dd89a0/` retained six
failures across Observe, Missions and Memory at the two landscape widths.

The browser shell now uses one workspace navigation component and selects
its presentation according to the measured CSS container width. The compact
presentation uses the same styled native select as other Scout controls.
It lists the same tools and leaves the main camera and Stop in place. The
wide presentation retains the full text tab row when there is room. An
intermediate fixed breakpoint left tools clipped at 1024 × 576. The same
run observed the global Stop shrinking from 44 px to 43.12 px under the
generic active button transform. The global Stop now keeps its original
hit area while pressed.

The final layout runs hosted the built Scout and Admin images with three
Gazebo/original Hiwonder SDK pairs. Chromium 156 in
`runs/acceptance-fleet-99fd8a5259a4/` and Firefox 157 in
`runs/acceptance-fleet-e55f7afcf1d1/` each completed 11 views at four
landscape sizes with no layout findings. At 667 × 375, the compact control
showed the complete current label and all options. At 1280 × 720, every
text tab in the wide row was hit-testable. In the 900 × 420 run the pressed
global Stop remained 44 px high and received a fresh zero acknowledgement.
Both engines reopened the captured Alpha JPEG in Replay and kept Arm
disabled while a genuine live JPEG was held on reload. The resumed live
view belonged to Alpha and remained disarmed.

These repeats selected Alpha's optional 20 ms CPU quota period. A separate
default-period Firefox attempt in `runs/acceptance-fleet-577ea6f8d16a/`
showed a simulator controller timeout and disabled Arm before the walk.
That attempt remains failed. The browser checks exercise the hosted Linux
build with touch enabled at the named viewports. Installed Android and
physical PuppyPi control have separate acceptance gates.

The same source build passed the Checklists, Library and recorded Room
journeys in `runs/acceptance-matrix-72w97h_p/matrix.json`. Those separate
deployments exercised a delayed camera frame on checklist capture, delayed
rename and history reads in Library, and a delayed Room query after opening
another saved answer. The stored images and reports survived robot switches.

The wider synthetic-browser suite later timed out before opening Checklists
and Waypoints at narrow landscape widths. The captured accessibility tree
showed the named destination in the native **Mission tools** selector.
All seven failures looked for wide-layout buttons. The two fixture files
now use the existing shared workspace selector helper, with their form,
diagnostic, viewport and image-size observations intact. All eleven cases
in those files passed the focused repeat. The full rerun passed 87 browser
fixtures and nine scheduler tests. The original traces and both repeat
logs are in `runs/acceptance-matrix-cbpcyctn/local-checks/`. These synthetic
checks supplement the hosted layout evidence above.

The separate missing-key Mind Palace scenario in
`runs/acceptance-matrix-i_cu5q_n/matrix.json` exposed the worker startup fault
without a provider call. The post-run inventory for all 18 deployments in
this test series found zero owned containers, networks, image tags,
management sockets and listening ports.
