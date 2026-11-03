# Remote movement repair within the existing HTTP/control path

Date: 2026-11-03. **Implemented and touch-driven Gazebo subset passes; actual
phone acceptance pending.** The previous physical-phone failures remain FAIL.
This repair returns to the user's requested Arm/hold/move/release/Stop workflow.
It does not depend on AI, WebRTC, TURN, a GPU or another native APK.

## Actual defect and bounded repair

The existing actual-phone log rejected a drive at frame age 1.011 s and revoked
control; subsequent drives got NOT_CONTROLLER. A JPEG-50 experiment also failed.
The single-read camera scheduler bounded memory but could not overlap the network
wait for successive HTTP images. Meanwhile the host sampled the native 10 Hz
Gazebo camera at only 5 Hz. Both contributed additional evidence age. These are
system scheduling constraints, not detector accuracy or a requirement for AI.

The repaired supported path still uses authenticated HTTP JPEG requests and the
existing independent control WebSocket. No algorithm, renderer, capture identity,
codec, physical backend or watchdog is substituted. The host selects the latest
real source frame at HTTP request arrival and returns its actual ID/capture time.
Changes:

- Operator camera HTTP reads have capacity **2**, with **1 replaceable pending
  trigger**, not an ordered image queue. An active transfer is not aborted on
  every newer status. Each individual request retains the existing 1-second
  transfer timeout; shutdown aborts both reads and clears pending work.
- Responses can finish out of order. Compare actual source session and sequence;
  reject older/duplicate responses before publishing an object URL. Never repaint
  an older source frame or replace the ID of already displayed pixels with a
  newer metadata notification. Camera session/restart behavior remains explicit.
- Expose actual in-flight/peak/pending/replacement/older-response/duplicate/error
  counts from the reader. `useRobot.cameraTransfer` returns these diagnostics;
  the counters do not measure model quality or physical timing.
- Gazebo host poll period is `1 / profile.camera_hz`: 100 ms for its actual 10 Hz
  camera, including capture/encoding work and preserving missed-period skipping.
  Other explicitly selected sources retain their own cadence. No catch-up loop.
- Phone Observer continues using the default single-read scheduler. Its different
  source contract is not silently reinterpreted as the operator camera profile.

The **1-second server frame-age gate**, 0.45-second host challenge/command lease,
native simulator watchdog, exact displayed JPEG Capture and no-auto-rearm rule
remain unchanged. Browser source ordering and bounded queue depth do not by
themselves establish acceptable latency; the physical phone must still pass.

## Real executed movement, separate from software tests

![Actual touch-driven public-tunnel console after movement, Stop and Capture](touch-after-stop.png)

The app on 18081 reads the already-running real Gazebo relay on 18767, with its
existing Hiwonder model/controllers, Gazebo physics/RGB, native KDL and disclosed
project classical gait. No new Docker simulation/renderer or model worker was
started. Actual profile: 960×720, JPEG 80, native 10 Hz, revised host 10 Hz.

The browser probe connects through a real public Cloudflare HTTPS/WSS URL.
Chromium is on the host with a 900×420 mobile viewport; input uses actual
`Input.dispatchTouchEvent` touchStart/touchEnd on the rendered Forward button,
not a fabricated API drive response. The sequence is explicit Arm -> hold
Forward 4 seconds -> touch release -> STOP -> Capture. A native Gazebo
`GetModelState` query measures pose strictly for evaluation; truth is never fed
into controller or camera inference.

| Measurement | Actual result |
| --- | --- |
| Arm/hold/release/Stop cycle | 1 completed |
| Capture | HTTP 201 |
| Nonzero-command status observations | 68 |
| WebSocket errors | 0 in this short run |
| Measured simulator displacement | **0.06945 m** |
| Captured browser paint-proxy samples | 114 |
| Source capture -> paint proxy p50 / p95 / max | **346 / 421 / 488 ms** |

[Selected exact records](touch-summary.json). This is movement of the actual
simulated body; no speed/direction calibration, physical-phone success, physical
robot result, five-minute reliability or latency guarantee is inferred. World-x
and world-y both change; do not describe the displacement as exact straight-line
forward tracking. Pose start/end and all raw commands/captures/errors remain in
`runs/control-repair-2026-11-03/verify-held.json`.

