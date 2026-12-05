# Scout Compose browser acceptance

Date: 2026-12-03, Asia/Tokyo. Environment: one isolated Scout container,
Gazebo Classic/ROS Noetic, the original Hiwonder joystick/autogait SDK under
ARM64 QEMU, Docker Engine 28.5.1 rootless, Compose 2.40.2 and Chromium at
1000 × 500 CSS pixels. Scout and Admin used two loopback listeners. Neither
simulator container published a host port. See the
[deployment instructions](../deployment/README.md) and
[prewritten acceptance charters](../tests/acceptance/README.md).

## First failures and repairs

| Action | First divergent state | Change and evidence |
| --- | --- | --- |
| Stop Gazebo and the SDK, then start the same containers with Drive open | Gazebo reported healthy, but Xvfb stopped at `Server is already active for display 99`. The relay had a listener and no current image. | Mount per-start `/tmp` on tmpfs. Check the actual relay response for a fresh JPEG, the expected simulation backend and healthy control. The SDK's passive check leaves its single command channel untouched. |
| Repeat the stop/start with working Xvfb | The host accepted a live image from a new camera session. The browser froze on the prior session's image and never enabled Arm. | Select the expected source session using authenticated live status. Retire the old read generation, abort its reads and accept only matching HTTP responses. Keep the previous decoded image labelled as historical while waiting for a current frame. The host also rejects old-source frames for fresh control actions. |
| Submit a wrong pairing code containing an accented character | The real operator and admin listeners each returned HTTP 500. The shared validation used a string comparison that rejects non-ASCII text. | Move shared session logic into `mobile/sessions.py` and compare UTF-8 bytes in constant time. The browser regression submits a wrong accented code before retrying with the actual code. |

The initial logs, before/after JSON and screenshots are in
`runs/2026-12-03-compose-simulator/`. The two HTTP 500 response bodies are
in `runs/acceptance-compose-S1GAgHpS/`. The focused frame-reader regression
covers a late completion and old session payload after a session change,
preserving the limit of two active reads and one replaceable pending offer.

## Scope of verification

| Charter | Observed outcome |
| --- | --- |
| A01, pairing subset | Wrong code receives an error, valid retry works by pressing Enter, and reload preserves pairing. An operator session alone cannot read Admin modules or stop its Telemetry archive. |
| A03, one simulated robot | Chromium pressed Drive on the Compose-hosted app. In the first successful clean run the Gazebo body moved 12.03 cm forward before STOP. Pose comes from Gazebo ROS model states; the robot was disarmed after the zero acknowledgement. |
| A04, simulator transport only | The simulator pair was stopped through Compose while the same tab stayed open. Scout reported the simulator disconnected, disabled Arm and stopped presenting historical ACKs as live. Restart was healthy only after new RGB and original-SDK readiness. Arm became available on the new source with no new motion authority. Killing only the SDK then surfaced a real broken-pipe fault while camera frames continued. The replacement SDK removed the abandoned Unix socket under its runtime-directory lock. Scout recovered with a new camera session and remained disarmed. |
| A06, capture and replay subset | The operator saved a Gazebo capture before stopping the simulator. Replay decoded the original frame after restart and the retrieved JPEG's SHA-256 matched the pre-restart bytes. |
| A07, active archive toggle | Admin Stop/Start produced an Idle state and then a distinct active recording ID. Live telemetry advanced while recording was paused. |
| A09, local Chromium navigation subset | After restart and SDK recovery, the operator opened Observe, Missions / Checklists and Memory / Library, then returned to Drive with fresh frames and no motion authority. |

The final run after [reorganizing the packages](project-structure.md) is
recorded at `runs/acceptance-compose-6U1Hem59/exploratory-result.json`.
It measured 12.69 cm of forward simulated motion and repeated Capture/Replay,
the SDK crash and workspace navigation. Its `deployment.txt` records the
exact running image IDs and host port mappings. The launcher removed the
three containers, its network and the test app tag. The subsequent port
check found no test listeners.

The same source passed 331 Python tests, nine browser scheduler tests and
86 browser regressions that use the project's test server. These are
supplementary checks for the refactor.

## Recording filesystem exhaustion

The [filesystem charter](../tests/acceptance/compose/recording/recording-storage.md)
ran the same Scout and Gazebo/Hiwonder SDK Compose services with a private
32 MiB tmpfs at the application data path. A bounded filler reached zero
available blocks and the kernel returned `ENOSPC`. The separate host
deployments were outside this mount.

The pre-fix run at `runs/acceptance-compose-gV0LZh1M/` continued painting
Gazebo frames while the recording waited to finalize. Capture returned a
generic HTTP 503 `DATABASE_ERROR`, and the session later recorded the
ambiguous reason `OperationalError`. Releasing the filler already allowed
new recordings, with the original capture data retained.

