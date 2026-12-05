# Start Fleet simulators from a cold deployment

Prepare three simulator profiles and launch Scout, Admin and the host
supervisor with zero simulator containers. This follows the documented Fleet
startup order. Keep Operator and Admin in independent Chromium sessions.

1. Pair in each UI, select offline Alpha and open Drive. Verify all targets
   show offline and Arm is disabled. An Admin Start must be available without
   an existing camera, SDK session or simulator container.
2. Start Alpha from Admin. Follow the actual supervisor operation and Scout's
   startup hold. Verify a new original SDK zero receipt, a fresh painted
   Gazebo frame and a disarmed Drive before holding Forward. Measure real
   signed Gazebo travel, release and confirm Stop. Capture a frame in Scout.
3. Start Bravo while Alpha stays live. Check both camera identities and
   confirm the initial operations reserve one and then two simulator pairs.
4. Stop Alpha from Admin and observe its disabled Drive, preserved capture
   and an unchanged advancing Bravo source. Start Alpha again. Verify a new
   camera and SDK incarnation, disarmed Drive and the original capture bytes.
5. Start Charlie and verify the three-pair reservation. Stop the running
   simulators through Admin before the launcher removes its Compose projects.
   Verify a zero receipt for each and an offline, disarmed operator view.

Keep the original operator tab, traces and the screenshots through all
transitions. Record the first failed step before changing the system.

```bash
python3 tests/acceptance/fleet/matrix.py fleet-cold-start
```

## Diagnose a failed simulator start in Admin

Run the same cold deployment with an intentionally unattainable camera age
limit in Alpha's disposable Gazebo profile. Use Admin **Start simulator** and
wait for the actual Compose readiness failure. Inspect the container's latest
health results to verify the cause independently of what Admin displays. Alpha's
original SDK and live Gazebo JPEG should remain available, while Drive stays
locked and the SDK receives no motion command. The Admin row must show the
readiness failure and the reason. In the original operator tab, verify the
maintenance notice explains why Drive is locked while the actual RGB image
advances. Exercise **Copy error** and compare the copied gateway diagnosis
with the live bridge readiness reason. Save operator and Admin screenshots.

Use **Stop simulator**, verify an original SDK zero receipt and then restore
the original profile. Start Alpha again from the same Admin tab and continue
the cold-start journey. Verify the error clears, the original Operator tab can
arm after zero on the new session, the maintenance notice disappears and
Alpha actually moves and stops.

```bash
python3 tests/acceptance/fleet/matrix.py simulator-startup-diagnostics
```

## Diagnose an inaccessible SDK startup socket

Before Admin Start, launch only the real Alpha SDK in the disposable
Compose project. Wait for a successful scheduled Docker healthcheck and
record the initial SDK session. Remove that project's socket pathname.
Keep the SDK process running so the kernel still lists its listener.
Wait for the ordinary Docker retry budget to report unhealthy.

Use Admin **Start simulator**. Verify that the SDK diagnostic appears
on the Alpha row, Gazebo has never started and Operator Drive remains
disarmed with no camera. Compare the visible reason to Docker's actual
failed probe. Leave the failed worker running and click **Start simulator**
again in the same Admin tab. Compare the old and new SDK process
incarnations. The retry must confirm zero in a new SDK session before
the original operator tab can arm. Continue the same motion, capture
and fleet lifecycle journey.

```bash
python3 tests/acceptance/fleet/matrix.py sdk-startup-diagnostics
```

## December 5 hosted repeats

The Gazebo readiness case `runs/acceptance-fleet-7bf5764281bb/` passed.
The real Docker probe rejected a camera sample aged 0.110245 seconds
against the independent test profile's deliberately unattainable age
limit. Drive stayed locked and copied the actual `camera_frame_expired`
diagnosis while the image remained visible. The original Operator tab
regained control after Admin stopped the unready pair, restored the
ordinary profile and received a fresh SDK zero. Explicit Drive then
moved Alpha 2.19 cm. The test retained a capture across restart and
completed the three-robot startup and shutdown sequence.

The SDK startup case `runs/acceptance-fleet-f20e3988cb2c/` also passed.
Docker reported the missing SDK socket while the old worker still existed.
Gazebo had been created and had never started. Operator had no camera
and stayed disarmed. Admin retry replaced the worker, received an original
SDK zero in a new session and allowed Alpha to move 2.06 cm after an
explicit Arm. The browser retained the capture through restart and the
case finished the original three-robot sequence. The catalog verifies
both startup reports and their teardown receipts.