The initial touch run preceded adding read-only counters and strengthening
response ordering to use the actual project-owned `source-session:sequence`
identity, as constructed by MockRobot/RemotePuppyPiClient. Capture timestamps may
be conservative host estimates and are not the source sequence. The repaired
reader validates this order, rejects a changed session until reconnect and
continues to use capture/age independently for freshness. The repeated final-
source touch result is recorded separately below; neither browser test is a
physical-phone movement run.

## Initial verification and failures preserved

- At the initial repair stage, 188 Python tests passed. Host-profile regression verifies the selected JPEG
  configuration, original resolution, unchanged frame-age limit and 100 ms poll.
- At that same stage, 22 browser tests passed against the disposable synthetic server, including real
  delayed JPEG transfer, exact capture workflows, Arm/Stop and stale display gates.
- 4 native Node scheduler tests pass. They overload the reader with 100 offers,
  verify two active/one pending, inject out-of-order and duplicate source results,
  cancel both active reads while checking that late completions do not paint,
  and preserve source order when conservative timestamp estimates move backwards.
  `make app-test` now includes them before Playwright. Type stripping is explicitly
  enabled for the existing supported Node 22.12+ environment.
- Frontend typecheck/build, core package build and `make check` pass.

The first browser run failed its delayed-route cleanup (`Route is already
handled`) after adding a second active request. The fault injection now admits
exactly four delayed real requests and drains them before removing the route;
it does not ignore arbitrary route exceptions. Preserve
`browser-test-route-cleanup-failure.log`; subsequent full suites pass. No
production timeout/gate was weakened to make that test pass.

## Actual-phone gate and retained session

The user has been given the real app URL, not a research replay page. A read-only
host observer over 180 seconds saw no nonzero commands or new phone-control
action yet; this is **not** a phone pass or a diagnosis of a new phone failure.
Only the user's actual phone actions through this deployed session can establish
that gate. The short touch-emulation run cannot replace them.

The owned host/tunnel are intentionally retained for the requested manual-control
session initially used host PID 3818143 on 18081 and tunnel PID 3818382.
The later protocol deployment below replaces that host with PID 4078402. They use the existing
user-created container `puppypi-gazebo-20261103-180419-79c9a70d`, not a new container.
Their local profile, current URL, private pairing file and logs are in
`runs/control-repair-2026-11-03/`. Do not print pairing credentials into a public
report or commit them. Stop only these exact owned processes when ending this
session; do not stop unrelated cloudflared processes or delete user files.
The disposable browser/test servers have exited.

For a later normal managed start, the supported command remains `make phone-gazebo`
after `make app-build`; avoid starting a second listener over this retained app
or the same existing relay port. No new framework/endpoint/account is required
by this repair. Existing historical WebRTC research remains separate.

## Subsequent control failure, causal repair and actual deployment

The first HTTP-only repair did not pass the user's phone: the user reported
Arm but no movement. During a later agent-run browser check the phone also
connected to the same backend. This is **not an isolated phone experiment**:
control ownership is exclusive and Stop is global. The overlap invalidates
phone-only attribution of that combined log. No movement test may overlap a
pending user control trial on the same simulator/backend.

The agent's own `verify-final-source.json` retained four WebSocket errors
(STALE_CONTROL then NOT_CONTROLLER), zero nonzero-command observations and a
Capture 201. Its driver also wrote `failure: null` because it did not yet assert
the recorded error/command gates. **That run FAILS.** Completing a script and
returning a capture must not conceal failed movement. The later driver asserts
zero control errors, nonzero command observations, successful capture and measured
displacement; the raw failed run was preserved.

A disposable synthetic browser test then reproduced the control defect with
200 ms each-way WebSocket delay (400 ms RTT). The original timer-driven client
could fail before movement. Changing the client to reply only to newly received
status allowed initial motion but still failed the held-control assertion.
Inspection exposed a second defect: `ControlGate.challenge()` reused a nonce
issued up to one status period earlier. A 70 ms reuse plus 430 ms return path
makes a freshly displayed status carry a 500 ms-old challenge, exceeding the
unchanged 450 ms limit. New snapshots must mint a **new token** at the current
clock; never extend the timestamp of an already issued token.

The implemented repair:

- Mint a fresh challenge for every status snapshot, retaining the bounded
  32-entry ledger and the original 0.45-second age test. A new deterministic
  clock regression keeps the old token expired while accepting the genuinely
  new token within its own unchanged budget.
