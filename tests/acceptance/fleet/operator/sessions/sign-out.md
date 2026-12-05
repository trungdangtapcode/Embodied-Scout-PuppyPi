# Sign out from a second Fleet tab

Host the Fleet Compose profile with three actual Gazebo robots and the
original Hiwonder SDK. Use the default operator session lifetime. Pair one
Chromium context for Drive and Settings, and a separate context for an
observer on Bravo. Keep the observer paired throughout the walk.

1. In Drive, visit Bravo and then Alpha to create a robot-to-robot browser
   history entry. Open Alpha in a second tab under the same pairing. Open
   Console settings in that tab and leave **Sign out this device** available.
2. In the Drive tab, explicitly Arm Alpha and hold Forward until a fresh
   Gazebo pose and an increasing original SDK counter show motion. Activate
   **Sign out this device** in the Settings tab before releasing Forward in
   Drive. Record the browser focus events, the actual logout response, the
   closing Drive socket, the new zero acknowledgement and the original SDK
   stop counter. A stop caused earlier by focus loss is a separate observed
   result and cannot establish a stop caused by revocation during motion.
3. Both tabs must return to pairing. The selected robot and its live
   camera must no longer be available in those tabs. The Drive tab should
   explain that pairing ended without guessing that the session expired.
   Use normal browser Back to Bravo and Forward to Alpha. Check both views and the actual
   session response. Record whether Chromium restored the prior document
   from its back/forward cache where the browser reports that information.
4. Verify the independent observer still sees Bravo's original advancing
   camera and retains its selected robot. Pair again from the Drive tab,
   confirm the new session has no robot selected, and explicitly select
   Alpha. It must await Arm. A fresh Arm, measured Forward and explicit
   STOP must work on the same simulator instance.

Save the first divergence and scoped teardown. Keep operator credentials
and control challenges out of screenshots, logs and structured artifacts.
Capture Alpha's camera/control snapshot before Arm and again on failure,
including bridge fault context and SDK timing when available. If Alpha is
already locked while publishing images, preserve that failure as the first
divergence. The sign-out action has not been exercised in that attempt.
SDK and bridge acknowledgements establish stage completion. This walk
does not measure the separate stopping-distance requirement.

## December 5 hosted repeats

In `runs/acceptance-fleet-7ed2fd7a987d/`, Alpha had live Gazebo RGB but
reported a controller timeout and disabled Arm. The first run failed
before holding Forward. `sign-out-failure.png` preserves the locked Drive
view. `health-before-teardown.log` records `response_received_late` after
53.6 ms against the 50 ms SDK deadline. Alpha's Gazebo service reported
unhealthy while the SDK process and both peer pairs remained healthy.
The health probe retains the failure measurement, with no per-stage
scheduler trace for that request.

In `runs/acceptance-fleet-27b4e435886b/`, the same quota settings and
control limits ran with SDK timing diagnostics enabled. The pre-Arm
snapshots show a fresh Alpha camera and a ready controller. Alpha moved
2.09 cm before logout. The second tab received HTTP 200, the Drive socket
closed, and the same SDK's Stop counter rose to one. Bravo kept its camera
generation and advanced 20 frames. Back and Forward both returned HTTP 401
and showed pairing in document navigations. After re-pairing and explicit
Arm, Alpha moved 2.08 cm and an explicit Stop raised the counter to two.
Both attempts have successful owner teardown receipts. This repeat does
not identify the cause of the first controller timeout.
