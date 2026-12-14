# Run the single-robot acceptance catalog

The operator should be able to run all hosted single-robot charters from
one command. The same case catalog must drive direct startup and the matrix.
Run each case through its current browser or Android journey with a fresh
Scout and original Gazebo/Hiwonder SDK deployment. Keep the verification
in the individual journeys. Keep deployment, evidence collection and
resource cleanup in the runner.

1. List the complete catalog without starting containers. Start the full
   catalog on unused loopback ports. Verify every runnable case uses its
   real Compose deployment and reports the required application evidence.
   Include storage exhaustion, replay, connection loss and held-input STOP.
2. Without a booted Android target, confirm the Android case reports BLOCKED
   with its prerequisite named. With the required rootless tools available,
   run both private Engine variants through the matrix, and retain the
   nested Compose and private Engine receipts.
3. After a successful browser journey, withhold an actual browser report
   before the launcher returns. The matrix must record FAIL for that case
   and run the next actual browser case once cleanup is confirmed.
4. Preserve a test-owned network endpoint during teardown of a completed
   journey. Check that the matrix records the original browser success
   separately from failed teardown and leaves the following case UNRUN.
   Remove only the injected endpoint and its disposable deployment after
   recording the failure.
5. Re-run the existing Fleet launcher interruption charter after sharing
   the runner. The Fleet CLI, report and successor behavior should remain
   compatible with the existing operator commands and lifecycle checks.

Record browser outputs, receipts and cleanup separately. A blocked device
or a failed teardown must prevent an overall PASS.

The [SDK crash teardown charter](lifecycle/sdk-crash-teardown.md) ends the
Compose session while the SDK is still faulted. It checks the reported
teardown against the socket left by the killed process.

## Recording journeys from a checkout

Create a disposable checkout using the candidate Git-visible source.
Verify that `recording/` contains the three browser entry points, the
filesystem probe and the Compose override. Provision the authorized
Hiwonder inputs and locked userspace locally for the original SDK
profile. Start all three cases from this checkout on unused ports.
Inspect the original JPEG digests, browser outcomes and per-deployment
teardown receipts. Also check that a local `recordings/` data directory
remains Git-ignored.

```bash
python3 tests/acceptance/matrix.py --suite compose replay-missing-image replay-deletion recording-storage
```

The first Git-visible snapshot in `runs/acceptance-package-Zbrol2cK/`
listed the three cases in the catalog. Launching any of them returned exit
2 before startup because Git's `recordings/` rule removed the whole
browser journey directory from the snapshot. See `baseline-launches.txt`.
Moving the eight source and charter files to `recording/` restored
the entry points and the storage override. Local recording data remains
covered by the existing ignore rule.

The first launch of the repaired snapshot reached runtime preparation
and stopped when the private Pi files were absent. These files are
separate prerequisites for the original controller. The browser rerun
used four original source and SDK files checked against
`VendorSdkSettings`, plus the installed pinned QEMU userspace. The
file inventory and exact checksums are saved in the package receipt.

All three hosted scenarios passed from the repaired snapshot. Replay
recovered the original JPEG after a real missing-media response. The
two-browser deletion case preserved the surviving capture and its export.
The storage case hit the real filesystem limit, retained the failed
session, and recovered a new recording with SQLite integrity reported as
`ok`. Every run exited with successful teardown. A final inspection
found no containers, networks, image tags or listeners owned by the
three cases. See the [matrix result](../../../docs/research/2026-12-15-evidence/acceptance/matrix/rebuilt-2n2a03sl/matrix.json).

Use the [SDK preflight charter](lifecycle/sdk-prerequisites.md) to reproduce
startup without the private files or the pinned QEMU userspace.

## Evidence and teardown faults

In `runs/lifecycle-compose-evidence-04299r9g/`, Replay deletion finished
with exit 0 and the lifecycle probe retained the actual browser report.
Without that report in the run directory, the matrix returned FAIL for
Replay deletion. Successful teardown let the real workspace-tools journey
start and pass. Both deployments released their resources.

In `runs/lifecycle-compose-evidence-ucuhmyhk/`, Replay deletion again
completed. The idle endpoint held its private network open during teardown.
The matrix recorded browser exit 0, teardown exit 1 and left workspace-tools
UNRUN. The probe then removed its endpoint and checked release of that
deployment's resources.