- A button press records one pending explicit Arm intent. Send it on the next
  fresh status rather than reusing an arbitrary older challenge. Admit Arm once;
  duplicate presses cannot send another pending request. A 1-second pending
  deadline cancels it; late ACKs do not resurrect control.
- An Arm ACK stores the epoch; only a following actual owned status unlocks
  direction controls and admits the first drive. Do not drive immediately using
  a pre-Arm challenge.
- Coalesce held/released input into the existing latest intent. Reply to fresh
  status, rate limited to the existing 120 ms producer interval; do not append
  movement when the socket already has buffered data. No timer replays an old
  challenge. Explicit Stop remains immediate, independent of camera transfer.
- Record actual challenge age, unchanged limit and frame age on rejected drives,
  without logging the secret challenge or pairing cookie.

The 400 ms RTT regression now passes initial Arm, held movement, release and
Stop. A separate 600 ms RTT case **remains rejected** and shows a persistent
error. This validates the gate, not movement at 600 ms. It does not establish
that every physical-phone route remains below the gate.

## UI feedback and tracked issue

[GitHub issue #1](https://github.com/trungdangtapcode/Embodied-Scout-PuppyPi/issues/1)
tracks the user's UI/UX complaint, physical-device acceptance and a measured
native-client evaluation. The issue remains OPEN; creating it does not fix the
remaining phone acceptance or authorize a native rewrite.

Following the existing SCOUT instrument design, the control pad now shows pending
Arm, owned/armed state and the actual held direction in its center; the pressed
arrow remains amber for the actual held input. The readout labels host acceptance
separately from input and never claims measured motion. Causal errors persist
next to the controls and are not overwritten by a secondary NOT_CONTROLLER.
Clock/lease/camera/transport failures have explicit recovery copy. English remains
default; Vietnamese strings stay in their dedicated locale resource.

![Actual current UI while the browser touch holds Forward](forward-held.png)

![Actual excessive-RTT rejection retained in the control UI](control-expired-error.png)

The first feedback layout pushed the 667×375 page beyond the viewport. That
failed browser run is preserved. Authority feedback was moved inside the existing
44 px pad center (and joystick label) so it remains visible without a new row;
touch target sizes, camera contain behavior and the short-landscape checks pass.
This is a focused control-feedback fix, not completion of the full UI/native issue.

## Final-source touch run and current phone gate

The later `verify-after-challenge-fix.json` actually passes the strict checks:
61 nonzero-command status observations, zero WebSocket errors, Capture 201,
Stop and **0.06964 m** native Gazebo displacement over a 4-second touch hold.
Paint-proxy age p50/p95/max was **365/460/503 ms**. This is a separate actual run
from the earlier 0.06945 m result and the intervening failed run.
[Exact final summary](challenge-fix-summary.json).

![Current console after the final-source Stop and Capture](challenge-fix-after-stop.png)

Final verification: **189 Python, 24 browser and 4 scheduler tests pass**, plus
frontend typecheck/build, package build and repository checks. The added tests
cover old/new nonce timing, the 400 ms positive case and 600 ms explicit rejection.
They do not override the previous physical-phone FAIL.

The host was restarted with the new protocol logic as **PID 4078402**; the
existing owned tunnel remains **3818382**, preserving the same public URL. The
private pairing code is unchanged; sessions/cookies must authenticate against
the new host process. The final frontend adds readable stop-reason copy after
the movement run; that presentation-only edit has its own full browser build/tests.
Current code/artifact hashes are in [source-and-evidence.json](source-and-evidence.json).

The user has been asked to reopen the real console, Arm, hold Forward and report
whether “Forward held” and “HOST ACCEPTED” appear. **No further agent-generated
movement is allowed on this shared session while that trial is pending.** A
separate read-only host/native-pose observer has a bounded 180-second lifetime.
This retained manual-control session is intentional, not an abandoned test
server. The disposable test servers have exited. Actual phone acceptance is still
pending; do not call the task fully fixed until that specific path passes.


The final read-only observation window completed: **871 host samples over
180 seconds, zero armed samples and zero nonzero-command samples**. All samples
retained `operator_stop`; no fresh phone action is established by this window.
This neither passes the phone gate nor proves a new failed user attempt. Raw
records are `phone-final-host-observation.json` and
`phone-final-native-pose.jsonl` in the ignored run directory. The bounded
observer exited; host/tunnel alone remain intentionally available for the user.