The record storage boundary now translates SQLite's actual `SQLITE_FULL`
code to `RECORDING_FILESYSTEM_FULL`. The HTTP route returns 507 with an
instruction to free space on the Scout host. The same reason is persisted
on the failed recording. Other SQLite errors continue through their existing
paths. [SQLite result codes](https://www.sqlite.org/rescode.html#full)
[HTTP 507 semantics](https://www.rfc-editor.org/rfc/rfc4918.html#section-11.5)

The hosted retest at `runs/acceptance-compose-5uaaWpIP/` showed the
storage-specific message, created no capture while storage was full, and
kept the live camera advancing. The failed recording retained seven
committed samples. After the filler was released, a new recording finished
with six samples in the same browser. After reload, both the original
export and JPEG matched their earlier SHA-256 values. The copied database
returned `ok` from SQLite's integrity check. Browser screenshots, route
responses and deployment fingerprints are in the run.

### Recordings and Telemetry on a full shared mount

The extended run at `runs/acceptance-compose-LC2OkkNV/` exposed a separate
archive bug. The Telemetry writer stopped with a storage I/O error and
Live kept advancing. After space was freed, the Admin action started a
new archive while the prior durable session still said `recording`.

The failed writer now retains one pending terminal result in memory.
The next Admin start commits that outcome with its original stop time
before it opens another session. The Live endpoint can report pending
finalization independently of storage-backed History.

In the retest at `runs/acceptance-compose-MBY3HMx7/`, the archive History
request returned HTTP 503 during filesystem exhaustion, while the Live
endpoint still reported the pending archive ID and frames 116 then 118
from the same camera. After the filler was released, Admin committed the
previous archive as `failed` and opened a different one. The original
archive JPEG matched its saved SHA-256 and Live kept its original stream
ID. The simultaneous Replay recorder also recovered.

The browser repeat at `runs/acceptance-compose-uJFR5BQ7/` also checked
the visible Live badge. While History returned 503, the timestamp of the
sample shown in Chromium advanced by 250 ms and the badge read
**Live · 56 records · 110 ms · Current**. The badge now updates its age
on receipt of the first sample instead of waiting for the next timer tick.
Capture continued to report HTTP 507. Admin finalized the prior archive
with its original end time and opened a separate recording after space
was freed.

## Replay with a missing source JPEG

The [missing-image charter](../tests/acceptance/compose/recording/replay-missing-image.md)
removed only a JPEG BLOB from a completed recording of actual Gazebo
frames. In `runs/acceptance-compose-0rGf5xKN/`, selecting frame 66 returned
HTTP 200 with the JPEG checksum of frame 64. Replay displayed that previous
image beside frame 66's metadata.

The image lookup now accepts only the requested source frame ID. A duplicate
sample may reuse an earlier copy of that same frame within the recording.
The Replay viewport isolates its missing-image state to the selected sample.
In `runs/acceptance-compose-yV1bv4Kp/`, the missing source returned HTTP 404
and the browser showed **This sample’s source image is unavailable**. The
earlier frame still decoded. After restoring the exact JPEG, Replay decoded
it and the export checksum remained unchanged. The robot stayed disarmed.

## Reconnect after a private Docker Engine outage

The [engine restart charter](../tests/acceptance/compose/lifecycle/engine-restart.md)
used two rootless daemon identities and separate Docker data roots. The
experiment sent SIGTERM to the test engine while Scout was recording from
Gazebo. Its API and the Scout and Admin listeners went away. The other
daemon stayed reachable. The browser switched to its disconnected state
and kept Drive locked. Restarting the test daemon with its original data
root exposed the exited Compose services, which were then started again.

The pre-fix run in `runs/acceptance-compose-7NmdStqE/` then had reachable
Scout and Admin listeners, an HTTP 401 for the old operator session and
multiple rejected WebSocket handshakes. The browser continued attempting
to reconnect for eight seconds without presenting pairing. Manually
reloading and pairing restored the camera and allowed Replay to reopen
the original JPEG and matching export. The active recording had closed
with reason `host_shutdown` and seven committed samples.

Scout now confirms the operator session over HTTP after an abnormal
pre-status WebSocket close. A confirmed 401 opens pairing in the same tab.
A transport failure leaves the ordinary bounded reconnect path in place.
Run `runs/acceptance-compose-nMlU2Aox/` presented pairing in the existing
tab. Its runner then read the pre-outage paint event before the new camera
had painted and failed the source-identity assertion. The repeat waits for
a paint from the new source after re-pairing.

The revised run at `runs/acceptance-compose-w72NjCwC/` passed. The old
session received HTTP 401 and pairing appeared in the same tab. After
re-pairing, Chromium painted a new Gazebo camera session while Drive stayed
disarmed. Replay decoded the earlier capture and returned the same JPEG
and export hashes. The interrupted recording ended `completed` with
reason `host_shutdown` and seven committed samples. The private daemon
and its data root were removed. The original daemon retained its identity.

The abrupt repeat at `runs/acceptance-compose-ajsJFml2/` sent SIGKILL
to the exact private `dockerd` PID. The wrapper recorded the dead private
API and the unchanged original daemon identity in
`runs/acceptance-engine-amppobbc/engine-stop.json`. The same Chromium tab
presented pairing after the Compose services restarted. It then painted a
new Gazebo source with Drive disarmed, and Replay returned the same JPEG
and export hashes. The active recording reopened as `interrupted` with
reason `host_restart` and twelve committed samples. The private daemon,
test listeners, containers, network and image tags were removed. Machine
power loss remains unrun.

## Archive fills again with the retention slot occupied

The Compose scenario `bash tests/acceptance/compose/run.sh archive` used a
declared 1 MiB logical archive quota to exercise both failure transitions in
one hosted run. The default deployment quota remains 64 MiB. The production
writer collected actual Gazebo RGB, with host resource samples from psutil.

The first archive stopped at 1,041,428 bytes. **Keep archive & start
recording** retained it and opened a distinct recording. The new archive
stopped at 1,048,470 bytes. Two **Start recording** clicks each returned HTTP
409, both recording IDs stayed present, and the retained JPEG's SHA-256 was
identical before and after the attempts. The Live stream kept the same ID and
advanced its camera sequence during the faults.

Evidence: `runs/acceptance-compose-HYpCGPO4/archive-results.json`,
`01-archive-full.png` and `02-second-archive-full.png` in the same run.
This qualifies the quota and retained-archive transitions on actual Compose
storage at 1 MiB. It does not measure sustained disk rates at 64 MiB.

The post-refactor repeat used `runs/acceptance-compose-kdpM0Jg5/`. Both
archive fills, the original JPEG comparison and the two rejected UI retries
completed. The ordinary operator regression in
`runs/acceptance-compose-KsDCUvIn/` also completed checked motion, SDK
restart, exact Capture/Replay and the landscape walk.

## Resource collection recovery

In an isolated Compose deployment, an exclusive transaction on the worker
heartbeat database blocked the actual resource collector. Telemetry used a
separate archive database. Chromium continued receiving newer Gazebo frames
under the same Live and archive IDs. The first run
(`runs/acceptance-compose-l5tFrAHG/collector-recovery-results.json`) recorded
the lock error and one missed collection. Fresh samples resumed when the
transaction ended, but the active warning stayed on screen.

The collector now clears its warning only after a successful resource
snapshot. The camera sampler manages its own warning. Both states are read
under the same lock. The hosted repeat in
`runs/acceptance-compose-yw1Acaqb/collector-recovery-results.json` observed
the warning while the transaction was held, then a fresh psutil sample and
automatic warning clearance. The recorded error and one missed collection
remained in history. `collector-warning.png` and
`collector-after-release.png` show the live states before and after recovery.

A later [Fleet overlap](79-fleet-acceptance.md#sam-child-exits-during-a-selection)
showed that a worker-database lock also discarded independent psutil
measurements. The Compose repeat at `runs/acceptance-compose-fUONFpVT/`
held the same exclusive SQLite lock after separating the two collections.
While the worker warning was visible, the actual psutil sample timestamp
advanced by 1.25 s, the camera advanced from frame 64 to frame 71, and the
archive ID stayed the same. The archive retained that psutil sample and one
explicit worker gap. Releasing the lock cleared the Live warning and the
camera advanced to frame 78 on the original stream. The runner exited zero
and removed its Compose resources.

## Recording with the default 64 MiB archive

The [duration charter](../tests/acceptance/compose/telemetry/archive-duration.md)
kept the deployed defaults and sampled real Gazebo RGB and browser
Telemetry every 15 seconds. The baseline at
`runs/acceptance-compose-btWFIflu/archive-duration-results.json` used the
pre-repair collector. Its archive filled in 31 min 5 s and retained
67,108,456 logical bytes at 36.0 kB/s. SQLite's file reached 69,619,712 bytes
and the archive queue peaked at two items. The writer reported one dropped
item at the quota boundary.

Chromium kept receiving new live samples on the same stream after the
archive stopped. The operator kept the archive from Admin, opened its
History session, and returned to the advancing Live view. A separate
recording ID became active and the original JPEG had the same SHA-256 after
retention. `default-quota-live.png` and `default-quota-retained.png` show
both states. The p95 browser sample gap was 253 ms across 125 observations.
This is the difference between the latest server sample and the sample
rendered in the telemetry panel, measured on loopback.

The [collector repair](#resource-collection-recovery) ran another full
archive at `runs/acceptance-compose-8m2F23qg/`. The writer reached
67,090,994 logical bytes in 30 min 59 s. SQLite reached 69,693,440 bytes.
The queue again peaked at two items and the one recorded drop occurred at
the quota boundary. The browser sample gap remained 253 ms p95 across
125 observations. Live advanced on its original stream after cutoff.
The operator successfully retained the archive, opened History and
returned to Live. The two retained database files show the new recording
ID and the old JPEG with its unchanged SHA-256.

The runner nevertheless exited with an assertion failure during the final
return-to-Live check. It waited for a browser sample to advance, then
required the latest API sample to advance immediately. The browser had
caught up to the API's existing sample, so the two API timestamps were
equal. The runner now waits independently for both sources to advance
and records the retained session and checksum before the last freshness
check. The failed runner trace and both UI screenshots remain available.
The 1 MiB timing repeat in `runs/acceptance-compose-tevGRLeL/` passed this
same recovery and freshness assertion on the real deployment, including
the retained checksum and an advancing camera after returning from
History. Its containers, network, image tag and listeners were removed.
The default-duration repeat in `runs/acceptance-compose-1uxQFQmn/`
passed the revised check. It recorded 67,107,728 logical bytes in
31 min 12 s at 35.8 kB/s. The retained SQLite file occupied 69,500,928
bytes. Peak queue depth was three, and the only drop occurred at quota.
The p95 browser sample gap was 253 ms across 126 observations on
loopback. The operator retained the old archive and opened its History.
After returning to Live, both the browser sample timestamp and the camera
frame advanced on the original stream. Admin had started a different
archive, and the retained JPEG kept its original SHA-256. The launcher
removed the test containers, network and app image tag.

See the later [fleet acceptance record](79-fleet-acceptance.md) for
three-robot selection, Admin-driven deployment and verified CPU SAM worker
switching. Android APK and physical fleet remain open.

## Landscape input and accessibility

The keyboard walk on the hosted app first failed in
`runs/acceptance-compose-Gz6pvqPg/`. The Telemetry button displayed
**Telemetry** while its accessible name was **Health**. The operator button
now uses **Telemetry** for its visible label, accessible name and tooltip.

The repeat in `runs/acceptance-compose-Tu6ZbZkI/` used Chromium with touch at
844 × 390. Scout paired in English with the browser set to Vietnamese.
The operator selected Vietnamese, dismissed Settings with Escape and kept
the language after reload. Returning to English, the operator focused and
opened Telemetry with Enter, opened Connection with touch and dismissed it
with Escape. Replay decoded the saved 640 × 480 Gazebo JPEG and Drive
returned disarmed with a current frame. The landscape Telemetry and Replay
screenshots and exact rectangles are in the run. The Replay image fits at
that size; its lower actions sit in the scrollable detail pane.

The separate Playwright fixture was also found to use the existing host
bundle by default. Its server now builds the current frontend into a
disposable directory unless a test explicitly selects a different bundle.
This keeps fixture runs independent of operator-session assets.

A later Waypoints fixture run sampled the intrinsic image dimensions after
the stream had already replaced the image checked by its earlier poll.
The regular view measurement was `NaN`. The fixture now reads the DOM box
and intrinsic dimensions together, waiting for a decoded image in that
same read. The contained-image size requirements are unchanged.
`runs/acceptance-module-layout-20261203/waypoint-camera-measurement-race/`
retains the failing trace. This is a browser fixture measurement, separate
from the hosted Gazebo and model evidence.

The first fresh-bundle fixture run reported two mismatches. The language
test still targeted the English Settings label after choosing Vietnamese.
The stale-camera test changed the stream identity instead of delaying a
frame in that stream. The corrected tests use the translated accessible name
and two older observed frame announcements from the same camera session.
The retest confirms the actual JPEG response advances beyond the delayed
announcement before Capture. See `fresh-bundle-regression.log` and
`browser-rechecks-final.log` under `runs/acceptance-fleet-qyFzKPNe/`.
The complete repeat on the new build passed all 86 browser tests and nine
scheduler tests in `browser-regression-final.log`. These fixture results
supplement the hosted Compose evidence above.

## December 4 current-build regression

`runs/acceptance-compose-V2LUDEib/` exercised the single-robot Compose
operator charter on the current checkout. The runner built a dedicated
Gazebo image and a Scout image. `deployment-fingerprints.json` identifies
the tested image contents. The browser used the separate operator and
Admin origins, paired independently and could pause and resume Telemetry
while live frames advanced.

In Drive, the joystick-autogait Hiwonder SDK/QEMU simulation measured
12.50 cm of forward displacement. After STOP, the browser confirmed
disarmed control. The replayed JPEG retained its SHA-256 after the
simulator restart. An SDK-only process crash left live camera frames
available, reported the controller fault and disarmed motion. Restarting
the runtime produced a new camera source. The touch-enabled landscape
walk reopened Telemetry and Replay. The same directory contains
`exploratory-result.json` and the browser screenshots.

The run exited zero and removed its three containers, dedicated bridge,
and both image tags. The tested scope is Chromium on Gazebo. Physical
displacement and installed APK behavior have separate acceptance.

## December 4 hosted fault repeats

The fresh single-robot Compose deployments in
`runs/single-robot-browser-repeat-wzkYE8es/results.tsv` passed the operator,
missing Replay JPEG, resource collector recovery, archive recovery and
repeated small-quota archive journeys. The result file names the separate
deployment artifacts for each scenario.

The filesystem repeat in `runs/acceptance-compose-DZunfRsn/` filled the
private recording filesystem and observed a real HTTP 507 from Capture.
After releasing the space, the same operator page started a new recording
with six saved samples. The copied SQLite database's integrity check
returned `ok`. The failed and recovered sessions remained distinct. The
launcher removed all resources it created for the test.

The two private Docker Engine repeats in
`runs/private-engine-repeat-dM94qo88/results.tsv` passed with SIGTERM and
SIGKILL. Each test used a separate rootless engine, recovered the browser
journey and verified its original Replay evidence. The outer launcher
deleted both private engine directories and retained the original daemon.

The default-quota repeat in `runs/acceptance-compose-bLqdXB0r/` reached
its first 64 MiB exhaustion after about 31 minutes. The writer retained
67,092,420 bytes and rejected the next record. Chromium saw subsequent
Live frames from the same source. Admin retained the full archive and
opened a new recording. Returning from History to Live advanced the
display, and the original archived JPEG kept the same checksum. The
hosted runner exited zero after teardown.

## Sign-out and re-pair in the same document

The [two-tab browser charter](../tests/acceptance/compose/operator/session-boundary.md)
uses normal UI actions with the single-robot Compose deployment. The first
tab opened Drive, saved an actual Gazebo JPEG and opened Console settings.
The second tab signed out. Scout rejected the revoked session with HTTP 401
and the first tab offered pairing again. Re-pairing in that same document
reopened both old UI elements in `runs/acceptance-compose-OOqHKHbT/`.
The original divergent screen is `after-repair.png`.

Pairing now owns the lifetime of the authenticated console. Ending a session
unmounts its motion and camera clients, dialogs, active selection and recent
capture state. The evidence notebook cancels its current read batch on
unmount. The stable native navigation bridge delegates to the current
console only while it is mounted. The existing whitelist of stored
workspace and tool preferences still restores the destination.

The rebuilt Compose repeat `runs/acceptance-compose-cZCrFBGx/` exited
zero. Pairing restored Drive in the same document with a newer frame
from the same Gazebo session. Settings and the previous capture banner
were absent. The original Hiwonder profile remained disarmed. Opening
the recording in Replay returned the identical JPEG SHA-256. See
`session-boundary.json` and `after-repair.png` in that run. This is
Chromium evidence with the original SDK. Installed Android behavior remains
open.

The wider operator repeat in `runs/acceptance-compose-svQfkMU8/` passed
pairing retry, Admin access separation, archive pause/resume and the 844 × 390
touch navigation. The original SDK/Gazebo path moved 11.82 cm forward
and acknowledged STOP. Subsequent simulator restart and SDK crash recovery
completed. Replay retained the saved JPEG digest across the simulator
restart. The launcher removed the isolated containers, network, listeners
and image tags.

The Fleet repeat in `runs/acceptance-matrix-aui7eipj/matrix.json` passed
both `sign-out` and `library` in separate three-robot deployments.
The sign-out journey observed the original SDK's new zero receipt when
the moving operator session ended and verified explicit re-Arm after
pairing. The Library journey passed upload rejection and retry, a late
upload, a late rename across two object dialogs, and archive/report
reopen after switching robots. The browser-only Back protocol check
also passed and verified that a signed-out document replies with
`exit`. Each hosted test released its own containers, network and
listeners.

## Single-robot Compose launcher loss

The [interruption charter](../tests/lifecycle/README.md#single-robot-compose-public-launcher-loss)
kills only the public launcher of an isolated deployment. The ready case
waits for Chromium to pair with both Scout and Admin and read back a real
Gazebo JPEG from the default Telemetry archive. The startup case waits for
the original SDK container while Scout is still offline.

Before the change, `runs/lifecycle-compose-launcher-ou_lrq9c/` recorded a
SIGKILL exit from the public launcher. After 15 seconds its three containers,
bridge, two image tags and two loopback listeners remained. The report
preserves that failure before the harness removed the named resources.

Single-robot Compose and Fleet now share
`tests/acceptance/common/launcher_owner.py`. The public process holds
the write end of a private lifetime pipe. The detached owner observes
pipe closure and interrupts the Compose worker, which still owns startup
and teardown. The shell masks repeated terminal signals during its
teardown. The owner writes its exit receipt after the worker exits.

| Retest | Time to teardown receipt and empty inventory | Result |
| --- | ---: | --- |
| `runs/lifecycle-compose-launcher-eq1yzb20/`, SDK startup | 7.22 s | SIGKILL exit preserved. Both Compose projects, private bridge and two tags released. |
| `runs/lifecycle-compose-launcher-17wm6yh0/`, active Telemetry | 3.06 s | SIGKILL exit preserved. Both projects, private bridge, two tags and both listeners released. The recorded JPEG's SHA-256 matched the browser readback. |

The [Fleet matrix interruption test](../tests/lifecycle/README.md#fleet-launcher-killed-without-an-exit-trap)
also passed with the shared owner in `runs/lifecycle-fleet-owner-ulmdjwkb/`.
The matrix preserved the interrupted mixed case as failed with exit
`-9`. After the detached owner recorded teardown, the matrix reused
the same ports and completed the Checklists browser journey in a fresh
three-robot deployment. The report lists no remaining owned resources
for either case.

The single-robot repeat `runs/acceptance-compose-c8d518553010/` reused
both loopback ports after the interruptions. The new Scout deployment
paired, captured and replayed the same JPEG bytes through the normal
browser journey, then released its own resources on ordinary exit.

### Private Engine outage after sharing the launcher

The first repeat, `runs/acceptance-engine-0rghml13/`, stopped before
hosting because the default Gazebo image and current source hashes
differed. It removed the temporary daemon directory and preserved the
original daemon identity. The launcher receipt recorded worker exit 1.

A fresh tagged image then passed the private daemon SIGKILL charter in
`runs/acceptance-engine-rvx576fm/`. Chromium paired again on the same
origin and received a frame from the new camera session. Replay
preserved the original JPEG and metadata digests. The previously
active recording ended as `interrupted` with reason `host_restart` and
11 committed samples. The private daemon directory and temporary
image tags were removed. The host daemon retained its original identity.

The default runner now prepares and owns a fresh runtime image for that
test. The default SIGTERM repeat `runs/acceptance-engine-n7xvlq5b/`
executed the browser journey in `runs/acceptance-compose-140e368db8dd/`.
The same tab paired again, received a new camera source and reopened the
exact prior JPEG. This time Scout closed the recording as
`completed` with reason `host_shutdown` and seven committed samples.
The cleanup receipt recorded no remaining test image tags or private
engine directory. Both loopback ports were free after teardown.

The current rebuild repeated the abrupt case at
`runs/acceptance-engine-ae6uoqup/`, with browser evidence in
`runs/acceptance-compose-fc2b36ab0daf/`. Chromium repaired the
connection on the original origin, opened the unchanged Replay source
and observed a new camera session. The recording reopened as
`interrupted` with 11 committed samples. The private directory and
test tags were removed. The original daemon ID was unchanged.

## Drive authority in two single-robot views

The [two-view Drive charter](../tests/acceptance/compose/operator/control-ownership.md)
paired two separate Chromium processes to the same standalone Scout
origin. In the baseline `runs/acceptance-compose-990ab5dda7ff/`, the
driver's held Forward reached a measured 2.07 cm of travel with a
15 cm/s command. The other browser opened Source. The active SDK session
advanced its stop counter from zero to one and Scout became disarmed
with reason `operator_stop`. The report and both browser screenshots
preserve the first divergence.

Routine browser actions now send `disarm` on their current socket. The
server applies it only to that connection's motion grant. The explicit
STOP buttons use the existing global stop operation. Single-robot STOP
still uses the ordered live socket when open, with the HTTP stop
endpoint available when the live channel is unavailable. Fleet retains
its robot-scoped HTTP STOP. Existing WebSocket `stop` clients retain
their original behavior on their respective deployments.

The repeat `runs/acceptance-compose-9320618cc6e8/` passed. The original
session at 15 cm/s advanced 1.77 cm after the observing browser opened
Source and another 1.22 cm after that browser closed. Opening Telemetry
also preserved the active lease and SDK motion. Both explicit STOP
surfaces produced a new SDK zero. Killing the actual driver's Chromium
process produced `operator_disconnected` and a separate SDK zero.
The remaining browser then armed explicitly, moved and stopped.
See the correlated host and SDK records in `control-ownership.json`
and the final `owner-takeover-stopped.png`. This run measures simulated
motion and zero acknowledgement. The 1 cm stop-distance gate is separate.

The ordinary single-robot operator repeat
`runs/acceptance-compose-7fc2d0acd1ab/` also passed. It measured
12.09 cm of forward travel, acknowledged explicit STOP, recovered from
the simulator restart and the SDK process crash, and reopened the same
saved JPEG in Replay. Its final landscape Drive view was disarmed.

### Registration entry while another view is driving

The expanded walk first reproduced a separate path in
`runs/acceptance-compose-e76bb7b66675/`. Source preserved the active
lease on the repaired build. Opening registration then issued a global
Stop even though registration was disabled. The SDK sent a new zero
and Drive disarmed.

Registration now checks availability before asking for stationarity.
For an enabled workspace it disarms its own connection and requests
zero only when the host is disarmed. The host checks that condition
under the same lock as Arm and rejects a conflicting request before
changing motion. The editor still requires an acknowledged zero to
open a draft.

In `runs/acceptance-compose-aa7850516124/`, the qualified host rejected a
stationary-only Stop with HTTP 409 and `CONTROL_BUSY` during the other
view's active Drive lease. Opening disabled registration preserved
the original SDK and 15 cm/s command. Gazebo advanced another 1.82 cm.
The rest of the two-view journey passed, including both explicit STOP
buttons, actual loss of the driver process and explicit takeover.

The final Fleet registration repeat
`runs/acceptance-fleet-2608fbac159a/` passed with the original SAM 2.1
CPU worker. The browser's stationary-only request succeeded on idle
Bravo. Scout exposed a new adapter zero acknowledgement before the
actual Gazebo frame was frozen. The same workflow selected, refined
and saved a mask using the original worker, then released the worker
and its child after the supervised process was stopped. The independent
Fleet handoff repeat `runs/acceptance-fleet-af2b2636880b/` also passed
after the disarm and global STOP paths were separated.

### Signing out an independent or shared session

The expanded two-view journey first failed in
`runs/acceptance-compose-2ea5bbc64fc5/`. The observing browser revoked
its own cookie successfully. The standalone server issued zero to the
other browser's active Drive grant with reason `operator_signed_out`.

An accepted Arm now carries its authenticated session in the existing
motion grant. Logout stops only an active grant attributed to that
session. The browser's ordered motion path rechecks session validity at
admission. The shared-session case still revokes the driver when its
sibling tab performs logout.

`runs/acceptance-compose-c2cd1a8fe800/` passed both cases on a fresh
Compose build. The independent observer received HTTP 401 after
sign-out. The driver's original SDK continued with the 15 cm/s command
and Gazebo advanced another 1.86 cm. Signing out from a shared tab
produced a new ACK zero with reason `operator_signed_out`. Both tabs
returned to pairing and an independent monitor retained its camera.
See `control-ownership.json` and
`shared-sign-out-independent-monitor.png` in the run directory.

The Fleet matrix `runs/acceptance-matrix-klfp14o5/matrix.json` passed
both the explicit sign-out and timed session-expiry journeys. Each
journey exercised held Forward, revocation and zero acknowledgement,
then required a new selection and explicit Arm. Each deployment
released its owned resources.

## Damaged live camera replacement

The [camera replacement charter](../tests/acceptance/compose/operator/camera-replacement.md)
started the single-robot Compose deployment with Gazebo RGB and the
Hiwonder SDK. Playwright delayed camera replies in Chromium and corrupted
the body of one real JPEG while preserving its source ID and capture time.
The operator armed with zero motion before the test interrupted delivery.

The baseline failed in `runs/acceptance-compose-a218558c2a33/`. The browser's
image went from 640 × 480 decoded pixels to an empty viewport. The last paint
event still identified frame `:73` even though its pixels had disappeared.

The Drive camera now uses the browser's image decoder before admitting a
replacement. A rejected replacement leaves the last complete image visible
with its original source ID and age. Drive disables Arm and disarms an
active grant. A newly loaded image clears the decode fault. Explicit Arm is
still required for motion. The scheduler bounds network and decode work
together and releases discarded image URLs. [Browser decode API](https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/decode)

`runs/acceptance-compose-3afe4e599d42/camera-replacement.json` records the
passing repeat. Scout rejected corrupted frame `:69`. The 640 × 480 image
for `:67` retained the exact same pixel hash through the host's 1 s age
limit, and the adapter recorded a new zero acknowledgement. A valid frame
from the same source, `:78`, restored Arm availability and cleared the
decode alert. The operator remained disarmed. The same run directory retains
both screenshots and the successful Compose owner exit. This checks the
browser and simulated motion admission path. Physical hardware, mobile
network latency and the installed APK were outside this run.

The normal operator regression on the same change passed in
`runs/acceptance-compose-b5f05e7f330d/`. It measured 11.24 cm of Gazebo
travel during Forward and recorded the stop acknowledgement. The browser
reopened the saved capture after the simulator restart and recovered a new
camera source after the SDK crash. The Compose owner exited successfully.

The separate Fleet Firefox run `runs/acceptance-fleet-c3aec34ecc78/`
passed the landscape browser walk, including delayed camera delivery.
Its launcher and teardown both exited successfully. See
`landscape-results.json` in that directory.

The original SAM/Cutie lifecycle on host CPU passed in
`runs/acceptance-fleet-a666fb46c4bd/tracking-results.json`. After a worker
restart and a new approval, the browser painted the source frame and Cutie
mask as one result. The run then exercised explicit Stop and supervisor
replacement while the previous worker held the CPU slot. This result
qualifies the tested lifecycle and presentation path. The sustained 5 FPS
gate and tracking quality remain open.
`runs/acceptance-matrix-w6huzp6t/matrix.json` records both Fleet results
and successful teardown.

## Narrow workspace tools in single-robot Compose

The standalone Vision screenshot exposed a clipped Phone camera control at
900 × 420. The [touch browser charter](../tests/acceptance/compose/operator/workspace-tools.md)
reproduced the issue on the actual Gazebo console in
`runs/acceptance-compose-2061cbb4c5a9/`. Hit tests failed at the trailing
edge of Phone camera at both landscape sizes. After scrolling that tool
into view, Camera became partially inaccessible at the opposite edge.
Track target also became partially inaccessible at 667 × 375.

The single-robot top bar now uses the existing responsive Fleet tool
control for Observe, Mission and Memory. The native select keeps every
tool reachable within the available header width. The repeat in
`runs/acceptance-compose-450413588431/` passed at 900 × 420 and 667 × 375.
Every selected label fit. The operator opened Phone camera, returned
through Camera, visited Checklists and Room memory, and returned to an
advancing camera from the original Gazebo source. STOP stayed visible and
the robot remained disarmed. The same run directory includes the report,
viewport screenshots and a successful owner exit.

The stricter repeat in `runs/acceptance-compose-f3ad176173a2/` compared
actual browser paint events across the workspace walk. It observed newer
frames `:65` → `:69` and `:73` → `:76` from the same source, with all eight
recorded control presentations fully visible. The normal operator journey
in `runs/acceptance-compose-e22d24815ac8/` measured 13.20 cm of forward
Gazebo motion, confirmed zero and recovered after the SDK was killed.

The shared browser action helper selects a tool through the visible
button or the native select. The single-robot repeat using that helper
passed in `runs/acceptance-compose-f1e48eb4fa3b/`. The calibrated saved
sighting review used the same helper to reach Library and Room at
844 × 390 and verified the exact recorded image bytes. See
`runs/experiment-layout-SPy3lE7v/publication-responsive-review/`.
Fleet also passed the landscape walk with the shared helper in
`runs/acceptance-fleet-3144ed65e28c/`; the matrix retained the corresponding
browser report hash and teardown receipt.

## Replay deletion across paired tabs

The [deletion charter](../tests/acceptance/compose/recording/replay-deletion.md) captured
two actual Gazebo frames with Scout. The browser held only the successful
response from the original DELETE. The host had committed the deletion and
returned HTTP 404 for the removed JPEG. In the baseline
`runs/acceptance-compose-bbc584779eda/`, the deleting tab had already decoded
the remaining capture. When the DELETE response arrived, its selected row
stayed visible but its image and export action disappeared. The second tab
listed the remaining capture while the old selection reported
`Recording does not exist.` Both failures are saved with screenshots.

Replay now derives the current ID from the latest recording inventory. Each
ID owns its detail read, playback and deletion state in a keyed child. A
late deletion acknowledgement can update only the old child. If a selected
record disappears from the inventory, Replay loads the newest surviving
record or shows the empty list. The shared inventory reader releases its
pending request when the workspace closes.

The repeat `runs/acceptance-compose-d85ea2abe3a3/` displayed the same
remaining 640 px-wide image and export action in both tabs after the delayed
acknowledgement. The saved JPEG digest was identical before and after
deleting its neighbor. Both tabs cleared the image and export when the last
capture was deleted. A later live frame arrived in Drive while disarmed.
See `replay-deletion.json` and `replay-survivor.png` in the run directory.

The missing-image repeat in `runs/acceptance-compose-63e854ae43cd/` received
HTTP 404 for the selected missing JPEG, restored the original bytes and
verified the original export digest. The Fleet Replay repeat in
`runs/acceptance-fleet-6fa2b48e0878/` downloaded the real export, recovered a
writer reservation and rejected access to the Alpha recording on Bravo.
The browser's delayed Alpha response left Bravo's Replay empty.

The same Fleet matrix also passed the shared-tab sign-out and abrupt Scout
crash charters. After the crash, a freshly paired browser reopened the
original recording with its original JPEG digest. A new explicit Drive
gesture succeeded. `runs/acceptance-matrix-nt2p4y22/matrix.json` retains the
three reports and their teardown receipts. Its `cleanup-verification.json`
records release of the four single-robot and three Fleet deployments.

## Global STOP with the observer's WebSocket uplink interrupted

The [two-view control charter](../tests/acceptance/compose/operator/control-ownership.md)
left the driver's websocket and the observer's HTTP and downstream status
available. Chromium intercepted only outgoing WebSocket messages from the
observer. In `runs/acceptance-compose-5b0862672607/` the visible STOP sent
one socket message into the interrupted uplink and no HTTP request. The
host continued accepting Forward at 15 cm/s throughout the four-second
observation, with no new original SDK zero acknowledgement.

Scout now uses the existing robot-scoped HTTP Stop request for the explicit
STOP action in both deployments. The runtime serializes this request with
control admission, revokes the active lease and invalidates old challenges.
Routine local disarm still belongs to the browser connection that drives.

In `runs/acceptance-compose-6f7069c4bf25/`, the observer received HTTP 200
while the same WebSocket continued delivering statuses. The host reported
`operator_stop` and the original SDK's stop count advanced from 3 to 4.
The other browser still held Forward for another full host lease, during
which its SDK motion command counter stayed at 19. The unchanged Arm
message held from before STOP returned `STALE_CONTROL` after zero. The
later host snapshot placed its challenge age at no more than 382 ms of the
configured 450 ms window. The remaining two-view scenarios also passed.
See `control-ownership.json` and `observer-uplink-stop.png` in the run
directory. The software stop receipt remains separate from the existing
1 cm stopping-distance gate and physical stopping evidence.

The repeat on separate loopback ports in `runs/acceptance-compose-386e6c95eeb6/`
again received HTTP 200 and the original SDK zero. A post-rejection snapshot
bounded the retained challenge at 258 ms. The normal single-robot operator
run in `runs/acceptance-compose-d60866a5fef9/` measured 12.58 cm of forward
travel, confirmed zero and completed its restart and Replay checks.
The Fleet matrix `runs/acceptance-matrix-5gmyt929/matrix.json` passed the
measured-motion readout and independent-operator charters. Its cleanup
inventory confirmed that the six scoped deployments released their
containers, networks, image tags and listeners.
