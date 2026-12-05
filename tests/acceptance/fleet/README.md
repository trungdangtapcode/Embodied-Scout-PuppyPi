# Fleet operator browser charter

Start three actual Gazebo and original Hiwonder SDK pairs on the same private
Compose network. Record the resulting container identities and the Scout
operator port. Use a clean Chromium context and the same origin throughout.

1. Pair once. Confirm three connected targets on the selector. Select Alpha,
   verify its displayed camera source and capture a frame.
2. Open a second Alpha tab while stopped. Return to the first tab, arm Alpha
   and hold Forward. Select Bravo while the button is still held. Record the
   current pose and command of each robot, acknowledgement returned by the
   switch, first Bravo image and the two tabs' authority state. Bravo stays
   disarmed until explicit Arm.
3. Try to reuse the old Alpha arm challenge on its surviving socket, then
   send it to Bravo. It must not authorize motion on either target. Request
   Alpha's capture on Bravo. It must not resolve to any image.
4. Select Charlie and observe its independent camera. Return to Alpha and
   reopen the original capture, with the same JPEG bytes and source identity.
5. While a fleet robot is selected and moving, interrupt only its simulator
   relay and select another robot. Record the stop failure, whether the
   destination still shows video, and whether a fresh Arm is rejected until
   the prior target is restored and its zero is acknowledged.

Record first divergence and expected consequences before repairing. Keep pose
measurements from Gazebo, not from browser feedback alone. Separate discovery,
read-only recovery, adapter acknowledgement and motion measurements. This
charter qualifies simulation only. Fleet Admin, hardware and model profiles
have independent acceptance gates.

## Find a journey

| Area | Directory | Journeys |
| --- | --- | --- |
| Admin | [admin/](admin/) | Simulator lifecycle, SDK loss, supervisor recovery and module ordering |
| Drive | [operator/drive/](operator/drive/) | Directions, prolonged monitoring, lease loss, [STOP during command preparation](operator/drive/drive-dispatch.md), obstacles and motion readings |
| Robot selection | [operator/selection/](operator/selection/) | Fleet handoff and competing selections |
| Operator sessions | [operator/sessions/](operator/sessions/) | Expiry, logout and independent operators |
| Recovery | [operator/recovery/](operator/recovery/) | SDK timeout, [simulator clock fault](operator/recovery/simulator-clock.md), and Scout restart or process loss |
| Landscape | [operator/layout/](operator/layout/) | Workspace navigation and camera/control bounds |
| Evidence | [evidence/](evidence/) | Capture, replay, archives, Library, checklists, Room, Mind Palace and external camera |
| Perception | [perception/](perception/) | SAM registration, tracking, camera restart and concurrent workloads |
| Physical fleet | [physical/](physical/) | Mixed fleet, commissioning and relay transport |
| Browser support | [support/](support/) | Shared Playwright setup, response controls and measured-motion helpers |

`scenarios.sh` maps the public case names to runtime profiles and journey
entry points. The root launcher owns the Compose lifecycle. Each journey
owns its browser actions, observations and local probes.

The Fleet launcher writes its active project and ordered Compose layers to
`scout-compose-args.json`. Browser journeys use those arguments for
credential reads and Scout service restart or inspection so a recovery
uses the layers that are actually deployed.

`simulators.sh` reads the validated Gazebo entries and records their IDs
and aliases in `simulators.tsv`. The same target mapping drives initial
Compose startup, inspection and teardown. The
[mixed alias journey](physical/mixed-relay-alias.md) verifies a live
camera and Admin recovery when the alias differs from the robot ID.

