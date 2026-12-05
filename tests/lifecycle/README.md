# Lifecycle integration tests

Run these opt-in suites from the repository root. They execute real Docker
operations on the local Linux host. Both suites create their own resources and
write per-run JSON and logs under `runs/lifecycle-*`. They do not run as part of
`pytest`.

## Docker Compose

Use Docker Compose v2 and the local `python:3.13-alpine` and `alpine:3.20`
images. The suite reuses cached images. Load or pull those images before the run
if the host lacks them.

```bash
python tests/lifecycle/compose_probe.py
```

The suite uses a small HTTP server and an optional worker, each bounded by
CPU/RAM limits. It exercises:

- Ten full stop/start cycles with an HTTP check, a new container ID, preserved
  data and verified container/network cleanup.
- Five targeted worker start/stop/remove cycles with the core service still
  answering HTTP under the same container ID.
- Concurrent startup in two Compose projects with separate ports and data.
- A port collision and an unhealthy dependency, including residual resources,
  cleanup and a successful retry.
- A killed container followed by a successful start and data read.

The suite removes its temporary test volumes at the end. During ordinary
teardowns it checks that the volumes retain their contents.

## Scout and Gazebo browser E2E

Use the project's prepared Gazebo runtime and SDK. The [Scout host guide](../../docs/76-module-dashboard.md)
describes the launcher. On a new checkout, run `make app-setup`,
`make gazebo-setup` and `make vendor-sdk-setup`, and install Playwright
Chromium with `npm --prefix web exec -- playwright install chromium`.
The suite builds client and admin bundles into its own run directory.

```bash
UV_PROJECT_ENVIRONMENT=.venv-dev uv run --locked --extra dev --extra app \
  python tests/lifecycle/scout_probe.py
```

Ports `18181`, `18183` and `18184` must be free. The duplicate-store case
also uses `18191`, `18193` and `18194`. The simulator uses a separate test
store and CPU rendering. The production console, physical robot, tunnel and
AI workers are outside this test.

| Scenario | What the test verifies |
| --- | --- |
| Restart three times with SIGINT | New Gazebo camera source, fresh pose, zero and disarmed Drive readiness, live admin status and removal of owned containers and listeners. |
| Browser capture and post-restart Replay | Pair in Chromium, capture through Camera tools, reopen the image in Replay after restart and verify its bytes through the API. |
| Browser Drive after restart | Arm, wait for Forward to become enabled, hold and release, check measured Gazebo pose, press STOP and verify the zero acknowledgement. |
| SDK loss | Kill the run's SDK container, verify Drive becomes unavailable while new camera frames still arrive, and verify recovery after a fresh launch. |
| Occupied admin port | Verify startup fails with an explicit bind error and cleans the partial session. |
| SIGTERM | Verify an ordinary supervisor stop releases both owned containers and test listeners. |
| Same store in a second launcher | Verify the second launch is refused and the first session stays ready. |
| SIGKILL on the launcher | Kill only the launcher after readiness and during SDK startup. Require the supervisor to release containers, listeners and the evidence-store lock within the 15-second test budget before any harness cleanup. |
| Switch A → B → A during use | Capture in the furnished room. Kill its launcher while the browser holds Forward and records. Check that controls lock, then capture, drive and replay in a diagnostic room with its own store. Restart the furnished room on the same ports, verify the completed recording and original capture, then drive and replay again. |

Read `compose-results.json` or `scout-results.json` for scenario outcomes.
The Scout suite also stores browser screenshots and scoped logs. Treat launcher
logs as private because the launcher prints the run's temporary pairing code.
The process exits nonzero if a scenario fails. If an external SIGKILL terminates
the test runner itself, it cannot perform cleanup. Use its run artifacts to
identify the exact test resources before removing anything.

Use `--sdk-loss-only` to run the browser capture and SDK-loss/restart
scenarios. That case also verifies the crashed guest leaves a socket at
the moment of failure and that the normal launcher teardown removes it.

### Native tracking launcher loss

Use the actual CPU tracking launcher and a target inspected in the furnished
Gazebo room. Keep Drive disarmed. In the live case, wait for an original
Cutie observation after the SAM approval. Record the source and mask digests
from the disposable store before killing only the public launcher. In the
startup case, kill the public launcher once the dedicated worker starts and
before the first tracking result. Both cases require the test's worker,
host, Gazebo and SDK containers, image tag, and listener ports to be released
within the same 15-second lifecycle budget. The live case must preserve the
original stored frame and mask. Rescue any resources left by a failed test
only after recording the original outcome.