The Fleet compatibility command passed the interruption charter in
`runs/lifecycle-fleet-owner-ikdytdza/`. Killing the public launcher produced
an interrupted owner exit with successful teardown. The next real Checklist
browser case started after that receipt and passed.

In `runs/lifecycle-compose-launcher-55mf9dgr/`, the single-robot public
launcher was killed after the browser and archive started. Its owner
confirmed interruption and removed the test resources. The archive still
contained the exact first retained JPEG.

## Hosted execution

The first short-case matrix in `runs/acceptance-matrix-7suokzeb/` had ten
passes, one failure and two blocked entries. The original Replay failure
remains in `runs/acceptance-compose-42d813387fe7/`. Its disarmed recorder
produced six camera IDs with the same JPEG digest, so the charter stopped
before removing an image. The [Replay charter](recording/replay-missing-image.md)
now changes the disposable scene through the native Gazebo service. The
focused rerun in `runs/acceptance-matrix-fjx8ihbx/` reached the actual
missing-image response, restored the original JPEG and verified that its
exported metadata digest survived the incident.

The next matrix, `runs/acceptance-matrix-hipio0ir/`, exposed a distinct
UI failure in [recording storage](recording/recording-storage.md). After a real
storage failure and successful recovery, Chromium reloaded into Drive
instead of Replay. A deferred effect had left the old workspace in
browser storage. The repaired navigation and immediate reload passed in
`runs/acceptance-compose-18ad3f5869b8/` with the original JPEG and export
verified and a fresh Telemetry archive started through Admin.

The short-case rerun on the repaired application passed all eleven
selected Chrome/Gazebo cases in `runs/acceptance-matrix-suas7e34/`. Each
case has its own browser report, owner receipt and teardown status.

The shared Fleet runner passed both `module-ordering` and `admin-ordering`
in `runs/acceptance-matrix-mmmtfjln/`. These used the deployed Admin UI,
delayed real service responses and acted on separate simulator slots.

Android remained blocked without a device in ADB. The dedicated private
engine owner exercised both SIGTERM and SIGKILL in
`runs/acceptance-engine-6ekpn6cc/` and `runs/acceptance-engine-5hvdc7dp/`.
The browser recovered the previous capture after the Compose restart in
both runs. Both dedicated data roots and their test image tags were
released, and each check found the original daemon identity unchanged.

The default 64 MiB archive charter passed in `runs/acceptance-matrix-rq67ocd_/`.
It used the build already running before the Replay navigation fix. The
writer stopped after 1,862.18 seconds with 67,079,715 bytes committed and one
discard counted at quota. All earlier polls reported zero discards. The
browser still showed advancing Live samples from the same stream after the
archive fault. Admin kept the failed archive and started a different recording;
the original retained JPEG kept its digest and History remained available.

The final inventory in
`runs/acceptance-matrix-suas7e34/cleanup-verification.json` checked 48 scoped
deployments. It found no test containers, networks, image tags, TCP listeners,
management sockets or private Engine directories left behind.

## Confirm ownership during a private Engine outage

The earlier matrix classified `engine-restart` as BLOCKED even when all
rootless tools were ready. The current catalog invokes the existing
private daemon workflow. The outer Compose launcher owns the daemon
controller. Its nested Compose launcher owns the browser and container
journey. The outer case records both owner and teardown receipts along
with the real browser report and deployment fingerprint.

The current matrix at `runs/acceptance-matrix-0cpsq8e_/` passed
`engine-restart` and `engine-crash-restart` on the same port pair.
Both returned to the paired Scout console with a new Gazebo camera
session and the exact original JPEG and export metadata. SIGTERM kept
17 samples in a completed recording. SIGKILL kept 12 samples in an
interrupted recording. Both nested journeys and both private daemon
teardowns returned zero. The ordinary `operator` walkthrough then
passed on the same ports with a fresh Compose deployment. None of
these cases left a container, network, test tag or listening port.

