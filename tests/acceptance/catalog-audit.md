# Audit the hosted acceptance history

List the current Compose, Fleet and Native catalogs. For each case, find
the latest recorded terminal attempt. A queued case must not overwrite a
previous completed attempt. Distinguish a case that never ran from an
observed failure and an environment block.

For a recorded PASS, read the deployment fingerprint, required browser
reports and both lifecycle receipts again. Compare them to the matrix
record and the current catalog requirements. A removed, changed or
misattributed report makes the recorded PASS unverified. Keep the original
matrix immutable. A historical PASS with intact evidence only qualifies
its recorded deployment.

Check the shell status as well as the JSON. The audit exits successfully
only when every selected case has a verified PASS and the matrix receipts
were readable. A recorded FAIL, BLOCKED, INTERRUPTED or UNRUN, or a PASS
with incomplete evidence, keeps its JSON disposition and returns nonzero.

Exercise the audit first against the accumulated real runs, including the
Android prerequisite block, the Fleet stop-distance failure and the native
tracking-duration failure. Then run both private Docker Engine outage
charters followed by the missing Replay image case. Audit those reported
deployments and verify the ordinary daemon and test ports after teardown.
In an isolated copy of a real PASS, change or withhold a report and check
that the audit identifies the affected evidence while the original stays
intact.

```bash
python3 tests/acceptance/matrix.py --suite compose --audit
python3 tests/acceptance/matrix.py --suite fleet --audit drive-loss
python3 tests/acceptance/matrix.py --suite native --audit tracking-duration
```

## December 5 execution

Several recorded PASS cases predate deployment identity fields in the
matrix and the deployment fingerprint. Their original verdicts remain in
the report, and the audit marks them unverified under the current evidence
requirements. It separately records the most recent terminal Drive stop
distance failure, Tracking duration failure and Android device block.

The copied evidence walk in `runs/lifecycle-catalog-audit-we4akyfe/`
started with a real passing Scout run. The unchanged copy verified.
Changing its whitespace preserved the JSON payload and byte count. Audit
flagged the digest change. Withholding the report produced a separate
missing-file error.
All original files retained their recorded bytes.

The CLI replay in `runs/catalog-exit-review-TvJCvE1q/` used the actual
stored receipts. Drive loss and Tracking duration previously returned zero
despite their recorded FAIL, as did the Android case with BLOCKED. They now
return nonzero with the same JSON dispositions. The verified Admin module
ordering PASS still returns zero. The historical Drive obstacle PASS with
incomplete deployment identity returns nonzero.

Both private Engine runs in `runs/acceptance-matrix-aspuk_fw/` passed.
After SIGTERM the recorder retained 18 samples and closed with
`host_shutdown`. After SIGKILL it retained 11 samples and recovered as
`interrupted` with `host_restart`. Both runs read the original JPEG and
export metadata in Replay and matched a new live camera source. The
inner Compose teardown and outer engine teardown receipts returned zero.
The private daemon data roots were removed and the original Docker daemon
identity matched the one captured before the outage.

The same matrix then passed the missing Replay image case. Scout received
the actual HTTP 404, offered Retry image, and reopened the restored JPEG
with its original checksum. In a second matrix the current runner passed
`camera-replacement`, `replay-deletion`, and `collector-recovery`. The
two-browser deletion returned HTTP 404 for the removed JPEG and retained
the surviving session, source image and export across both views.
The separate quota recovery repeat reached the 1 MiB archive limit,
kept Live frames advancing and began a new archive while retaining the
older JPEG. It exercises the recovery profile. The default 64 MiB
duration gate has separate evidence.

The read-only ADB device list returned no device. The current account
could not open `/dev/kvm` for the emulator. The Android matrix recorded
`BLOCKED` before hosting a deployment. The installed APK behavior remains
unverified by this audit.

| Catalog | Cases | Recorded PASS | PASS with verified evidence | Other latest results |
| --- | ---: | ---: | ---: | --- |
| Single-robot Compose | 17 | 16 | 15 | Android connection blocked |
| Fleet Compose | 53 | 52 | 25 | Drive loss failed |
| Native | 11 | 10 | 4 | Tracking duration failed |

