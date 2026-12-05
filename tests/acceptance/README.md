# Hosted Scout acceptance charters

These exploratory end-to-end charters test the actual product running with
its documented deployment. Define the user goal and safety constraints before
the session. During the run, observe what actually happens, try a meaningful
change of order or interruption, and preserve the first divergence. Use
repeatable browser regressions for confirmed defects after observation. A
successful scripted action qualifies only its recorded path.

## Execution and evidence

- On a new checkout, install the locked application dependencies and
  browser tooling. For the original SDK/Gazebo profile, provision the
  authorized Pi backup at the paths in `VendorSdkSettings` and run
  `make vendor-sdk-setup`. This prepares the pinned QEMU userspace.
  The Robot SDK, driver and board files come from the separate private
  backup. See the [vendor runtime setup](../../docs/69-vendor-sdk-gazebo-experiment.md).
- Run through the built UI on a declared host origin. Record the source
  revision, Compose config and runtime image IDs, simulator/physical backend,
  browsers, viewport, input mode, credentials source and data store. Keep
  secret values out of logs and traces. Keep isolated test state and do not
  mutate existing operator sessions.
- Use the original ROS/Gazebo renderer, original vendor SDK and actual model
  workers where required. Keep legacy and test fixtures visible as distinct
  environments. For faults, interrupt the actual dependency or network path
  in an isolated deployment.
- For each charter record first divergence, browser-visible behavior, actual
  request or adapter result, persisted effect, cleanup, and a retest after
  any fix. A screenshot can show what the operator saw. Camera identities,
  measured pose, adapter command traces and stored evidence establish what
  the product did.
- Use **Pass**, **Fail**, **Blocked**, or **Unrun**, with the tested scope.
  Physical motion requires authorized access to hardware. An APK case
  requires the installed APK. A tool call or missing model result never
  qualifies as a substitute for the required capability.

## Charters

| ID | Operator goal and first walk | Exploratory variation and evidence |
| --- | --- | --- |
| A01 | Open Scout from the published operator URL, pair, and reach Drive. Open the separate admin on its published URL and inspect actual status. | Wrong code and retry, Enter/paste, reload, browser Back, expired session, phone landscape, operator attempt to reach the admin action. Capture the first error and subsequent recovery. |
| A02 | Select each of three real Gazebo PuppyPis from one signed-in Scout client. Observe camera and target label. | Switch A → B → A, rapid switches and a second tab. Check the socket, displayed frame origin and durable data follow the correct robot while the browser remains on the operator origin. |
| A03 | Arm the selected simulated robot, hold a direction, release, and use STOP. | Switch with held input, close the tab, restart the browser and delay an old packet. Observe independent camera and pose for the nonselected robots, correlate the zero ACK with the stop request, and verify old authority remains invalid. |
| A04 | Use admin to start, stop and start one simulator or eligible worker while the rest of Scout is used. | Stop during startup, duplicate actions, crash SDK or launcher and exhaust a declared resource limit. Inspect health, logs, owned containers/ports and continued status and control on the other robots. |
| A05 | Start real SAM registration in admin, capture an actual image, select and correct the mask, save and find the reference again. | Attempt stop mid-edit, pause then resume, Back or disconnect mid-job, later restart the worker. Compare stored source/mask/model lineage and operator identity. |
| A06 | Capture, record, replay and export from a robot. Open the same workflow after switching to a different robot. | Check missing image and storage fault, delayed response on switch, reconnect after restart and data isolation. Verify original frame IDs and contents, and that Replay grants no motion authority. |
| A07 | Open live Telemetry, pause and resume archive from admin, and reopen old sessions. | Use a genuinely full archive and an already retained archive, retry by clicking twice, inspect whether Live is actually advancing, and compare old JPEG bytes and archive IDs. |
| A08 | Use tracking, search/verification and memory through their user-facing workflows under supported profiles. | Exercise lost target, stale image, disabled and missing worker, inconclusive identity, unavailable model and approved resource/paid-service settings. Trace actual inference and errors, plus bounded concurrency under load. |
| A09 | Walk Readiness, Drive, Observe, Missions, Memory and Replay on desktop and landscape phone viewport. | Keyboard and pointer navigation, touch where available, focus/back, language switch, waiting/error, slow decoding and reopen. Verify the Android shell separately with its actual APK and device capabilities. |
| A10 | [Observe both physical Pi identities and one Gazebo runtime through Scout](fleet/physical/physical.md), then commission physical drive. | Pi disconnect, duplicate identity, explicit selection, independent stop, and bounded measured movement on each physical unit. Start camera/control-readiness checks before requesting physical motion. |
| A11 | [Share an external camera into Fleet](fleet/evidence/phone-observer.md) and view it from a separately paired browser. | Check the age of the visible image while a newer JPEG is delayed, then recover from a real 404 for a replaced JPEG. Hold a genuine JPEG past Stop, interrupt and restore viewer status, and switch the publisher to another robot. |