```bash
python3 tests/lifecycle/tracking_launcher_loss.py live
python3 tests/lifecycle/tracking_launcher_loss.py startup
```

These fault cases qualify launcher ownership and evidence retention. The
300-second throughput and source-gap requirements remain in the separate
[tracking charter](../acceptance/tracking/README.md).

The unowned launcher failed in `runs/lifecycle-tracking-launcher-ryd41hoo/`.
Fifteen seconds after SIGKILL, an actual tracking worker, both containers,
the image tag and both ports survived. The harness recorded those resources
before scoped rescue. With the shared owner, startup interruption released
the resources in 2.42 seconds in `runs/lifecycle-tracking-launcher-7zol6_5f/`.
Live interruption released them in 3.20 seconds in
`runs/lifecycle-tracking-launcher-em401tt3/`. The original published image
and mask matched their recorded digests and teardown needed no rescue.

The ordinary duration journey in `runs/acceptance-tracking-93354ccf661c/`
returned FAIL after a source gap, with 2.21 original results/s over 3.17 s
of live evidence. Its teardown separately returned zero. The lifecycle
fix leaves the original tracking acceptance profile and model unchanged.

The single-robot Compose launcher-loss run
`runs/lifecycle-compose-launcher-uy4ku8is/` and Fleet matrix interruption run
`runs/lifecycle-fleet-owner-zit0_yr0/` both passed through the renamed owner.
The next Fleet Checklist journey passed after the interrupted case released
its resources.

### Calibrated Search and Vision launcher loss

Use the existing browser charters with a completed frozen Search case.
Pair Scout and Admin and observe an actual original CPU model job. Wait for
the first recorded frame inference while the job is still running. Kill
only the public launcher. Require both HTTP listeners and all processes
using the disposable store to exit within 15 seconds. Read the job from
SQLite after teardown and check its interrupted status, absent result and
preserved original inference record. Search must leave no automatic sighting.
Keep any resources rescued by the harness separate from automatic cleanup.

```bash
fixture="$PWD/runs/search-admin-lifecycle/current-qualification/cases/single-target-30404"
python3 tests/lifecycle/calibrated_launcher_loss.py search "$fixture"
python3 tests/lifecycle/calibrated_launcher_loss.py vision "$fixture"
```

The tests exercise the calibrated kinematic `search-sim` host. They use no
physical motion, Gazebo, GPU or paid calls. Both existing Admin charters
remain the entry points for successful journeys and restarts.

The old launchers left both ports and a model worker alive past the
15-second budget in `runs/lifecycle-search-launcher-oe7fehal/` and
`runs/lifecycle-vision-launcher-prx4nf1g/`. The isolated Search job was still
running. The isolated Vision job completed after the public launcher died.
The harness recorded both outcomes before scoped rescue. An earlier parallel
attempt hit the actual shared CPU model slot guard first. Run these charters
sequentially when they share a host.

The supervised repeats in `runs/lifecycle-search-launcher-j2j6mjur/` and
`runs/lifecycle-vision-launcher-mjsxp2jg/` released their resources in 1.95 s
and 1.50 s. Each original job became `interrupted` with no result. The
SHA-256 of the recorded frame inference remained unchanged. No automatic
sighting was added. Both teardown receipts report zero. The same launcher
owner also passed the single-robot Compose interruption probe in
`runs/lifecycle-compose-launcher-yytjn0_s/`.

The full Search Admin journey passed in `runs/acceptance-search-admin-c226879be4ea/`.
It recorded 25 camera frames with the same renderer pose after Stop, then
completed a new operator-started run with original inference. The full
Vision Admin journey and host-kill restart passed in
`runs/acceptance-vision-admin-50f0ef81dc51/`, including reopening the previous
result with its exact saved image. The extracted resource observer also
passed the native tracking startup interruption in
`runs/lifecycle-tracking-launcher-0w03_840/`. The final scoped inventory in
`runs/lifecycle-search-launcher-j2j6mjur/cleanup-verification.json` has no
remaining test processes or listeners.

