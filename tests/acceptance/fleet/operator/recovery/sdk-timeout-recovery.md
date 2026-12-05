# Recover Drive after an SDK timeout

Use the disposable three-robot Fleet deployment with the original Hiwonder
ARM SDK under QEMU and the Gazebo camera. Open Alpha Drive in paired
Chromium and record its camera and SDK session identities. Confirm fresh
Gazebo pose, then Arm and hold Forward until signed displacement and the
actual SDK command counter advance.

Pause only Alpha's original SDK process for 120 ms while Forward is held.
Resolve the process from the disposable Docker service and validate its
command line before sending signals. Resume it before the 300 ms guest
watchdog limit. Record the time bracket around signal submission.
The relay and camera should
remain available. Drive must expose the simulator timeout and lock motion,
and the relay must disarm. Record the exact failed SDK RPC deadline and
the displayed fault. Release the pointer. Use **Copy error** and check the
real browser clipboard for the fault and exact SDK RPC stage.

Use **Recover controller** in the browser. Confirm the existing SDK
session delivers a newer Stop receipt, Gazebo becomes ready, and the UI
offers explicit Arm. Check that no motion command was replayed during
recovery. If the last cached count differs from the recovered count, match
the exact timed-out RPC deadline to the guest trace. The original request
must have completed before its deadline and its observed result count must
account for the entire difference. Then Arm again, verify fresh signed displacement and a new SDK
command, release, and use the global **STOP** to verify a newer
acknowledgement. Confirm that Bravo and Charlie's cameras advanced without
changes in their SDK command counters.

Then explicitly arm and hold Forward again. Request a 450 ms pause of
the original SDK and record the observed bracket above the 300 ms
deadline so the watchdog can latch on resume. Click Recover
controller and verify the attempt fails with the watchdog reason visible
and the restart remedy. Arm must stay disabled while the original camera
advances. Record the terminal state and screenshot separately from the
transient recovery. Before starting a new pair, wait for a scheduled Docker
readiness probe. Record its exit code and verify that it reports the bridge
fault, the SDK receive stage and the same failed-recovery reason while the
camera is still fresh.

### Restart the faulted pair from Admin

After the failed same-session recovery, confirm that Alpha's original
Gazebo and SDK containers are both still running and that Drive is
disarmed. Pair a separate Admin browser context. Use the visible
**Start simulator** action on the **Controller fault** row and track the
accepted operation ID to a terminal result. Inspect the actual process
generations, camera source and SDK session. A successful recovery must
restart the faulted pair, clear the fault and confirm its initial zero
under the maintenance hold before enabling **Arm controls**. The old
camera source and old SDK session cannot qualify the new Drive.

Use a fresh Arm, measure forward motion and confirm STOP in the original
Operator tab. Verify that the independent Bravo and Charlie camera and
SDK sessions remain active without receiving movement commands. Record
actual Docker process starts, original SDK evidence, the terminal Admin
result and screenshots. Keep the short-pause same-session recovery branch
in the same journey.

The request reader and heartbeat worker can resume in either order.
A late packet or socket close must evaluate and latch the same overdue
heartbeat before changing the guest from moving to stopped. Otherwise
the independent watchdog can miss the expired motion. Keep the 300 ms
heartbeat and 50 ms RPC deadlines unchanged. Confirm that a short pause
still allows a zero-only recovery on the same SDK session.

The pause induces the real deadline through the normal browser, relay and
SDK path. The case measures software recovery and motion in Gazebo.
The Stop-distance measurement remains in the separate Drive loss charter.

```bash
PUPPYPI_SDK_RPC_TRACE=1 python3 tests/acceptance/fleet/matrix.py sdk-timeout-recovery
```

The December 5 repeat in `runs/acceptance-fleet-8440dbe8a478/` passed
with the shared browser clipboard helper. Chromium copied the actual
`response_header` fault at 51.2 ms against the 50 ms limit. The test
completed the same-session and Admin recovery stages with the original
SDK and a new explicit Drive cycle. The matrix verified the deployment,
browser report and teardown.

### Pause an already admitted SDK command