The independent interruption at
`runs/acceptance-engine-owner-loss-n5_d2s7b/` sent SIGKILL to the public
launcher after the private daemon API had gone down and before restart.
Both workers reported interruption with exit 130 and teardown exit 0.
The private directory, image tags and both listeners were gone. The
original daemon ID was unchanged.

## Recording and Telemetry journeys by workflow

The earlier layout move grouped Replay and recording storage under
`recordings/` and archive and collector work under `telemetry/`. The
before and after lists in `runs/acceptance-matrix-njuchxni/` match all 15
case names, profiles and required browser report names. The checkout
repair above renamed the former directory to `recording/`.

The rebuilt product passed all three selected recording journeys in
`runs/acceptance-matrix-8x2e0ie5/` and all four selected Telemetry
journeys in `runs/acceptance-matrix-_fz73xwh/`. The [Replay charter](recording/replay-deletion.md)
records the failed baseline and the corrected browser behavior with a
withheld response. The archive quota checks in this rerun use 1 MiB.
The 64 MiB wall-clock measurements above belong to their recorded builds.

## Operator and deployment lifecycle journeys

The operator browser journeys now live under `operator/`. The private
Docker Engine browser journey and its charter live under `lifecycle/`.
The private daemon owner retains its original invocation. The catalog
lists in `runs/acceptance-matrix-b5xh_8xg/` match before and after the move.

All five selected operator cases passed in
`runs/acceptance-matrix-46i26b_f/`. The moved private engine journey
also passed after SIGTERM and SIGKILL in `runs/acceptance-engine-oqjvlhqh/`
and `runs/acceptance-engine-4wtwp4z2/`. Each recovered the prior capture
through the same browser after the private daemon restarted. Both private
data roots and test tags were removed. The original Docker daemon stayed
available.

The public launcher SIGKILL tests verified automatic resource release at
readiness and during startup in `runs/lifecycle-compose-launcher-kw51tkjl/`
and `runs/lifecycle-compose-launcher-i2vs7_to/`. Their cleanup checks took
2.35 and 7.05 seconds, respectively.

## Short-case catalog repeat on one application build

All twelve single-robot Gazebo cases that finish on the short path
passed in `runs/acceptance-matrix-pe8472zu/` and
`runs/acceptance-matrix-2h8604rj/`. A per-case check against the
deployed reference in `runs/acceptance-compose-3e8034dedc70/` found
matching Python source hashes and built web-bundle hashes for all twelve.
The check also verified the required browser report checksums and
individual teardown receipts.

The same application fingerprints were verified on the separately
owned private Engine runs in `runs/acceptance-engine-08gv023i/` and
`runs/acceptance-engine-60r9aupi/`. The operator recovered the same
saved evidence after SIGTERM and SIGKILL of the private daemon. The
owner confirmed both test daemons were removed and the original daemon
kept its identity.

The separate [default-quota repeat](telemetry/archive-duration.md#default-64-mib-hosted-repeat)
passed in `runs/acceptance-matrix-b5xh_8xg/`. It ran from the earlier
fingerprinted Telemetry build for approximately 31 minutes before the
quota transition. The cross-suite audit in
`runs/acceptance-coverage-UGujbg0t/` records the declared cases, the latest
exact-report-contract result, earlier evidence with a different report
contract and the private Engine runs separately. Its scoped cleanup
inventory verified 26 deployment and engine artifact directories.

## Full short-case repeat after the packaged Scout startup repair

The December 5 rebuilt Scout ran all 15 short cases. The first operator
journey and the session, camera and recording-storage regressions
passed. A fresh matrix ran the other 11 cases, including both owned
Engine restarts. The latest PASS for each short case has matching Scout
sources, launcher, browser bundles, Python, SQLite and package versions.
The matrix verified the browser artifacts and the teardown receipts
for both ordinary and nested deployments.

These results establish the short-case product coverage on one Scout
build. The default-quota duration case has a separate recording window.
The installed Android journey still needs working Android system
services and a selected device.

[Operator receipt](../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-8j930fc2/matrix.json)
[Session, camera and storage receipts](../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-rh25x8kk/matrix.json)
[Remaining short-case matrix](../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-s25uqfu2/matrix.json)
[Deployment build comparison](../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-s25uqfu2/build-comparison-before-duration.json)
