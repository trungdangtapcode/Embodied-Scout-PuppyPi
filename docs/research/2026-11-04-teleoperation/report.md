# Issue 1: command stages, actual Gazebo measurements and phone gate

Date: 2026-11-04 JST. User request: continue resolving
[issue #1](https://github.com/trungdangtapcode/Embodied-Scout-PuppyPi/issues/1).
**Issue remains OPEN.** Observable software stages and the selected JPEG-50
browser subset pass; two public JPEG-80 sustained runs FAIL. The user confirmed
an actual-phone movement/release-to-stop pilot, but broader device acceptance is
incomplete. No APK/native-framework migration, WebRTC deployment,
GPU inference, autonomous perception or physical-robot qualification is claimed.

The [implementation contract and commands](../../42-teleoperation-observability.md)
retain the existing HTTP JPEG/control WSS mechanism, exact displayed source IDs,
1-second server frame-age gate, 0.45-second host lease/challenge, native watchdog
and explicit rearm. No automatic codec, device or backend fallback.

## Actual UI and preserved counterexample

![Actual final UI, native Gazebo, twenty-second Forward hold, Chromium public HTTPS](native-steady-held-0.png)

Held input appears in the camera header and pressed direction. HOST shows the
accepted host drive sequence; ADAPTER shows the ACK correlated to that command.
If a newer sequence is admitted before its send finishes, the earlier ACK stays
explicitly pending. These numbers are host drive sequences, not the native
relay's independent packet counter. Simulator shift is measured world-state
evidence, never a movement assertion derived from the requested velocity.

![Actual public JPEG-80 failure, persistent error visible at 667×375](native-repeat-failure.png)

The earlier [clipped-error screenshot](native-first-fail-failure.png) is retained.
The failure band now sits above the camera and does not push Arm/Stop below the
short landscape viewport. Root `STALE_FRAME` remains visible when a subsequent
`NOT_CONTROLLER` arrives; the UI gives the next explicit recovery action.

Final actual screenshots: [stopped 667×375](native-chain-stopped-667.png),
[portrait](native-chain-stopped-390.png), [desktop](native-chain-stopped-1440.png).
Historical ACK/shift labels after Stop are explicit. Opening diagnostics requests
Stop under the existing utility lifecycle. No current command is silently restored.

## Requirement → actual mechanism → evidence

| Stage | Executed path / evidence | Limits |
| --- | --- | --- |
| Pointer intent | Original buttons/joystick with pointer capture, immediate held feedback, UUID per changed input | Chromium CDP touch is not Android hardware input |
| Host admission | Existing `DriveRequest` and `ControlGate`; optional intent ID only correlates a trace | Intent IDs never grant authority or renew a lease |
| Adapter ACK | Control loop snapshots command and trace token before the actual transport send; completion acknowledges that exact snapshot | ACK means transport accepted, not body movement; a race regression blocks old/new sends separately |
| Simulator motion | Separate original ROS `gazebo_msgs/ModelStates` observer, queue 1, latest only; actual world pose/twist | Read-only diagnostics; never feeds readiness, gait, navigation or perception; no physical motion claim |
| Motion event | First host-observed 3 mm translation or 1 degree yaw change from the measured input baseline | Declared evaluation threshold, sampled at host camera cadence; not exact physical onset |
| Post-motion image | Actual response frame ID and capture time, decoded image and double-rAF paint opportunity; compare source capture time to same-host diagnostic receipt | Temporal correspondence, not a pixel classifier or measured display scanout |
| Phone timings | Client monotonic input/send/reply/paint durations, 1 Hz bounded reports | Reply times include network/status sampling; no phone/server wall-clock subtraction |
| Stop | Independent existing Stop/zero authority path; record native post-Stop pose/twist separately | Zero ACK does not certify physical stopping or zero instantaneous simulator velocity |

Implementation: [runtime](../../../teach_and_find/mobile/runtime.py),
[bounded trace](../../../teach_and_find/control_trace.py),
[API/schema](../../../teach_and_find/mobile/api.py),
[Gazebo adapter](../../../teach_and_find/sim/gazebo_device.py),
[read-only observer](../../../robot_runtime/puppypi_sim/motion_observer.py),
[browser timing](../../../web/src/features/drive/driveDiagnostics.ts),
[camera/control lifecycle](../../../web/src/features/drive/useRobot.ts) and
[stage/failure presentation](../../../web/src/features/drive/DriveStatus.tsx).

## Results: keep failed and passing profiles separate

All runs below use actual Gazebo dynamics/RGB, the existing vendor robot model,
native KDL and the disclosed project classical gait, 960×720 and native camera
configuration 10 Hz. Chromium runs on the host through real public HTTPS/WSS,
without artificial network latency. Each run gets a new simulator/tunnel;
variation is not a controlled causal compression comparison.

| Run | Result |
| --- | --- |
| [JPEG 80 initial](native-first-fail-results.json) | **FAIL**, 17 completed cycles, then `STALE_FRAME` at 1.027 s. Earlier directions and joystick produced measured movement. No false pass from completed script phases. |
| [JPEG 80 repeat](native-repeat-results.json) | **FAIL**, 11 completed cycles, then `STALE_FRAME` at 1.022 s, followed by `NOT_CONTROLLER`. Request-bounded browser age did not guarantee a later network uplink deadline. |
| [Explicit JPEG 50](native-jpeg50-results.json) | **PASS recorded browser subset**, 29 cycles, about 135 s, no control/page errors, all directions, joystick, release-to-zero, Stop ACK and Capture 201. The later 16-cycle phase took 78.4 s including explicit release/Stop/rearm between holds. |
| [Separate JPEG 50 steady repeat](native-steady-results.json) | **PASS recorded subset**, two uninterrupted 20 s held inputs, then release/Stop; total phase 42.1 s. Measured translations 37.1 / 51.4 cm. No control errors. This is not a single uninterrupted 42 s hold. |
| [Final measurement-chain run](native-chain-results.json) | **PASS software chain**, two 5 s held inputs, post-motion frame measurements, actual stop-motion samples and Capture 201; no control/page errors. |

The JPEG-50 result does not repair or qualify JPEG 80, transfer an AI/gallery
certificate, establish a compression-only causal advantage or qualify the phone.
The default remains JPEG 80; the JPEG-50 trial is selected explicitly by CLI.
The simulator image used was
`sha256:c8e809095affb8cd77d4d3c2f67bc9cdab3ef8e1d72ed72d4219c8d43f9c1f61`.
The previous user-created container/image is preserved and never used as this
test's command backend. No agent control overlapped an invited phone trial.

## Timing and source freshness

![Measured rolling display cadence, actual request duration and bounded reads](transport-measurements.png)

[Run summaries](run-summaries.json) retain the failed profiles. In the 29-cycle
JPEG-50 run:

| Metric | P50 | P95 | Sample scope |
| --- | ---: | ---: | --- |
| Input → first send | 105 ms | 111 ms | 43 unique input intents, including observed neutral releases |
| Input → host acceptance reply | 147 ms | 181 ms | 41 unique observed intents |
| Input → matching adapter ACK reply | 229 ms | 261 ms | 39 unique observed intents |
| Host admission → adapter ACK | 1.76 ms | 3.92 ms | 896 matched transport ACK samples |
| Input → next painted image after ACK | 314 ms | 497 ms | 36 observed intents; **not** motion-to-display latency |
| Displayed image HTTP request → body complete | 272 ms | 325 ms | 1 Hz samples for the currently displayed source |
| Rolling display event FPS | 5.24 | 5.97 | After first 5 s; five-second rolling estimates, not instantaneous native FPS |

The separate steady repeat had display-event FPS median 5.14 and P95 6.16.
These are observed display rates; native camera configuration 10 Hz is not a
promise of 10 FPS on the phone. No long-term frame FIFO grew: HTTP in-flight
capacity stayed at two, pending trigger at one, replacements are counted.

The [final chain summary](chain-summary.json) isolates the two nonzero held
inputs: input → measured-shift reply **398 / 406 ms**, and input → paint of a
source frame captured after that motion sample **832 / 880 ms**. Two samples do
not establish a P95 budget. Neutral-release motion events remain in raw data but
are not presented as forward-motion onset. These clocks measure host-observed
threshold crossing and browser paint opportunities; physical motion/scanout and
actual-phone latency are unverified.

The initial stale-frame counterexample is explainable without accuracy or GPU
claims. In this same-host Chromium diagnostic, frame 1127 painted at about 469 ms
source age; the next paint took about 550 ms and that next image was already
about 913 ms old. The previous displayed ID reached 1.027 s at drive receipt.
This was a transient delivery gap, not an accumulating minutes-long backlog.
Those same-host wall-clock differences are not reused as a phone measurement.

Client age previously omitted response transit. It now uses the exact image's
host send-minus-capture age + full client request duration + subsequent client
monotonic elapsed time. This conservatively bounds response transit without
using the phone wall clock. It cannot guarantee a future uplink deadline;
the host still rejects stale displayed evidence. No gate was relaxed to hide
the repeat failure or claim network jitter was eliminated.

## Motion, stopping and source fidelity

Original framework source/message inspection is recorded in
[source-inspection.json](source-inspection.json): the pinned local Gazebo ROS
publisher and `ModelStates.msg`, whose world-state message has no timestamp
header. The observer records callback receipt and source/model identity.
Executed Debian packages are Gazebo 11.15.1, gazebo_ros/gazebo_msgs 2.9.3 and
rospy 1.17.4. The inspected source checkout is not claimed bit-identical to those
compiled packages; exact package revisions and image identity are recorded.
No copied numerical motion trajectory or body-pose-setting shortcut is used.

The final five post-Stop samples cover about 1.0–1.1 s. Their maximum planar
position spans were **0.088 cm / 0.066 cm**; first-to-last shifts **0.035 / 0.066 cm**.
Native instantaneous twist oscillated despite sub-millimetre position variation;
raw values, including last planar speeds about 3.8 / 4.9 cm/s, are retained.
Do not turn these into a calibrated zero-speed/stopping-time claim. Long holds
also show gait yaw drift (about 8.7 degrees on the 20 s Forward case), so exact
heading/speed tracking and physical gait quality remain unqualified.

## Validation, reproducibility and current phone boundary

Initial v1 validation: **211 Python, 32 browser and 7 scheduler/diagnostic tests PASS**.
The subsequent v2 rearm/cause patch has **213 Python, 32 browser and 8 diagnostic/
scheduler tests PASS**, with isolated frontend typecheck/build and wheel/sdist
build. The live phone bundle is not overwritten during that trial. `make check`
passes; the supported build commands are exercised in isolated staging with
identical current Python files and the matching newly built frontend. The
[validation record](validation.json) and [execution manifest](execution-manifest.json)
record code/source hashes, actual frontend assets and validation scope.
Tests use disposable synthetic/fixture inputs; they are distinct from native
execution above. Required regressions cover old/new ACK races, bounded telemetry,
wrong-pointer release, cancellation, 400 ms versus rejected 600 ms RTT fixtures,
visible failures/Stop at 667×375, stale source ages and slow diagnostic reporting.

Earlier layout attempts failed the existing 70,000-pixel whole-frame-area or
viewport checks; the final layout passes without lowering those criteria.
A synthetic pointercancel previously omitted the actual mouse pointer ID;
the corrected test cancels pointer 1 and separately verifies pointer 2 cannot
release it. A direct `pytest` executable lacked the repository namespace path;
`python -m pytest`/the supported `make test` passes. Original failed logs remain
under ignored `runs/issue-1-teleoperation-2026-11-04/`.

Public artifacts redact authority descriptions/epochs explicitly. Original logs,
cookies, tokens, temporary endpoints and unredacted results remain ignored. The
bounded exporter now strips command descriptions that could carry native epochs.
No paid model API, GPU inference or required-model substitute was used.

Owned automatic probe containers/processes are removed; see
[cleanup.json](cleanup.json). A separate JPEG-50 remote-only phone session is
intentionally retained for the user's trial. Once invited, the agent performs
read-only observation only: no motion, Stop, app rebuild/restart or simulator
mutation. Its private URL/pairing details are not published. Actual-phone hold,
release, all directions, joystick, Stop, sustained use, network loss and
background/reconnect still gate issue closure. If the phone fails, preserve its
exact first failure and timing before proposing a transport or framework change.

## Actual-phone pilot and isolated follow-up

The user subsequently reported **movement and stopping on release**. Read-only
collection confirms Android 12 / WebView 156 reports, actual matching adapter
ACKs and measured Gazebo translation. The [saved early pilot summary](phone-pilot-summary.json)
contains 150 reports and 11 nonzero input traces, including a 4.14 s held input
with about 8.06 cm measured shift. Rolling display FPS median is about 4.41;
for the 10 observed nonzero intents with timing, input-to-ACK reply P95 is about
426 ms. These are actual-phone observations, separate from Chromium benchmarks.

The same snapshot contains one `NOT_CONTROLLER`. The old runtime did not retain
its preceding gate reason; do not guess that it was a network fault, explicit
Stop or lease expiry. This prevents declaring the whole pilot error-free.

The pilot also exposes a neutral-input diagnostic ID reused across Arm cycles.
V1 keyed trace ownership by connection/intent, so a new authority epoch could
inherit the earlier time origin or miss its own ACK. V2 keys by connection,
authority epoch and intent, exposes only a hashed diagnostic session identifier,
and resets prior input timing on explicit Arm. Its export schema is **2**;
old neutral cross-rearm timing is unqualified, not silently reinterpreted.

V2 also records the gate reason on rejection, preserves expiry events occurring
inside `drive()` and revokes the task motion-generation token in that case.
The browser can display a supplied lease/connection cause when the first error
is `NOT_CONTROLLER`. The old recorded rejection remains unexplained; a later
source correction does not retrospectively determine its cause.

These patches are tested with a separate temporary database and isolated
frontend build. The existing disposable browser server is reused with its static
mount redirected only in the test process; the phone frontend/server are not
rebuilt or restarted. The user explicitly requested keeping that phone session
running. V2 deployment and its live-device validation therefore remain pending.
No further automatic motion probe runs on that backend. Raw device identifiers
and user-agent strings stay private. Issue #1 remains OPEN.

A [later read-only snapshot](phone-later-snapshot.json) retains 260 client reports
and the same one recorded `NOT_CONTROLLER`. At collection the gate was disarmed
with `operator_stop`. This does not identify the earlier rejection cause or
mean the user ended the trial; the app remains running as requested. Earlier
latency statistics retain their original saved sample scope.