The December 4 repeat in `runs/lifecycle-scout-12408cbe71/` passed all
10 Scout browser and launcher scenarios. The owned resources were released
in 1.71 s after killing the ready launcher and in 3.50 s after killing it
during SDK startup. In the switch during use, the prior recording closed
with reason `host_shutdown` and retained 11 samples. The first capture
remained readable after returning to the original simulator and store.
The final cleanup record lists no remaining owned containers or listeners.

## Fleet launcher interruption during teardown

```bash
python3 tests/lifecycle/fleet_interrupt.py
```

The test uses the actual hosted mixed Fleet and requires free ports 18661
and 18662. It sends SIGINT after startup, then SIGTERM as teardown begins.
The first interrupt must determine exit status 130. Docker inventory and
the port check must show that the launcher released all owned resources.

### Fleet launcher killed without an EXIT trap

Run the mixed Fleet twice and kill only the public launcher. The first case
waits for the SDK container during startup. The second waits for the
operator and Admin services and the recorded deployment fingerprint.

```bash
python3 tests/lifecycle/fleet_interrupt.py --sigkill startup
python3 tests/lifecycle/fleet_interrupt.py --sigkill ready
```

The harness first records the live resource inventory. After SIGKILL, it
gives the surviving deployment owner 15 seconds to finish cleanup. The
report keeps the launcher's signal exit and checks the exact project
containers, image tags, network, management sockets and both listeners
before any harness cleanup. On failure the harness removes only the
test-owned resources, and records that action separately from the result.
Keep evidence files and projects outside the test intact.

A separate matrix case checks that a killed public launcher cannot race
the next journey into the same ports. It waits until the mixed Fleet is
hosted, kills only that case's public launcher, verifies its detached
owner's receipt, and checks that the matrix reports the killed case as
failed while Checklists passes on a fresh deployment.

```bash
python3 tests/lifecycle/fleet_matrix_owner.py
```