Seven new hosted runs passed in this review. The combined audit and final
resource inventory are in `runs/catalog-audit-tmCPRea6/verification.json`.
The inventory found no remaining test containers, networks, image tags,
volumes, private Engine directories, SDK sockets or listening ports.

## Fleet regression after the Drive deadline change

`runs/acceptance-matrix-6xdnv659/` hosts each selected journey in its own
Fleet deployment. The selection covers a prepared command interrupted by
STOP, supervisor loss during both Start and Stop, a failed Admin journal
write and a full archive isolated to one Fleet robot. The separate 64 MiB
Compose duration session uses different listener ports.

The prepared-command journey passed in `runs/acceptance-fleet-52d6d9fd465f/`.
The browser pressed STOP while the first nonzero relay write was blocked at
the serialization barrier. Scout acknowledged zero and the original SDK
still reported zero movement commands. After explicit rearm, Gazebo
measured 8.89 cm of Forward travel and Scout acknowledged a new zero. The
catalog audit verified the deployment fingerprint, report and teardown.

The supervisor-loss-during-Start journey passed in
`runs/acceptance-fleet-0882a9434f8f/`. Admin kept the original operation ID
while its paused Compose child still held the operation lock. Alpha and
Charlie continued publishing. Alpha's Telemetry archive could be paused
and restarted from the existing Admin session. When the child finished,
Admin reported the original Start as interrupted and kept Bravo locked.
An explicit retry correlated a fresh camera frame with an original SDK
zero acknowledgement and returned Bravo disarmed. The latest catalog
receipt verifies the browser evidence and teardown.

The supervisor-loss-during-Stop journey passed in
`runs/acceptance-fleet-3a4802b8ad80/`. Admin retained and displayed the same
SDK zero request, session, sequence and stop count recorded before the
supervisor died. It held Bravo disarmed while the original Compose process
still owned Stop. After explicit Start and Arm, Gazebo measured 3.33 cm of
Forward travel and the original SDK reported another Stop. The catalog
audit verified the report and both teardown receipts.

The Admin journal failure passed in `runs/acceptance-fleet-35eb0a710d97/`.
With the journal path intentionally unwritable in the disposable Fleet, an
Admin lifecycle action returned HTTP 503 with the storage diagnosis. Alpha
and Charlie kept publishing while Bravo stayed locked. After the journal
was restored, an explicit Start produced a fresh Bravo camera session and
correlated SDK zero receipt.

Archive isolation passed in `runs/acceptance-fleet-6388501a61ef/` with
the 1 MiB per-robot quota. Bravo's writer exhausted its own archive at
1,047,934 bytes while its browser continued painting new camera frames.
Alpha and Charlie restarted their writers and retained their camera
sessions while Bravo was still full. Admin retained Bravo's original JPEG
and created a replacement archive with a distinct ID. The browser recorded
no page errors. All five Fleet cases passed and each has a verified
deployment receipt.

