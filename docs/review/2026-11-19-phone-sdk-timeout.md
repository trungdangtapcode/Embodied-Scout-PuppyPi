# Phone Drive fault after a native SDK deadline miss

Status **FAIL** on the user's Android trial. This record covers the original
Hiwonder Slow profile, original virtual board policy, vendor CAD geometry and
Gazebo camera in session `20261119-022203-3172c484`.

## Recorded sequence

| Local time (JST) | Evidence |
| --- | --- |
| 05:12:44.473 | Host granted manual authority from the Android WebView. |
| 05:12:47.362 | Host accepted the last recorded Forward intent at +2.16 cm/s. The last accepted heartbeat was sequence 31 and the matching adapter ACK took 2.55 ms. |
| 05:12:48.815 | The Gazebo bridge latched `LOCOMOTION_FAILED: ORIGINAL_SDK_FAILED: timed out`. The private Unix socket to the QEMU SDK has a 50 ms timeout. |
| 05:12:48.826 | Host revoked manual authority and recorded `command_connection_lost`. |
| 05:12:48.864 | One more phone drive reached the host. The frame was approximately 569 ms old against its 2.5 s limit. The reply was `NOT_CONTROLLER`. |

The guest recorded a broken pipe. Camera stayed available and the backend stayed
faulted. `NOT_CONTROLLER` was downstream of the bridge fault. The accepted
adapter ACK preceded the SDK failure and establishes command admission at the
adapter only. The logs do not establish whether the original stall came from
host scheduling, QEMU execution or a lock in the SDK/guest adapter. The maximum
successful RPC reported by the bridge was 44.68 ms. That statistic excludes the
failed request. Container CPU accounting later showed zero quota throttles, so
there is no evidence here for solving this by raising the CPU quota. This trace
explains one recorded lockout and cannot classify every interruption the user saw.

Run evidence is retained locally under ignored `runs/2026-11-19-phone-control/`.
The saved state, ordered events, app diagnostics and guest output establish the
fault chain. The preceding readiness check exercised pairing and a fresh image.
Its result did not establish sustained phone control.

## Drive presentation correction

When a fault status arrives, Drive drops local held input and any pending Arm,
and blocks Arm while the fault is present. The body of the alert states the
controller problem and current host action. Raw failure text and timing remain
in the disclosure. The subsequent rejected heartbeat no longer creates an
additional toast that tells the user to Arm. The camera and global Stop remain
available. The browser regression exercises this ordering with a synthetic
WebSocket fault and a held pointer through the normal Drive page. The repaired
bundle is built separately from the active app. The 667 px landscape screenshot
was inspected. The app build, 80 browser tests, eight frontend scheduler tests,
318 Python tests and project checks passed.

## Explicit recovery for simulation only

A private diagnostic used the actual original Slow SDK and board policy in a
separate QEMU worker. After one nonzero virtual command, the probe froze the
worker and received a timeout at 50.21 ms. The probe closed the expired socket,
unfroze the worker and opened a replacement. The same SDK session acknowledged zero. The
original command count stayed at 1 and Stop count increased from 0 to 2. This
demonstrates the SDK-level primitive for the induced transient case. It does not
show that the current latched Gazebo bridge can recover through Drive.

The requested revision adds an explicit **Recover controller** action for an
eligible SDK RPC timeout. The bridge keeps the original fault while recovering
and revokes the old epoch. Its simulator loop is the only SDK I/O owner. Drive
uses the existing authenticated recovery endpoint. The relay ACK means the
request was admitted. The bridge status reports the outcome independently.

The loop opens a new socket, verifies the original controller and board
identity and SDK session, and requires a new, fresh zero acknowledgement.
Neutral targets must reach the measured joints before readiness returns. One
attempt per latched failure, at most three seconds for neutral convergence,
with the existing 50 ms per RPC. A failed or ineligible recovery retains the
restart remedy. After success, motion requires a new Arm and new input. The
bridge now records which RPC stage timed out and the elapsed duration. The
three-second convergence budget applies to recovery only.

This revises the restart-only simulator fault contract in the
[SDK execution design](../69-vendor-sdk-gazebo-experiment.md) for eligible timeouts.
It does not change the separate physical relay recovery mechanism.

Actual local Chromium / Gazebo / original SDK run with a forced worker stall:

- Timeout after 50.25 ms reading the response header, host disarmed, camera
  source advanced. Clicking **Recover controller** cleared the bridge fault.
- Original SDK session stayed the same. Command count stayed at 4, Stop count
  increased from 2 to 5, and the result was disarmed with zero commanded speed.
- A separate explicit Arm and press produced +2.55 cm held / +2.36 cm net
  signed Gazebo travel, with release, STOP acknowledgement and no recorded fault.
- The next Arm after 120 seconds of healthy idle produced another spontaneous
  SDK timeout while moving. A separate normal-drive run also faulted. **Sustained
  driving remains FAIL.** Recovery reduces the impact of a transient timeout
  but does not yet meet the repeated-driving requirement. The combined script
  stopped before its terminal worker-exit check, which remains unverified here.

See `recovery-injected/result.json` and `recovery-qualification/result.json` in
the ignored run. The live simulator session was stopped when the user switched
to physical work. Actual-device acceptance is still pending.

QGroundControl also treats joystick link loss as a failure and PX4 explicitly
distinguishes detecting loss from the action after loss. These references inform
the operator interaction and do not supply PuppyPi's implementation.
[QGroundControl joystick guide](https://docs.qgroundcontrol.com/master/en/qgc-user-guide/setup_view/joystick.html)
and [PX4 manual-control loss](https://docs.px4.io/main/en/config/safety#manual-control-loss-failsafe).
