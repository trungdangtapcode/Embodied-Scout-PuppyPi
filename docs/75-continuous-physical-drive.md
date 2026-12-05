# Continuous manual Drive on PuppyPi

The November 26 physical trial exercised Scout in Windows Edge through the
private Pi-local console. The operator observed movement. The log records
two independent failures of sustained operation. A gap of 741 ms between
control updates caused the 450 ms lease to expire while the input was neutral.
A later continuous reverse gesture hit the one-second commissioning cutoff
while the relay was receiving fresh commands. See the [paired trial evidence](74-pi-local-browser.md#november-26-operator-trial-physical-movement-and-two-lockouts).

## Source inspection

- Hiwonder documents Normal remote control in its [PuppyPi manual](https://wiki.hiwonder.com/projects/PuppyPi/en/latest/docs/2.Quick_User_Experience.html).
  The downloaded manual is in `runs/2026-11-26-drive-deadman/hiwonder-control.html`
  (SHA-256 `2ed7699a0b4c2310709ab22c16eb38dabd6e9ec9dbd7fe8f0775a6a6268c3f6e`).
  The signed WonderPi 6.0.4 APK inspection recorded in the [runbook](74-pi-local-browser.md#wonderpi-normal-drive-profile)
  establishes a nominal 50 ms joystick timer and a separate zero publication
  on release. Scout continues to invoke the installed `go_home` service and
  publish `puppy_control/Velocity` to `/puppy_control/velocity/autogait`.
- ROS 1 [`teleop_twist_joy`](https://github.com/ros-teleop/teleop_twist_joy/blob/7354bbeacd274665145f55c8b9f9937c0d9efadf/src/teleop_twist_joy.cpp)
  emits one zero when the enable button is released. ROS 1
  [`diff_drive_controller`](https://github.com/ros-controls/ros_controllers/blob/c2348e85abf35cf33cf654a84d61db206abe9a73/diff_drive_controller/src/diff_drive_controller.cpp)
  independently zeros stale velocity input. Both BSD repositories were cloned
  into `.upstream/teleop-twist-joy-ros1/` and `.upstream/ros-controllers-noetic/`.
  These illustrate the input and actuator responsibilities. Both ROS packages
  target interfaces different from PuppyPi and are design references. The
  supported path executes the installed Hiwonder controller directly.

## Drive contract

Continuous Drive is an explicit paired host/ROS 1 relay policy for the WonderPi
Normal profile. Commissioning remains the bounded default for existing commands.
The selected policy must match the relay camera metadata before Arm. Speed,
original gait and zero preflight retain their existing profile values.

| State or input | Behavior |
| --- | --- |
| Arm on a fresh displayed frame | Own a single browser session at zero velocity. A gap in idle updates cannot expire a motion lease that has not started. |
| Press and hold | Send the current intent immediately when possible, then refresh it every 80 ms independently of status arrival. Use the most recent host challenge and the actual displayed frame. |
| Release or cancel | Send ordered zero immediately. Zero needs the current owner's epoch and a higher sequence. It does not need fresh imagery. The worker sends the zero before applying a later nonzero gesture. The same connected operator remains armed. |
| Stop, disconnect, failed physical transport, or expired active lease | Revoke authority and request zero. A subsequent Arm waits for zero acknowledgment. No automatic rearm or nonzero replay. |
| Relay watchdog expiry | Publish zero and retire the expired command connection. Require recovery and fresh Arm before motion. |

The active host lease stays 450 ms, the nonzero relay ACK deadline stays 250 ms,
and the independent relay watchdog stays 300 ms. Continuous nonzero commands
also need a host challenge no older than the 450 ms lease. This prevents a
delayed first command from starting after an idle network stall. Arm retains
its configured challenge and displayed-image windows. Challenge age and the
lease use the Pi monotonic clock. Image age does not stand in for command age.

The browser keeps one current input and skips repeat sends if WebSocket bytes
are already pending. It does not catch up missed ticks. An ordered release may
follow a pending command. The host keeps one current command and one pending
zero acknowledgment, with one relay call in flight. An expired lease discards
queued intent. A network gap beyond the active budget can still require Arm.

## Acceptance

Verify idle beyond a lease, a hold past one second, release while status or
images are delayed, a second gesture after release, stale and out-of-order
commands, Stop, and reconnect with no automatic resume. Test relay watchdog
expiry independently of the host. Retain commissioning limit and profile
mismatch regressions. Verify the real Pi's source, fresh camera and zero ACK
before operator motion. Physical travel, release stopping and prolonged remote
operation require observation on the floor.

## Deployment and verification

Use `--wonderpi-normal --continuous-drive` on the host console and the ROS 1
relay manager. Keep the physical console's `--allow-motion --prepare-relay`
and the relay's `--allow-motion` for an authorized floor trial. The relay
starts with `go_home` and binds to loopback. Omit `--continuous-drive` from
both processes to select the existing commissioning policy again.

On November 26, the packaged frontend and Python artifacts were checksummed
and deployed to the existing Pi-local console on `127.0.0.1:18082`. The same
Library and pairing code were retained. The restart invalidated old session
cookies. The active host and ROS 1 relay both reported continuous Drive. The
paired Chromium check through the private SSH forward exercised the real
deployed app, live RGB and the installed Hiwonder ROS 1 relay. It held Arm
at zero for 3.1 seconds, sent no movement packet, and got a fresh zero ACK
after clicking Stop. This establishes stationary control-path execution.

The separate Chromium test used the packaged UI and real Scout API against a
disposable synthetic runtime. It stayed armed at neutral for 2.7 seconds,
held Forward for about 1.44 seconds, sent three updates during a 225 ms status
gap and observed zero ACK 25 ms after release while staying armed. Losing
active motion updates caused zero and disarm. Restoring delivery did not
resume movement. These durations are software measurements. The focused
Python suite also covers zero-before-reversal, 1-second commissioning
behavior and retirement of an expired continuous relay connection.

A second Chromium run on the same fixture injected 160 ms in each WebSocket
direction and a separate 750 ms gap in status delivery during neutral idle.
It stayed armed at idle, then retained forward motion through nine samples
spaced 350 ms apart and acknowledged release while staying armed. The
regular browser suite passed all 82 cases with the deployed bundle.

The deployment receipt, bundle hashes and measurements are in ignored
`runs/2026-11-26-drive-deadman/`.

## Follow-up: late Edge packets on the physical route

The post-change Windows Edge trial reached the installed autogait adapter with
16 cm/s Forward, zero release, and -16 cm/s Reverse. The trial still failed
sustained interactive control. Two commands were rejected as `STALE_CONTROL`
with challenge ages of **1,502 ms** and **1,124 ms**, against the **450 ms**
motion-admission window. The first was sequence 1 of its Arm session. The
second was sequence 14. The first stale command was therefore already too
old to start the gesture. A later Arm also encountered `command_expired`
during the reverse gesture. The relay acknowledged the delivered commands and
published zero. Body displacement and stopping time were not instrumented.

Subsequent packets reached the Pi after authority was revoked. The diagnostic
export contains 22 `NOT_CONTROLLER` rejections carrying `stale_command` and
six carrying `command_expired`. Those codes describe the result of earlier
revocation. Several received packets arrived within a few milliseconds of
one another. This proves burst delivery at the Pi but does not locate the
cause among browser scheduling, the forwarded path, and server delivery.
The displayed image age is a separate measurement. Compare a zero-only
control round trip over the original forward and a direct private LAN path,
each with the camera active and paused, before changing motion safety budgets.

The Drive banner now supports **Copy error**, preserves the first meaningful
fault when trailing packets are rejected, and can show the Pi's last
zero-acknowledged fault after reload. If the browser denies clipboard access,
the banner presents the selected report for manual copy. The plain-text
report contains the visible error and its remedy. Clipboard use follows the
[W3C Clipboard API](https://www.w3.org/TR/clipboard-apis/).

All 35 targeted Chromium tests passed, including clipboard writing and
manual selection after a simulated two-error sequence. A separate reload
regression verified copying the Pi-reported fault after re-entering Drive.
The software bundle,
filtered Pi rejection log and browser test log are in
`runs/2026-11-26-drive-errors/`. The original diagnostic export remains in
`runs/2026-11-26-drive-deadman/operator-stale-control.json`. The Windows
physical trial counterexample remains open. Deployment of the frontend
update is pending because the reverse SSH port stopped returning the Pi's
SSH banner after diagnostics were collected.