Compose also verified a complete 64 MiB duration run and the independent
1 MiB recovery run with the atomic checkpoint writer. See
[Telemetry results](compose/telemetry/archive-duration.md#verified-default-quota-run-on-december-5).
After these runs, the audit verified 16 of 17 single-robot cases, 30 of 53
Fleet cases and 4 of 11 Native cases. It still records the Drive loss and
Tracking duration failures and the missing Android test device. Verified
results apply to each case's fingerprinted deployment.

The next standard-profile Fleet batch in `runs/acceptance-matrix-7rfu3iu2/`
produced four verified passes. Drive remained available after sustained
Observe, responded to the delayed control journey, and recovered after
both a graceful Scout restart and SIGKILL. The default-period obstacle
case failed before the first Arm because of an original SDK bridge
deadline miss. The case retained its browser and RPC evidence. All five
deployments passed teardown and their resource inventories were empty.
The verified count rose to 54 of 81. Current recorded outcomes include
three failures and one device block. The optional 20 ms obstacle profile
is diagnostic and does not replace the standard-profile verdict.

`runs/acceptance-matrix-0vhw3xm9/` verified four additional Fleet journeys.
Two operator sessions retained independent Drive and camera scope. Firefox
completed the four existing layout walks, and its saved narrow Drive views
exposed a truncated selected robot label. Room Queries retained the correct
operator-labelled evidence through a late response and a robot switch.
Phone Observer recovered without a reload and revoked old frames after
switch or sign-out, using a prerecorded Gazebo clip in Chromium. Library
failed when its test tried to click the hidden desktop Library button
after Bravo had already shown the responsive picker. The failure screenshot
and original verdict are retained. The current picker-width and navigation
changes have their own hosted reruns.

Those reruns verified the revised picker in Chromium and Firefox and the
full Library journey after the operator inventory appeared for the newly
selected robot. The SDK timeout and simulator clock cases also passed with
the shared clipboard helper. The original failed Library receipts remain
in the run history. At this point 59 of 81 cases have a verified PASS.

The six previously unverified Native lifecycle and source-window cases then
passed with the original CPU workers and real Gazebo. Their results and
failure injections are in
[Observation acceptance](../../docs/80-observation-acceptance.md#december-5-native-lifecycle-and-source-window-repeat).
This brings the verified count to 65 of 81. The separate Tracking duration
result remains FAIL.

The standard Fleet series in `runs/acceptance-matrix-cumpei3n/` verified
paused-resource admission and both startup diagnostic cases. Its full
Fleet journey preserved a FAIL when the Admin assertion read a module
notice and the robot lifecycle status together. At this point 68 of 81
cases had a verified PASS.

The repeat in `runs/acceptance-matrix-4_r6n313/` passed the full Fleet
journey, including Admin recovery after losing the robot relay. It also
passed four Mind Palace journeys: overview cancellation and recovery,
missing capture image recovery, worker lifecycle through the paid-call
guard, and stopping a worker waiting on its budget file lock. The matrix
verified the browser reports and teardown for all five deployments.
These results bring the verified count to 73 of 81.

The standard tracking lifecycle in `runs/acceptance-matrix-w3u3m8kx/`
then verified eleven browser stages using the original CPU SAM/Cutie worker.
It exercised pending-mask interruption, CPU slot transfer, process and
supervisor loss, and an original Cutie observation painted after restart.
The camera restart journey also passed, with approval blocked on the
missing source and a new preview bound to the replacement camera session.
The concurrent workload journey verified an original Cutie result actually
painted during an Alpha Drive gesture and a Charlie archive record received
during the same inference. Its controlled Admin Stop also passed. These
results bring the verified count to 76 of 81. The separate duration gate
and the standard Drive failures remain open.

`registration-and-fleet` then verified twelve registration stages and
four operator and Admin reports on the same deployment. All four runs in
this matrix ended with successful teardown. An independent inventory found
zero test-owned containers, networks, image tags, volumes, sockets or
listeners after the last run.

The audit now verifies **77 of 81** catalog cases: 16 of 17 Compose,
51 of 53 Fleet and 10 of 11 Native. The remaining verdicts are
`drive-loss` (FAIL on the 1 cm endpoint), `drive-obstacles` (FAIL on the
default simulator profile), `tracking-duration` (FAIL on the steady-state
gates), and `android-connection` (BLOCKED awaiting a booted Android test
device). Each verified case applies to its own fingerprinted deployment.

The default obstacle follow-up in `runs/acceptance-matrix-wu9en9id/`
also revealed a long-pause recovery regression. The earlier SDK recovery
PASS did not cover an in-flight callback renewing its heartbeat after
resume. The guest now retains the admission timestamp and checks expiry
before publishing a snapshot. The focused callback regression and the
hosted SDK recovery replay in `runs/acceptance-matrix-oyfrh51d/` passed.
The current audit is again 77 of 81. The default obstacle case still
fails the SDK deadline, and a separate 12-CPU diagnostic also missed
that deadline before contact.