See [fleet acceptance design](../../docs/77-fleet-console-redesign.md) and
[existing lifecycle test bounds](../lifecycle/README.md).

## Current verification index

| Charter | Verified on its supported deployment | Remaining gate |
| --- | --- | --- |
| A01 | Wrong code, keyboard retry, reload and Admin/Operator separation on [hosted Scout](../../docs/78-compose-browser-acceptance.md). [Fleet session expiry](../../docs/79-fleet-acceptance.md#operator-session-expiry-during-drive) stopped held motion, reopened pairing in both tabs and required explicit selection and Arm after re-pairing. | Installed Android shell re-pairing remains unrun. |
| A02 | Three Gazebo source identities, a [competing two-tab generation](../../docs/79-fleet-acceptance.md#competing-selections-across-two-tabs), six quick sequential changes and [16 changes from two independent sessions](../../docs/79-fleet-acceptance.md#independent-operator-sessions). [Stalled Fleet reads](fleet/operator/selection/inventory-recovery.md) recovered on landing and during a peer-tab switch. | Independent selection on two connected physical units and one simulator remains unrun. |
| A03 | Held motion, handoff and lost relay in [Fleet](../../docs/79-fleet-acceptance.md). A [browser-loss repeat](../../docs/79-fleet-acceptance.md#abrupt-browser-loss-during-drive) verified direct disconnect, lease expiry with the original socket open, stale input rejection and explicit rearm. The [directional input charter](../../docs/79-fleet-acceptance.md#reverse-turns-and-the-touch-joystick) verified Reverse, keyboard and mouse turns, and diagonal touch cancellation with stable SDK counters after zero. The [obstacle charter](../../docs/79-fleet-acceptance.md#wall-and-cube-contact-on-the-drive-console) verified actual wall and cube contact and the body-origin boundary through hosted Drive. | The [independent native endpoint check](../../docs/79-fleet-acceptance.md#independent-native-verification-of-the-1-cm-endpoint) detected a 1.35 cm direct-loss window that the relay comparison passed. The 1 cm gate remains FAIL and physical stopping distance remains unverified. |
| A04 | Healthy Stop/Start, controller-only crash, separate relay loss, overlap and resource admission in [Fleet](../../docs/79-fleet-acceptance.md#sdk-only-failure-during-drive). The [supervisor crash repeat](../../docs/79-fleet-acceptance.md#live-admin-during-deployment-service-loss) preserved its accepted Start and kept Admin live state and Telemetry available. [Admin response ordering](../../docs/79-fleet-acceptance.md#fleet-admin-response-ordering) held actual inventory and acknowledgement responses and reloaded during an accepted Start. Stopping Scout separately made the dashboard identify its live state as unavailable. [Private Docker Engine SIGTERM and SIGKILL](../../docs/78-compose-browser-acceptance.md#reconnect-after-a-private-docker-engine-outage) each recovered pairing in the same tab, a new camera session and original Replay evidence. | Host power loss remains unrun. The separate single-launcher SIGKILL case is in the [lifecycle charter](../lifecycle/README.md). |
| A05 | Camera-derived SAM masks, refinement, pause/transfer/restart, immutable save and host worker cleanup in [Fleet](../../docs/79-fleet-acceptance.md#camera-registration-under-fleet-admin). [Native SAM process loss](../../docs/79-fleet-acceptance.md#sam-child-exits-during-a-selection) preserved the exact draft and parent logits and recovered inference through Admin and the editor. | Held-out segmentation quality has its separate research gate. |
| A06 | Exact scoped Capture across switch, restart and Replay on [hosted Scout](../../docs/78-compose-browser-acceptance.md). [Hosted Fleet Replay](../../docs/79-fleet-acceptance.md#recording-storage-fault-and-replay) verified an export, writer failure and recovery, and a delayed response across target switch. [Filesystem exhaustion](../../docs/78-compose-browser-acceptance.md#recording-filesystem-exhaustion) recovered recording in the same tab; [missing source media](../../docs/78-compose-browser-acceptance.md#replay-with-a-missing-source-jpeg) returned an explicit error and verified the original JPEG after restoration. [Fleet Checklist](../../docs/79-fleet-acceptance.md#checklists-and-exported-observations) verified the displayed source, report export, switch isolation and delayed camera recovery. [Fleet Library](../../docs/79-fleet-acceptance.md#library-history-rename-and-archive) verified upload rejection and retry, delayed saves, landscape action visibility, history isolation and preserved archived evidence. | Physical recordings and physical storage device loss remain unrun. |
| A07 | Admin archive toggles, genuine 1 MiB fills, a shared-filesystem ENOSPC recovery, and [three default 64 MiB archive measurements](../../docs/78-compose-browser-acceptance.md#recording-with-the-default-64-mib-archive). [Fleet quota isolation](../../docs/79-fleet-acceptance.md#telemetry-quota-and-recovery-in-fleet) preserved Live and peer recordings during one robot's recovery. [Concurrent Admin Modules](../../docs/79-fleet-acceptance.md#robot-scoped-modules-with-two-admin-sessions) verified an older acknowledgement, a robot switch, and Scout outage and recovery with the same row open. | Installed Android and physical runtime telemetry have no acceptance evidence from these runs. |
| A08 | [Calibrated Admin Object comparison](vision/README.md) exercised Off, original inference, Stop, Cancel, model switching and process loss. [Fleet Admin tracking](../../docs/80-observation-acceptance.md#fleet-admin-tracking-lifecycle) exercised original SAM/Cutie, a shared CPU slot, scoped Start/Stop and process-loss recovery. [Model-supervisor recovery](../../docs/80-observation-acceptance.md#start-during-model-supervisor-replacement) verified Start admission across a replacement supervisor and real SAM preview after release. The [Search v4 repeat](../../docs/80-observation-acceptance.md#search-v4-qualification-repeat-and-recorded-history) passed thirteen known synthetic cases. The [Search charter](search/README.md) also covers Cancel, STOP and recorded history. [Fleet Room queries](../../docs/79-fleet-acceptance.md#recorded-room-query-ordering-and-export) verified the recorded-evidence workflow, saved answer ordering and export. | Tracking steady run and exact identity on same-appearance objects **FAIL**. Search quality on held-out rooms and physical robots and fresh paid memory description and answering remain unverified. |
| A09 | Keyboard, touch, locale and Replay at 844 × 390 on [hosted Scout](../../docs/78-compose-browser-acceptance.md#landscape-input-and-accessibility). The [Fleet landscape walk](../../docs/79-fleet-acceptance.md#landscape-workspace-walk) covers 11 views at 900 × 420 and 667 × 375, delayed camera pixels and two-tab recovery. | The [Android runtime attempt](../../docs/37-android-apk.md#december-3-build-and-android-runtime-attempt) hit guest watchdog failures before launch. The [AOSP 14](../../docs/37-android-apk.md#december-4-aosp-14-trial) and [AOSP 11](../../docs/37-android-apk.md#december-4-aosp-11-trial) trials also remained behind the guest boot gate. The [installed APK charter](android/README.md) remains open. |
| A10 | The mixed Compose entry point ran one actual Gazebo and two offline Pi entries through one Scout client. The actual SSH relay protocol passed an isolated software transport check. | Both live Pi identities, the installed APK and measured physical motion remain unverified. See the [commissioning charter](fleet/physical/physical.md). |
| A11 | The [hosted observer journey](../../docs/79-fleet-acceptance.md#phone-observer-stop-and-robot-switch) passed upload/view byte equality, age of the displayed image, uninterrupted recovery from a replaced JPEG, Stop, re-sharing, viewer status outage and recovery, and scoped cleanup after switching the publisher. Chromium used a virtual camera loaded with a prerecorded native Gazebo clip. | Actual phone capture, cross-camera calibration and synchronized replay remain unverified. |

The [Search session-expiry charter](search/README.md#author-pairing-expiry-during-a-moving-segment)
extends A08 with expiry during a live delegated navigation segment and
expiry before the worker acquires motion. It uses the calibrated Search
simulator profile with a real worker and independently paired browsers.

The [independent STOP repeat](../../docs/78-compose-browser-acceptance.md#global-stop-with-the-observers-websocket-uplink-interrupted)
extends A03 with an observer whose WebSocket uplink is interrupted while
HTTP remains available. It records the original SDK zero and a rejected
pre-STOP Arm delivered afterwards.

## Native hosted regression

Use the [native catalog](native/README.md) for the Tracking, Search and
Vision browser journeys. It uses the native Gazebo and calibrated hosts,
their existing launchers, and the same matrix evidence and cleanup checks
as Compose and Fleet.

## Audit recorded results

Use `python3 tests/acceptance/matrix.py --suite compose --audit` to read
the latest terminal attempt for every single-robot case. The same command
accepts `--suite fleet`, `--suite native` or an ordered case selection.
It checks the stored fingerprints, checksums and lifecycle receipts for
recorded passes without launching a deployment. Its exit code reports
audit errors. The separate `recorded_statuses` and per-case reasons
describe prior execution. See the [catalog audit charter](catalog-audit.md).

## Single-robot Compose regression

The [single-robot matrix charter](compose/matrix.md) runs the same hosted
journeys as the individual launcher. Use the shared matrix to enumerate
cases or run the whole catalog on unused loopback ports.

```bash
python3 tests/acceptance/matrix.py --suite compose --list
SCOUT_OPERATOR_PORT=18681 SCOUT_ADMIN_PORT=18684 python3 tests/acceptance/matrix.py --suite compose
```

Supply case names after `--suite compose` to run an ordered subset. The
matrix hashes the browser reports and verifies the fingerprint was collected
for the owning deployment, with source, launcher and built assets present.
The private Engine case uses the inner Scout project's fingerprint.
The matrix records the browser outcome and teardown separately. It stops before the next case
if release of its predecessor's resources cannot be confirmed. A missing
Android target remains BLOCKED. The matrix runs both private Engine cases
through their separate daemon owner. The default archive-duration case records at the
standard quota and may take up to 80 minutes.

Use the [Fleet browser matrix](fleet/README.md#run-the-fleet-browser-matrix)
to run the catalogued multi-robot browser cases in independent Compose
deployments. Use the single-robot commands below for the separate cases
that need that topology.

The [experiment entry point migration charter](experiment-layout.md) checks
the relocated Search launcher, existing frozen outputs, the managed Vision
worker and the documented Gazebo deployment.

The [Gazebo deployment layout charter](gazebo-deployment-layout.md)
checks CLI and generated service parity, the real operator image in Compose,
and native launcher cleanup and recovery.

Run from the repository root after preparing the
[local vendor SDK and Gazebo image](../../deployment/README.md#start-locally)
and Playwright Chromium from the locked web package. Start a separate shell
for any existing operator session.

```bash
bash tests/acceptance/compose/run.sh
```

The regression builds the current product, hosts Scout and Admin on
loopback ports 18481 and 18484, and uses actual Gazebo RGB and Hiwonder SDK
outputs. It exercises the observed pairing retry, reload and Admin access
separation, pause/resume of archive recording, measured Drive/STOP, exact
Capture/Replay, same-tab simulator restart, SDK crash recovery and selected
workspace transitions. Set `SCOUT_OPERATOR_PORT` or `SCOUT_ADMIN_PORT`
to choose different unused ports. Results, logs and screenshots go into the
printed `runs/acceptance-compose-*` directory. The launcher removes the
test containers, network and app image tag while preserving browser evidence.

The [launcher-loss charter](../lifecycle/README.md#single-robot-compose-public-launcher-loss)
kills the public launcher during SDK startup and during a live browser archive.
The shared Compose owner records the teardown outcome in `owner-exit.json`.

The browser-navigation variation starts with a Vietnamese browser locale and
the product's default English. After the main operation and recovery walk,
use an 844×390 touch-enabled Chromium view. Open Settings with a touch,
change language, dismiss with Escape, reload, and return to English. Open
Telemetry from the keyboard, use its connection page, then dismiss it and
return to Drive disarmed. Open the saved source image in Replay through the
visible navigation. Record dialog bounds, source image dimensions and the
camera frame and stop state after the full path. This variation uses Chromium
touch input; the installed Android shell and its Back behavior are separate.

The [same-tab re-pair charter](compose/operator/session-boundary.md) revokes a real
session from a second browser tab while Settings and a recent capture are
present in Drive. It verifies that the new pairing restores the saved
destination, clears transient UI and can reopen the persisted JPEG in Replay.

The [two-view Drive charter](compose/operator/control-ownership.md) uses the
single-robot deployment to exercise Source and Telemetry while another
browser holds Forward. It distinguishes view-scoped disarm, explicit
global STOP and abrupt loss of the driving browser using the original
SDK acknowledgement and measured Gazebo travel.

The [camera replacement charter](compose/operator/camera-replacement.md) delays
frame delivery and damages the body of a genuine Gazebo JPEG in Chromium.
It checks that Drive locks, the adapter acknowledges zero, the last
complete image keeps its pixels and source identity, and a fresh frame
restores availability for explicit Arm.

The [narrow workspace tools charter](compose/operator/workspace-tools.md) checks
tool visibility and selection in the single-robot header at 900 × 420 and
667 × 375, then returns to the advancing Gazebo camera in Drive.

These runs cover parts of A01, A03, A04, A06, A07 and A09 on a single
simulator. Their A04 coverage is limited to the simulator/SDK lifecycle
triggered by the harness. The [separate fleet charters](fleet/README.md) test
shared-client selection and Admin-driven simulator lifecycle. Android and
physical acceptance remain open.

Run the [two archive quota transitions](../../docs/78-compose-browser-acceptance.md#archive-fills-again-with-the-retention-slot-occupied) with:

```bash
SCOUT_OPERATOR_PORT=18681 SCOUT_ADMIN_PORT=18684 bash tests/acceptance/compose/run.sh archive
```

This test uses the production telemetry writer, actual Gazebo frames and a
declared 1 MiB limit, then checks Live advancement and SHA-256 after both
archives reach that limit.

The [default archive and collector charter](compose/telemetry/archive-duration.md)
keeps the standard 64 MiB limit and tests recovery through the actual UI.
The [archive history charter](compose/telemetry/archive-history.md) holds a committed
deletion response while the operator switches archives and verifies the
downloaded MCAP and its original retained JPEG.
The collector scenario checks a real worker-database read failure while the
separate archive and Live continue. Use unused loopback ports for each run.

```bash
bash tests/acceptance/compose/run.sh archive-duration
bash tests/acceptance/compose/run.sh collector-recovery
```

Use `archive-recovery` to exercise the same History → Live recovery and
freshness assertions at the declared 1 MiB quota. Its results measure
recovery. The 64 MiB run separately measures ordinary recording duration.
Both preserve source and UI fingerprints from the running container.

Use `recording-storage` for the [shared-filesystem ENOSPC charter](compose/recording/recording-storage.md).
The launcher mounts a private 32 MiB filesystem, copies the checked
recording database, and then tears down only the test deployment.
Use `replay-missing-image` for the [missing source media charter](compose/recording/replay-missing-image.md).

Use `replay-deletion` for the [concurrent capture and deletion charter](compose/recording/replay-deletion.md).

The [Docker Engine charter](compose/lifecycle/engine-restart.md) hosts the product on
a second rootless daemon, stops that daemon, and restarts its Compose
services on the same origin. Run `engine-restart` for SIGTERM and
`engine-crash-restart` for SIGKILL. The launcher imports the same verified images
and removes the private engine storage when the browser walkthrough ends.

The [hosted tracking charter](tracking/README.md) exercises the actual
Gazebo observation profile and original SAM/Cutie worker from Chromium.
It preserves the pinned source, model observations, and the first temporal
failure. The other A08 model and quality gates remain separate.

The [concurrent Fleet charter](fleet/perception/workload-isolation.md) combines
A03, A07 and A08 on one built Fleet. It correlates measured Drive,
original SAM/Cutie, Admin Stop and committed archive images across
three independent targets.

The [cross-worker transfer](../../docs/80-observation-acceptance.md#transfer-between-tracking-and-camera-registration)
joins A04, A05 and A08. Admin moves its single model slot from Bravo
Tracking to Alpha Camera registration, then back to Tracking. The
scenario verifies bidirectional contention, original SAM overlay
bytes, process exit and an explicit fresh Cutie target.

For the calibrated search variation, use the existing
[search reproducer](../../docs/29-complete-teach-search-memory.md)
with the current frontend build. Exercise the hidden-side lookalike and
inspect its actual model stages, verdict, camera records and publication
state. The source is the authored calibrated `search-sim` scene. Keep the
publication gate active and preserve any qualification mismatch. This
variation does not replace the full positive/negative quality matrix.