The December 4 reproductions released all owned resources in 7.93 s
during SDK startup and 3.40 s after readiness. The matrix case retained
the first failure and passed the second browser journey. The
[Fleet acceptance record](../../docs/79-fleet-acceptance.md#fleet-public-launcher-sigkill)
links the baseline failure, teardown receipts and browser evidence.

### Fleet launcher loss after a live registration save

Run the real three-robot Fleet registration journey on the same reserved
operator and Admin ports. Start the managed CPU worker from Admin, select
and refine an object using original SAM on the Gazebo camera, save it and
open the saved Library item. At that point leave the worker and its native
child running. Capture the exact selected camera frame, reference ID,
source/mask/crop digests and scope-verified model process IDs.

```bash
python3 tests/lifecycle/fleet_interrupt.py --sigkill registration
```

Kill only the public launcher at the saved-reference checkpoint. Require
the owner to release the model processes, all eight service containers,
test image tags, private network, management sockets and both ports within
15 seconds. Read the committed lineage and original bytes from Bravo's
SQLite store after the teardown. Verify the reference is absent from Alpha.
Preserve the first resource observation before any harness rescue. This
case verifies one real save and shutdown across the optional worker stack.

The first run, `runs/lifecycle-fleet-interrupt-jgrimb_9/`, saved the real
SAM reference and stopped at the checkpoint because the harness expected
a PID in the Operator response. Operator publishes worker availability.
Admin inventory supplies the host PID. The corrected checkpoint reads both
and validates the named processes against the run's ownership marker. The
first run exited and cleaned up before the fault could be injected.

The next run, `runs/lifecycle-fleet-interrupt-jdzf0_ph/`, injected SIGKILL
after the registered reference appeared in the Library. The public launcher
exited from SIGKILL. The surviving owner released all eight containers and
four scoped model processes, along with the network, image tags, sockets
and both listeners, in 5.29 seconds. The post-stop Bravo store retained the
reference's exact original frame and all three digests. Alpha had no copy
of the reference. The harness performed no rescue. The ordinary mixed
Fleet ready interruption repeated successfully in 3.39 seconds in
`runs/lifecycle-fleet-interrupt-r2_pl5y8/`.

The first repeat with the reference detail open,
`runs/lifecycle-fleet-interrupt-hkxlq5oz/`, observed the saved image,
verified the source ID in its visible provenance and injected SIGKILL.
The owner reported successful teardown. The observer stopped recording
when reading a worker's `/proc` environment returned `EACCES` during
exit. It did not record a qualified cleanup time for that run. The
harness now verifies the environment marker before the signal, then uses
the same process file descriptor to observe exit and to scope any rescue.
[Linux PID file descriptors](https://man7.org/linux/man-pages/man2/pidfd_open.2.html)

The final repeat, `runs/lifecycle-fleet-interrupt-8crnu1e6/`, passed with
the reference detail open and its camera frame visible in provenance.
The original CPU SAM run saved Bravo frame 347. The owner released all
eight containers, both listeners, the private network, image tags,
management sockets and four tracked processes in 5.378 seconds without
rescue. SQLite retained Bravo's frame identity and all three matching
digests. Alpha's reference and blob queries were empty. The deployment
record confirms only Scout and Admin published loopback ports. All six
Gazebo and SDK containers remained private. The checkpoint screenshot is
`runs/acceptance-fleet-da73ea01c747/registration-saved-reference-open.png`.

### Reopen the saved reference on a fresh Fleet

Use the result of a qualified registration launcher-loss run as the input
to the Fleet Library journey. Copy its stopped test store into the new
deployment's own evidence directory. Keep the original artifact read-only
and use the same two reserved loopback ports after teardown. Start through
the normal three-robot Compose entry point.

```bash
SCOUT_OPERATOR_PORT=18661 SCOUT_ADMIN_PORT=18662 \
  SCOUT_LIBRARY_RECOVERY_REPORT="$PWD/runs/lifecycle-fleet-interrupt-8crnu1e6/result.json" \
  python3 tests/acceptance/fleet/matrix.py library
```

Pair to the fresh Operator service. Select Bravo and observe a newly
painted camera source with Drive disarmed. Open Library, the saved object
and its provenance. Require the old frame ID in the saved reference,
decoded crop pixels and the same three content digests served by Scout.
Select Alpha, require a fresh camera and the empty Library, and verify the
same blob URLs are unavailable under Alpha. Return to Bravo and reopen
the same saved reference in the same paired browser. Retain the source
and recovery reports, the rendered detail and the teardown receipt.

The hosted recovery in `runs/acceptance-fleet-ab54af9632ed/` passed all
three browser stages. Bravo painted live camera sequence 270 on a different
session from the saved frame 347. The detail displayed frame 347, decoded
its reference crop and served the exact three registration digests. Alpha
painted a distinct camera, had an empty Library and returned 404 for each
of the three blob requests. On returning to Bravo, live sequence 280 came
from the same restarted Bravo camera session and the same reference opened
again. Each selected runtime was disarmed. The reports, verified hashes of
the nine original SQLite files and the empty Docker and listener inventory
are retained in `runs/acceptance-matrix-a6ulqjqi/`.

The ordinary Library journey without the recovery input also passed six
browser stages in `runs/acceptance-fleet-81d42bb245c3/`, including upload,
rename, history and archive behavior. Its matrix reported a successful
teardown and released the same two ports.

## Single-robot Compose public launcher loss

Run `python3 tests/lifecycle/compose_launcher_loss.py ready` on free
loopback ports 18671 and 18672. It runs the ordinary 64 MiB archive
journey until Chromium has paired with Scout and Admin, shown live
Gazebo frames and read back an actual archived JPEG. Kill only the
public launcher. The owned Compose projects, image tags, bridge and
both listeners must disappear within 15 seconds without intervention
by the test harness. The archive and browser observations remain on disk.

Run the same command with `startup` to interrupt the launcher while
the actual SDK container is running before Scout has finished startup.
Preserve the live resource inventory and the SIGKILL exit in both runs.
If automatic cleanup fails, record the remaining resources before any
scoped rescue. Rescue does not count as acceptance.
## Single-robot matrix evidence loss

Run the [single-robot matrix charter](../acceptance/compose/matrix.md) with
the actual Replay deletion journey. The first mode withholds the saved
browser report and verifies that the next landscape journey still runs.
The second mode leaves an idle endpoint on the private test network so
teardown fails. The successor must stay UNRUN even though Replay completed.
The harness removes its endpoint and checks the remaining resources of the
two scoped deployments.

```bash
python3 tests/lifecycle/compose_matrix_evidence.py
python3 tests/lifecycle/compose_matrix_evidence.py --hold-network
```

## Fleet matrix evidence loss

Run `python3 tests/lifecycle/fleet_matrix_evidence.py` on free loopback
ports 18661 and 18662. The Fleet lifecycle harnesses reserve this pair
for the entire test, including startup before the listeners open.

Run the real Fleet shared-session sign-out journey, followed by the
checklist journey on the same test ports. Wait until the sign-out browser
has finished and its owning launcher begins Compose teardown. Retain the
original sign-out report in the lifecycle artifact directory so the matrix
cannot find it under the case's registered filename. Leave the real
deployment fingerprint, browser actions, logs and teardown intact.

The first case must report FAIL for the missing browser evidence, even
with a successful launcher exit. The next case may start once teardown
is confirmed and must publish its own checklist evidence. Record the
terminal owner receipts, cause, and Docker inventory. The run deliberately
loses an artifact from the case's delivery path and does not inject a
browser response, motion result or replacement result file.

Use `--hold-network` to keep a disposable container attached to the
same run's private Docker network after the browser journey completes.
Leave the browser report intact. The real network removal must fail and
the matrix must leave the checklist case UNRUN. Save the incomplete
teardown receipt and Docker inventory before removing the test fixture
and its remaining owned resources.

### Fingerprint from a different Fleet deployment

Run the same real Sign out and Checklists journeys with
`--fingerprint-from runs/acceptance-fleet-OTHER_RUN`. Once the genuine
Sign out report records movement, Stop and a successful return to Drive,
preserve this deployment's fingerprint and place the other run's original
fingerprint at its published path. Keep all browser reports and teardown
receipts from the real current runs. The first case must fail evidence
verification with a successful launcher exit and proven cleanup. The
second case must start on the released ports and pass with its own
fingerprint. Record both original hashes and the matrix's verdict.

The first comparison, `runs/lifecycle-fleet-evidence-t734blqg/`, recorded
the same SHA-256 from two genuinely separate deployments of the same
build. Its harness originally required different hashes, so it interrupted
the matrix after the first teardown. That assertion was removed. The
comparison uses the deployment label and preserves both original records
even if their build contents match.

The completed baseline `runs/lifecycle-fleet-evidence-_omkzu2j/` ran
genuine Sign out and Checklists successfully. After the harness placed a
different deployment's exact fingerprint at the Sign out path, the old
collector hashed it and still reported PASS. The original fingerprint and
both terminal receipts are retained.

Each launcher now records a schema version and its deployment ID alongside
the launcher, Python sources and built browser asset digests. The matrix
compares that ID to the deployment it observed at startup. A private
Docker Engine retains the inner Scout ID alongside the outer runner's
independent teardown receipt.

The revised run `runs/lifecycle-fleet-evidence-owqr8n98/` used a valid
versioned Checklists fingerprint from a different hosted Fleet. It
recorded `deployment_mismatch` for Sign out despite successful browser
actions and zero exit codes for the launcher and teardown. The next
Checklists deployment passed on the same ports with its own fingerprint.
The single-robot and private Engine cases in
`runs/acceptance-matrix-wnwoogy8/` and the Native source-clock and Vision
Admin cases in `runs/acceptance-matrix-ywvq5rh8/` all passed with matching
deployment IDs. The revised run's `full-cleanup-verification.json`
found no owned containers, networks, image tags, management sockets or
listeners remaining.

The unguarded hosted run `runs/lifecycle-fleet-evidence-9o91fd3n/` had
normal Sign out and Checklist browser interactions. Its matrix returned
PASS after the original sign-out report had been withheld. The repeat
`runs/lifecycle-fleet-evidence-7z7zspej/` reported the missing
`sign-out.json` and kept the sign-out case failed despite launcher exit
zero and successful teardown. The independently hosted checklist case
passed with both report hashes. Both runs released their scoped Docker
resources and listeners.

In `runs/lifecycle-fleet-evidence-ywhl9gxp/` the held network made
Docker reject teardown after the browser exited successfully. The
matrix stored run exit 0 and teardown exit 1, marked Sign out FAIL
and kept Checklists UNRUN. The recorded residual inventory contained
the test holder, its attached network and its image tag. The harness
removed them afterward. A competing lifecycle invocation during this
run was rejected by the port reservation before launching Compose.

The launcher SIGKILL repeat `runs/lifecycle-fleet-owner-dxuaxsbg/`
recorded the interrupted worker's exit 130 and teardown exit 0.
The matrix marked the killed case FAIL, then hosted and passed
Checklists on the same ports. The final scoped inventory was empty.
