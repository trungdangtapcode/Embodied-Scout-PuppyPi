# Read actual Gazebo body motion during Drive and Stop

Pair Chromium with the hosted Fleet, select Alpha and open Drive in
landscape at 667 × 375. Use the deployed Gazebo camera, original Hiwonder
SDK, production browser and control socket.

1. Verify the body motion readout is visible with the camera and global
   STOP. Record the value and match its measurement ID to the actual
   WebSocket status received by the browser.
2. Arm and hold Turn right until the SDK command count increases and
   Gazebo reports a nonzero yaw rate. Compare the displayed linear speed
   and yaw rate with that status sample. Confirm the readout fits within
   the camera footer at the selected viewport.
3. Activate global STOP by keyboard while the pointer remains held.
   Verify disarm and a new original SDK zero receipt. With zero
   acknowledged, compare the live readout to a measurement received by
   Gazebo after the host's ACK. Preserve any observed nonzero yaw rate.
   Take a screenshot. Release the pointer and verify no motion resumes.
4. Hold back only status delivery on the disposable browser's existing
   socket. Leave the host and Gazebo running. Verify the browser replaces
   the expired reading with an unavailable state. Keep one genuine
   post-ACK status containing a fresh host motion observation and record
   the time it reached the fault-injection boundary. Deliver its exact
   bytes after that observation's whole age budget has elapsed. The UI
   must stay unavailable, with no paint of the expired sample. Resume the
   original status stream and verify current values return while disarmed.

This journey verifies presentation of measured motion, age and recovery.
Keep the existing physical-displacement and around-ACK endpoint verdicts
in the separate Drive loss and directions journeys.

## Transport age design

The existing host motion-age limit includes the robot-to-host leg.
For display, carry its expiry on the Scout host's monotonic clock. Use
the existing JPEG request to translate that deadline conservatively.
The request started in the browser before the host sent its header, so
the browser expiry is no later than its request start plus the interval
between the host header and the host motion expiry. This includes
delivery delay without comparing the phone and host wall clocks. Use
only timing from a painted frame on the current camera session. Missing
or expired timing shows the existing unavailable state.

The readout adds no requests or status backlog. This translation is
limited to the existing motion and camera freshness windows. Its timing
is diagnostic and never participates in Arm, Stop, command dispatch or
the native stopping-distance gates.

## Original failure

The host marked the reserved observation fresh when it was 93 ms old.
The browser showed **Body motion unavailable** during the interruption.
After the held response was delivered 811 ms later, the old observation
appeared again in the DOM even though the host budget was 500 ms. The
real SDK had already acknowledged zero. The old frontend had started
its display deadline from the WebSocket receive event.
[Browser evidence](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-c9227e3fed75/drive-motion-readout.json)

## Hosted repeat

The updated 667 × 375 Chromium run paired, turned Alpha and observed the
original SDK acknowledge zero. Drive independently displayed a fresh
post-ACK body sample of 6.5 cm/s and −19.7°/s. The held status was fresh
at 96 ms at the server boundary and arrived at the browser after a
further 871 ms. No element painted its motion sample ID. The readout
stayed unavailable until current statuses resumed, then displayed
0.0 cm/s and 0.0°/s with Drive still disarmed. The SDK command count
stayed fixed after Stop.
[Browser evidence](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-e99a32ef2b1f/drive-motion-readout.json)
[Independent motion after ACK](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-e99a32ef2b1f/drive-post-ack-body-motion.png)
[Unavailable readout](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-e99a32ef2b1f/drive-body-motion-unavailable.png)

The default Drive-loss scenario passed all four windows. The expanded
16 cm/s sweep completed all eight and failed the original distance gate.
The +95 ms browser-loss case measured 1.50 cm from native pose and
1.70 cm through the relay. Two other relay windows also exceeded 1 cm.
The largest gap in the eight native windows was 32.9 ms, below the
existing 50 ms coverage limit. These are Gazebo measurements.
[Default sweep](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-e6f6c3ebb3d5/drive-loss-results.json)
[Expanded sweep](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-ea2ed66453f6/drive-loss-results.json)
[Cleanup verification](../../../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-a5j6ircr/cleanup-verification.json)
