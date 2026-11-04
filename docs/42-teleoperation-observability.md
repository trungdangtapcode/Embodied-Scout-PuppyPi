# Issue 1: observable teleoperation and phone acceptance

Date: 2026-11-04. User authorization: continue resolving repository issue #1.
Implementation record; acceptance remains OPEN until actual-phone evidence passes.
See [actual execution, screenshots and failed cases](research/2026-11-04-teleoperation/report.md).

## Requirement and invariants before implementation

The operator must see input, host admission, adapter acknowledgement, available
measured simulator motion and actual displayed-frame progress as distinct facts.
An Arm response is authority, not movement. Preserve the existing HTTP JPEG/WSS
mechanism, 1-second displayed-frame gate, 0.45-second challenge/host lease, native
watchdog, exact JPEG Capture and explicit rearm. No framework migration or codec
substitution is authorized by this repair.

Trace: device pointer intent → optional bounded intent/sequence identifiers on
the existing drive request → host acceptance → matching transport send/ACK →
read-only Gazebo model-state observation → actual source-frame decode/paint.
Project-owned diagnostics are instrumentation, not learned inference.

## Boundaries, clocks and failure semantics

- Keep at most 128 intent traces. Repeated heartbeats of the same held intent
  update its trace; changing/neutral input creates another intent. IDs are not
  authority. Never attach an ACK to a newer command accepted during an in-flight
  older send. Record supersession and rejected input explicitly.
- Keep at most 1,024 client observation samples. HTTP reporting is best-effort,
  one in-flight call at most once a second, a 2-second deadline, no retry/backlog.
  It cannot renew authority or select a different camera/control backend.
- Host stage durations use host monotonic time. Client durations/FPS use client
  monotonic time, without subtracting unrelated device wall clocks. Round-trip
  acknowledgement includes network and sampling; it is not one-way latency.
  Reported client measurements remain explicitly client-reported diagnostics.
- Gazebo observation uses original ROS `gazebo_msgs/ModelStates`, queue size 1,
  latest-value retention only. It has no message header: label callback receipt
  time and model-world coordinates. This observer is independent of gait,
  authority, readiness, navigation and perception. Missing/stale evidence stays
  unavailable. A moving simulator is not a physical robot measurement.
  A diagnostic motion event is the first host-observed change of at least 3 mm
  translation or 1 degree yaw from that input's measured baseline. This is an
  explicitly defined evaluation threshold, not inferred physical onset or a
  control rule. Host sampling adds temporal uncertainty. A post-motion painted
  image must have the actual source capture timestamp after that same-host
  diagnostic receipt; this establishes temporal correspondence, not pixel-based
  detection of movement. Durations on the phone still use its monotonic clock.
- Decoded/painted frames retain the actual response ID. A newer displayed image
  is not proof of motion or a calibrated source-to-display latency. Camera age at
  the host and client inter-paint FPS are separate measurements.
  The long native run exposed an old estimate omitting response transit: a frame
  painted at about 469 ms aged through a 550 ms paint gap and was rejected at
  1.027 s. Client freshness now uses that exact response's host send-minus-capture
  age plus its full client request duration plus elapsed time since body completion.
  This conservative request-bounded estimate uses no phone wall clock and does
  not promise a future uplink deadline. The server still validates the actual
  displayed ID at receipt. A safe disarm under network jitter remains a failed
  sustained-use gate; it must not be relabeled a latency repair success.
- Stop, disconnect, rejected commands and expiry invalidate authority immediately.
  Keep the first causal failure visible; a secondary NOT_CONTROLLER cannot hide
  it. A prior ACK must remain labeled historical when its command is superseded.

## Interface implementation brief

Intent: a person holding a landscape phone must know whether their held input
reached the robot and what to do when it did not. Hierarchy: camera and direction
pad lead, Arm/Stop stay reachable, a compact adjacent stage strip explains progress.
Use the existing SCOUT graphite/optical-black/amber tokens, Manrope text, Barlow
instrument headings, flat surfaces/thin separators, 4px spacing and 44px controls.
Avoid a scrolling diagnostics page as the primary control surface. Detailed
measurements/export belong in an explicit utility; persistent failure stays by
controls. Native buttons/pointer capture and existing Lucide SVGs remain in use.

## Required checks and environment limits

Test mismatched/slow ACKs, replacement, rejected input, pointer cancellation,
multi-touch release, ownership loss, reconnect, image expiry and telemetry bounds.
Exercise all directions/joystick, Stop and capture on actual Gazebo with mobile
Chromium through HTTPS; inspect 667×375, 900×420, portrait and desktop. Preserve
failed runs. Then isolate one actual phone session: no agent movement, Stop,
automatic control probe or shared simulator mutation while the user tests.

Measure the phone run's input-to-host/ACK round trips, host admission-to-adapter
ACK, held intent duration, measured displacement/velocity and actual display
cadence. Exact phone-to-visible-motion latency requires correlated visual
evidence; do not rename a frame-after-ACK measurement to that metric. Actual
phone hold/release, Stop, network failure, background and reconnect must pass
before issue #1 can close. Software/browser acceptance alone cannot close it.

## Run the selected trial profile

```bash
make phone-gazebo GAZEBO_ARGS="--jpeg-quality 50 --relay-port 18768 --data-dir data/gazebo-registration"
```

This is explicitly JPEG 50 at 960×720, native 10 Hz camera configuration and a
remote-only app. It starts no AI worker. The default JPEG quality remains 80;
there is no automatic compression fallback. `GAZEBO_ARGS` passes explicit CLI
arguments through the existing managed launcher. Port 18768 avoids the retained
older user-created container on 18767; select ports explicitly on another host.
The source image/model setup is the existing Gazebo profile. No new APK is needed:
the wrapper loads the current host console. Enter the new session root HTTPS URL
and pair with its terminal code. Neither credentials nor temporary URLs belong
in public reports.

Drive now shows held input, HOST acceptance, ADAPTER ACK for the same host drive
sequence, measured simulator shift, displayed-frame event FPS, request-bounded
image age and input-to-ACK reply. An ACK may trail a newly accepted sequence;
`Pending` is explicit. Stopped sessions show historical labels, never imply a
prior ACK applies to a new input. The failure band is above the camera, so it
cannot push Arm/Stop outside short landscape viewports. Recovery always requires
explicit Arm after a fault. Another owner's session disables Arm.

Open **Control diagnostics** (the activity icon by the stage strip) for stage
durations and **Export control diagnostics**. Opening Health follows the existing
Stop behavior. `/api/control-diagnostics` is authenticated and exports bounded
traces, client-reported durations/cadence, rejection counters and a read-only
runtime/motion snapshot. It contains no authority epochs. Client reports do not
establish model quality or independently verified physical outcomes.