The case catalog also declares each journey's required report files.
The matrix checks the deployment fingerprint, the case's browser reports,
and separate run and teardown receipts before reporting PASS. It retains
the byte count and SHA-256 for the accepted reports. A missing or invalid
file fails that case. An unconfirmed teardown stops subsequent deployments
on the shared test ports. Use the
[hosted report-loss charter](../../lifecycle/README.md#fleet-matrix-evidence-loss)
to verify those rules using real browser runs.

The current-build Mixed Fleet repeat in
`runs/acceptance-matrix-wy7mmo8x/` passed the offline Pi and live
Gazebo branches. The separately paired Admin stopped and restarted the
simulator while Scout stayed on an offline Pi. Scout later observed a
fresh simulator session and remained disarmed. The repeat in
`runs/acceptance-matrix-ilqz0ar6/` passed recoverable and latched SDK
timeouts and supervisor loss during Stop, with browser evidence and
separate successful teardown receipts for both cases.

The hosted repeat in `runs/acceptance-matrix-8q79oy7r/` passed competing
two-tab selection, operator session expiry, an SDK startup failure and
a Gazebo startup failure. The repeat in
`runs/acceptance-matrix-oh7bf3re/` passed archive isolation and module
ordering with the archive deletion guard deployed. The
`runs/acceptance-coverage-3z34wjIu/` inventory verifies the browser
reports and cleanup for these deployments and the accompanying
single-robot Telemetry cases.

The Library and Room historical-query cases passed in
`runs/acceptance-matrix-r6uqj4if/`. The initial Phone Observer failure
in that matrix was a stale test locator after the application switched
to its compact picker. The updated browser journey passed the real
session-start timeout, byte preservation, viewer recovery and robot
switch in `runs/acceptance-matrix-3l_rwabr/`.

The [tracking source restart](perception/tracking.md#camera-source-restart-during-mask-review)
and [concurrent workload](perception/workload-isolation.md) cases passed in
`runs/acceptance-matrix-7rr7kust/`. That matrix also preserved a combined
registration and Fleet failure. The original SAM registration
completed and the later handoff reached a controller timeout on Bravo.
The isolated repeat in `runs/acceptance-matrix-_jo0o5_a/` passed the
combined case, including registration, measured handoff and Admin
checks. Its paired obstacle case still failed before native contact.
The current results qualify their recorded software paths and leave
sustained tracking and physical motion to their independent gates.

### Operator layout migration

For the operator layout migration, preserve the case names, profiles,
Compose topology, fixtures, assertions and evidence filenames. Compare
the launcher catalog before and after the move. Run the normal Fleet
handoff and Admin lifecycle journey, the wall and cube contact journey,
the shared-session sign-out journey, the landscape workspace walk and
the Scout restart journey from the relocated entry points. Check the actual
reports for the handoff, service state, contact, stopping, re-pairing
and workspace transitions.
Verify that each run releases its own containers, network and listeners.

The initial relocation run, `runs/acceptance-matrix-awifxq9v/`, passed
Fleet handoff and Admin, shared-session sign-out, and Scout restart.
Fleet observed 4.97 cm of Alpha travel before its acknowledged handoff
zero. Admin exercised Stop/Start, Telemetry restart and SDK loss. Scout
restart restored the pre-restart recording and its original frame bytes.

Two initial cases failed. The obstacle run
`runs/acceptance-fleet-fb62f561da74/` observed an original SDK timeout
and locked Arm before it could command the first approach. The landscape
run `runs/acceptance-fleet-ee4f804ecd7a/` measured a 900 × 420 Memory
image with zero natural dimensions after a separate read had found a
decoded image. The screenshot captured a Gazebo image in the same view.
The sampler now obtains bounds and decoded dimensions in one browser
evaluation, retaining the undecoded sample count and the same layout
assertions. Obstacle failures now also persist the actual SDK timeout
phase and controller context when the host supplies them.

The Chromium repeat `runs/acceptance-matrix-ystap0cn/` and Firefox
repeat `runs/acceptance-matrix-gyothvfu/` each completed four sizes and
44 workspace checks. In Chromium one 1024-wide image needed another
decoded sample. Both engines kept Arm locked in the delayed JPEG case
until real camera pixels arrived.

The separate 20 ms obstacle repeat `runs/acceptance-matrix-rz6qmpda/`
used the same eight-CPU Alpha quota, SDK deadlines and user workflow.
Docker reported a 20,000 µs period and a 160,000 µs quota. The observer
recorded 28 wall and 21 cube contact messages at 16 cm/s. The measured
body origin stayed inside both approach bounds and each trial recorded
a fresh zero acknowledgement. The initial standard-period timeout
remains a recorded failure. One successful cycle setting does not
establish the cause of the earlier deadline miss.

The final Docker and listener inventory for all eight deployments is
in `runs/fleet-operator-layout-XOapTHIl/cleanup-verification.json`.
All test containers, networks, image tags and listeners were released.

### Launcher teardown

For an interruption check, stop an isolated running launcher with SIGINT
and wait for its teardown to start. Send a second interrupt during that
teardown. The first interrupt determines the exit status. The owned
containers, networks, image tags and published listeners must still be
released. Check the run's teardown log alongside the Docker inventory.

Run both browser charters from the workspace after preparing the vendor
SDK and web build dependencies.

```bash
SCOUT_OPERATOR_PORT=18581 SCOUT_ADMIN_PORT=18584 bash tests/acceptance/fleet/run.sh
```

The launcher uses a unique Compose prefix and preserves its screenshots,
observations, image IDs and logs under the printed run directory. See the
[Fleet Admin charter](admin/admin.md) for service lifecycle coverage.
The public launcher holds a lifetime pipe. Its separate owner interrupts
the test worker and waits for its existing Compose teardown after that pipe
closes. The owner records its terminal result in `owner-exit.json`.
See the [Fleet interruption tests](../../lifecycle/README.md#fleet-launcher-killed-without-an-exit-trap).

Use `sdk-loss` to run the SDK-only Admin variation. Set
`SCOUT_BUILD_GAZEBO_RUNTIME=1` to build and verify a dedicated runtime tag
from the current source. The runner removes only that test tag on exit.

Use `supervisor-loss` to interrupt the host supervisor during a real Compose
Start. The test records the accepted operation ID, the competing action
response, and the explicit recovery on the same Admin and Scout consoles.
Use `supervisor-stop-loss` for the [interrupted Stop charter](admin/admin.md#supervisor-loss-after-the-sdk-acknowledges-stop).

Use `admin-journal-failure` for the [operation journal write failure charter](admin/journal-failure.md).
It verifies the Admin diagnostic, live peer cameras and explicit restart after
restoring the original journal.

Use `paused-simulator` for the [paused capacity charter](admin/paused-simulator.md).
It checks the reservation against actual Docker states and verifies Stop and
Start behavior while a simulator pair is paused.

Use `admin-ordering` for the [Admin response ordering charter](admin/admin-ordering.md).
It delays actual inventory and action responses during real Compose
operations and reloads Admin during a pending Start.

Use `module-ordering` for the [module ordering charter](admin/module-ordering.md).
Two Admin sessions operate separate Telemetry archives, switch robot
scope while a read is pending, and recover after Scout goes down.

Use `replay` for the [recording and export charter](evidence/replay.md). It induces
real writer contention in the test's Alpha database and delays the delivery
of a real Alpha Replay response across a switch to Bravo.

Use `capture-feedback` for the [live Capture charter](evidence/capture-feedback.md).
It measures camera hit coverage after a capture, changes dialogs while a
real response is pending, and compares stored JPEG bytes in Memory and Replay.

Use `drive-loss` for the [motion authority and browser-loss charter](operator/drive/drive-loss.md).
Use `drive-latency` for [held Drive and recovery under delayed control messages](operator/drive/drive-latency.md).
Use `drive-after-monitoring` for [opening Drive after a minute on Observe](operator/drive/drive-after-monitoring.md).
Use `drive-directions` for the [Reverse, turns and touch joystick charter](operator/drive/drive-directions.md).
Use `drive-obstacles` for the [native wall and cube contact charter](operator/drive/drive-obstacles.md).
This journey samples the selected obstacles' native contact records inside
Gazebo. The [paired source diagnostic](operator/drive/drive-obstacles.md#sample-the-native-contact-manager-in-the-simulator)
exercises record equivalence with the global observer.
Use `sdk-timeout-recovery` for the [same-session SDK recovery charter](operator/recovery/sdk-timeout-recovery.md).
Use `selection-race` for the [competing selection charter](operator/selection/selection-race.md).
Use `scout-restart` for [stopping and restarting the Operator service during Drive and recording](operator/recovery/scout-restart.md).
The `scout-crash` variant kills the container and verifies interrupted-recording recovery.
Use `independent-operators` for the [two-operator charter](operator/sessions/independent-operators.md).
It pairs separate Chromium processes, observes measured movement and
exercises routine navigation and the explicit global STOP on the same target.
Use `session-expiry` for the [operator session charter](operator/sessions/session-expiry.md).
The runner sets a 24-second operator session in the disposable Scout
container and waits for actual expiration.
Use `sign-out` for the [shared-session logout charter](operator/sessions/sign-out.md).
It exercises a second tab, real Drive motion and browser Back and Forward.
Use `landscape` for the [landscape workspace charter](operator/layout/landscape.md).
It measures live image layout and control hit targets at 667 × 375, 900 × 420,
1024 × 576 and 1280 × 720 on the normal hosted operator UI.
Use `landscape-firefox` to run the same charter on Firefox. Install the
browser matched to the lockfile with `npm --prefix web exec -- playwright install firefox`.
Both cases report the browser engine and version in `landscape-results.json`.

Run the [camera registration charter](perception/registration.md) with the same topology
and the already prepared original SAM 2.1 tiny CPU environment:

```bash
SCOUT_OPERATOR_PORT=18581 SCOUT_ADMIN_PORT=18584 bash tests/acceptance/fleet/run.sh registration
```

Use `registration-and-fleet` to run registration, operator and Admin
consecutively on one deployment. The older `all` argument is a compatibility
alias for this combination.

The runner starts the optional registration supervisor and keeps the camera
and Admin on the two existing ports. The final case kills only the test's
registration supervisor and checks that its worker and child exit. The runner
removes its own containers, network, management sockets and app image tag.

Run the [interactive tracking charter](perception/tracking.md) with the original
SAM/Cutie environment and checkpoints already prepared. This mode uses the
Fleet tracking overlay, the opt-in Gazebo profiles and the same model
supervisor. Its cross-feature test checks the shared CPU slot.

```bash
SCOUT_OPERATOR_PORT=18911 SCOUT_ADMIN_PORT=18914 bash tests/acceptance/fleet/run.sh tracking
```

Use `tracking-source-restart` for [camera loss during approval](perception/tracking.md#camera-source-restart-during-mask-review).
It uses the same Compose layers and original model assets and stops and
restarts one simulator through Admin.

Use `workload-isolation` for the [concurrent workload charter](perception/workload-isolation.md)
with Alpha Drive, Bravo SAM/Cutie and Charlie Telemetry recording. Use the
same prepared CPU model environment and test ports as for `tracking`.

Use `archive-isolation` for the [Telemetry quota and recovery charter](evidence/archive-isolation.md).
It runs three actual Gazebo cameras and exercises the recording controls in
Admin using independent 1 MiB archives.

Use `checklists` for the [recorded evidence and report export charter](evidence/checklists.md).
It covers an operator-uploaded Gazebo reference, successive assessments,
report ZIP contents, robot switching and a delayed camera image.

Use `library` for the [object history and archive charter](evidence/library.md).
It delays a real rename acknowledgement during an object switch,
interrupts a history response, and verifies archived evidence and reports.

Use `room-queries` for the [recorded Room query charter](evidence/room-queries.md).
It changes the draft and saved-answer selection while a real response
is pending, checks interval limits, and verifies the downloaded answer.

Use `memory`, `memory-missing-key` and `memory-interruption` for the
[Mind Palace lifecycle charter](evidence/memory.md). These runs use the original
host worker, the existing two Fleet ports, isolated evidence, and a
budget guard before provider transmission.

Use `memory-overview` for the [Mind Palace status charter](evidence/memory-overview.md).
It exercises a queued saved capture, delayed overview delivery after
cancellation, and timeout recovery with the worker stopped.

Use `memory-capture-source` for the [saved image recovery charter](evidence/memory-capture-source.md).
It exercises an unavailable archived source before preview and after decode,
recovery of the exact JPEG, and durable submission with the worker stopped.

## Run the Fleet browser matrix

Use `fleet-cold-start` for the [documented startup order](admin/cold-start.md)
with every simulator initially offline. The case tests dashboard startup,
Drive, camera evidence across a restart, and dashboard shutdown.

Inspect the cases and their runtime profiles before starting. Running the
matrix with no arguments selects the entire catalog. Start with unused
loopback ports and allow one complete deployment per case.

```bash
bash tests/acceptance/fleet/run.sh --list
SCOUT_OPERATOR_PORT=18661 SCOUT_ADMIN_PORT=18662 \
  python3 tests/acceptance/fleet/matrix.py
```

To repeat particular charters, pass their names in execution order. Each
case uses a new Compose deployment, robot store and browser context. The
runner attempts later cases after an earlier launcher failure. CPU model
profiles use the prepared original implementations. Matrix runs from
the same checkout wait for one shared test slot before starting model
cases, so their workers can exercise the product's own exclusive CPU
slot without competing with another matrix. The two memory cases
that require provider credentials are marked `BLOCKED` if the key is
absent. The existing ledger guards apply before provider transmission.

The printed matrix directory contains a report and the launch log for each
attempt. `matrix.json` records `PASS`, `FAIL`, `BLOCKED`, `INTERRUPTED` or
`UNRUN` for each catalogued case, with paths to the separate deployment
artifacts. The exit code is nonzero after a selected case fails, is blocked,
or is interrupted. A pass qualifies the selected Fleet browser scenarios.
Installed Android, live hardware, calibrated search and model quality gates
keep their separate acceptance evidence.

To check interruption, start the matrix with `session-expiry` followed by
`library`. While the first browser journey is running against the real
Fleet deployment, interrupt the matrix. Check that the current case is
reported as `INTERRUPTED`, the next case stays `UNRUN`, and the first
launcher has collected logs and removed its own containers, network and
both loopback listeners before the matrix returns.

Repeat the same interruption and send a second stop signal while Compose
is removing containers. Verify that the matrix still waits for the owned
resources to be removed and that Library never starts.

To check failure progression, occupy the test operator port with one owned
loopback listener. Run `memory library checklists` without a provider key.
The memory worker case should be blocked before startup, and Library should
fail with a real Compose port-bind error. Release the listener after that
failure. Checklists should still start, run in Chromium and produce its own
evidence. The matrix should return nonzero and preserve all three outcomes.
