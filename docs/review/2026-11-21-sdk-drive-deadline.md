# Sustained Drive deadline investigation

Local browser Drive qualification **passed** after reproducing the
operator SDK timeout. The scope is local browser Drive through Gazebo, using the original
Hiwonder SDK and its original board pulse policy. This is the simulator gate,
independent of WonderPi commissioning on the physical Pi.

## Evidence and acceptance

- Run the existing Gazebo entry point with `hiwonder_sdk_qemu_v1`,
  `joystick-autogait` and `vendor_cad_v1`. Chromium sends actual Drive input
  with the velocity cap at 16 cm/s. Independent Gazebo ModelStates readings
  measure signed displacement and yaw.
- Hold Forward, Reverse, Turn left and Turn right repeatedly. Release must
  neutralize the command, and Stop must disarm with a receipt and settled
  robot pose. Re-arm after at least two minutes of live-camera idle and repeat.
  A longer idle observation must match or exceed the approximately 11-minute
  interval that preceded the operator failure on November 21.
- Preserve the existing 50 ms SDK RPC deadline, 80 ms freshness and simulation
  step limits, and the 300 ms worker watchdog. No replayed old motion, stale
  target republishing, callback substitution, pose corrections, or hidden
  recovery action. Test the loss path separately.
- The longer acceptance sequence requires the actual simulator and browser.
  The private worker-only probe measures timing and cannot qualify Drive.

## Reproduced failures

All diagnostics and initial receipts are in ignored
`runs/2026-11-21-sustained-drive/`.

| Candidate | Observed outcome |
| --- | --- |
| Existing framed JSON with timestamps and per-request data | First Forward timed out at 50.33 ms. In the matching guest trace, velocity callback and request setup took approximately 1.43 ms. Encoding and the subsequent send interval consumed approximately 14 ms each. |
| Omit coordinates and extra board diagnostics from the live target read | Passed the first Forward and two minutes idle. Timed out at 51.39 ms in the next hold. Guest read the header around 45.89 ms after request start. Another 9.68 ms elapsed before the payload parser completed, while the thread received 0.84 ms of CPU. Guest rejected the expired request before the callback. |
| Bounded single read when the frame is already buffered, retaining partial-read handling and the one-request protocol | Passed two minutes idle and seven completed holds, then timed out at 50.49 ms in a subsequent hold. Full-frame reads reduced measured header-to-payload work but did not eliminate the tail. |

Observed wall-time gaps span more than the actual CPU consumed by the transport
thread. That narrows the problem to scheduling or blocking during QEMU/Python
transport but does not identify a single lock or host-scheduler mechanism.
The container CPU quota counters were zero in the captured snapshots. Raising
the quota or treating the issue as a slow locomotion callback would be
unsupported by those traces.

The 45-second direct guest comparison completed 2,222 sample requests with a
1 ms requested CPython thread-switch interval. Its P99 was 26.21 ms and
maximum was 42.24 ms. The default-interval probe timed out after 1,801 requests
and about 37.6 seconds. A shorter ideal interpreter interval can improve access
for a competing transport thread. It does not guarantee service time or prove
that the GIL caused the original misses. The actual Gazebo/browser qualification
is still required.
[CPython 3.8 thread-switch semantics](https://docs.python.org/3.8/library/sys.html#sys.setswitchinterval)

## Candidate browser and recovery evidence

The 1 ms guest, compact live sample and bounded framing completed all 41
Chromium Drive holds in `switch1ms-report.json`, with 121.29 s of camera idle
after the initial hold. Both translation directions and both yaw directions
passed. The maximum successful RPC was 44.42 ms with the 50 ms deadline.

In the independent injected-loss run, pausing and unpausing the worker took
188.52 ms across the two Docker calls and the hold. A 50.17 ms bridge timeout
locked Drive. The same SDK session explicitly recovered from fresh zero without
replaying the held input. An explicit fresh Arm then produced 31.44 cm of
settled forward travel. Terminating the worker revoked Drive without removing
the camera or offering retry against a dead worker. A separate longer induced
pause tripped the 300 ms worker watchdog. Its latched
`SDK_HEARTBEAT_EXPIRED` correctly prevented transient recovery.

The release check uses the host's reported neutral command, so its latency
includes the browser polling period. Stop receipt establishes command
acceptance. Measured Gazebo settling is a separate check.

## Operational qualification

Session `20261121-051215-84c98db3` on port 18081 passed 41 browser holds,
including 40 after 726.61 s of idle camera monitoring. The release returned
neutral and Stop acknowledged in every trial. Forward settled travel ranged
from 21.59 to 31.02 cm at 16 cm/s for nominally 1.8 s holds. The final 550 ms
settling drift never exceeded 0.096 cm. No spontaneous SDK timeout, recovery
request or motion fault was recorded. The highest observed RPC was 39.23 ms
against the unchanged 50 ms deadline. The actual original SDK, board policy,
Gazebo physics and fresh camera were verified in the running session.

The tuned 1 ms interpreter interval is the default for the QEMU Autogait
worker. An independent fresh launch with the environment override removed
verified the effective interval and original SDK hash. The worker records
the interval at startup. The 323 Python tests, package build, and checks
passed. Temporary diagnostic containers were removed and the qualified
session stayed running, disarmed and ready for the operator. Detailed browser,
readiness and loss-injection artifacts are in
`runs/2026-11-21-sustained-drive/`. This is a bounded local-browser result.
Physical robot and Android qualification remain separate.