The later run `runs/acceptance-fleet-7f93a1c4c8f7/` failed the long-pause
recovery check. A new active sample had entered the request lock before
the 450.75 ms suspension. After resume it reached the snapshot 453.58 ms
after entering that lock. The guest's reply hit a broken pipe. Scout
unexpectedly recovered the same SDK session after issuing its zero check
and the Arm button became available again. The camera stayed current.
The failed browser report and matching guest trace are retained.

An in-flight call previously took its heartbeat timestamp after the
velocity callback returned. Anchor the refresh to admission under the
existing request lock. Check for expiry before returning a snapshot and
use the original zero callback to latch any expired active heartbeat.
The guest trace now brackets the original velocity call as well. Keep
both existing deadlines and the requirement for an explicit new Arm.

The focused clock regression exercises the production admission logic
with a 120 ms and a 450 ms delay inside the velocity call. It verifies
that neither delay moves the admission timestamp. The longer delay must
latch `SDK_HEARTBEAT_EXPIRED` and call zero before returning an error.
Use the hosted journey to qualify this behavior with the actual SDK,
camera, relay recovery and browser controls.

The rebuilt deployment `runs/acceptance-fleet-65f09aa8c18b/` passed the
hosted recovery journey. A pause of at least 120.17 ms recovered through
the same SDK session and a fresh Arm. A pause of at least 450.04 ms
latched `SDK_HEARTBEAT_EXPIRED`, kept Drive locked with a current camera
and required Admin restart. The original operator tab then measured
5.48 cm of Forward travel and acknowledged Stop with a new SDK session.
In the long-pause trace the worker detected expiry on entering the request
lock before the velocity callback. The focused clock regression supplies
the exact in-callback case. The matrix verified the browser report and
teardown.

### Inject the pause at the original callback return boundary

Use the disposable Alpha guest wrapper to enter the previously missed
window on demand. The regular browser journey still does both Forward
gestures. For the long pause, the test arms a one-shot marker while the
second Forward input is held. The wrapper calls the actual Hiwonder
velocity callback, leaves a monotonic receipt and waits at a bounded
barrier before the adapter can resume its request. The host then uses
SIGSTOP, verifies the stopped process, waits 450 ms, and releases and
resumes it even when the assertion path fails. The normal guest module
still owns request handling, watchdog, zero and recovery.

The first targeted injection `runs/acceptance-fleet-8f57aa50ba68/`
reached the real callback boundary and produced the marker. A signal
sent by the guest itself did not stop its runtime process. The browser
did not claim a 450 ms pause. Teardown passed. The host-owned SIGSTOP
and bounded barrier establish when the intended interruption occurs.

Require the exact RPC match between the browser timeout, the injection
receipt and the guest trace. The SDK must have entered the velocity
callback before suspension, record its return after the deadline and
latch `SDK_HEARTBEAT_EXPIRED` before reading a new snapshot. Keep both
existing recovery branches and the Admin restart and motion checks.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 SCOUT_OPERATOR_PORT=19991 SCOUT_ADMIN_PORT=19994 \
  SCOUT_SDK_PAUSE_AFTER_VELOCITY=1 \
  bash tests/acceptance/fleet/run.sh sdk-timeout-recovery
```

The host-controlled injection `runs/acceptance-fleet-da7afa969b46/`
completed all thirteen browser stages. The short pause observed at least
120.67 ms and recovered on the original SDK session. The long pause used a
real original callback on a newly admitted 16 cm/s command. The host
observed the process stopped for at least 451.45 ms. The matched guest
request remained at the callback-return boundary for 469.58 ms from the
injection receipt to the request's next trace mark. It logged
`SDK_HEARTBEAT_EXPIRED` without entering the snapshot. Scout kept the live
camera and kept Drive locked. After Admin restarted the pair and the
operator explicitly armed, Alpha measured 5.36 cm of Forward travel and
acknowledged Stop. The launcher and independent resource check found no
remaining owned containers, networks, image tags, sockets or listeners.

After adding the diagnostic split layout and integer ROS interval
calculation, the ordinary combined-layout replay
`runs/acceptance-fleet-3dac8577be00/` passed all thirteen steps. The short
119.78 ms pause recovered on the same SDK session. The long 449.57 ms
pause kept Drive locked with `SDK_HEARTBEAT_EXPIRED` until Admin Start
established a new session. The browser then drove and acknowledged Stop.
The scoped launcher verified teardown.
