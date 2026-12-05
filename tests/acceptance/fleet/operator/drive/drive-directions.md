# Drive with Reverse, turns and the touch joystick

Pair Chromium with the hosted Fleet and select Alpha. Use original
Hiwonder SDK commands and read the measured Gazebo pose independently
from the browser's input highlight. Keep Bravo and Charlie in the
original camera and SDK sessions. This charter covers software input
and simulated motion.

1. Hold Reverse at the selectable 16 cm/s setting until the SDK command
   advances and the body has traveled more than 1 cm backward from its
   starting heading. Release the pointer and observe the next zero ACK.
2. Hold Space on Turn left. Require an accepted positive yaw command and
   at least 0.05 rad of measured positive rotation. Release Space and
   observe zero. Measure wrapped yaw so crossing ±π cannot look like a
   change of turn direction.
3. Focus global STOP, then hold Turn right with the mouse. Observe rotation
   of at least 0.05 rad in the opposite direction. Activate STOP by
   keyboard while the pointer is held. Verify zero and disarm before
   lifting the pointer. Verify lifting it cannot reauthorize motion.
4. Open an 844 × 390 Chromium context with touch enabled. Select Joystick
   and hold an upper-left diagonal with a genuine Chromium touch event.
   Observe the original SDK accepting both forward and yaw and measure
   both components in Gazebo. Cancel the touch through Chromium and
   observe zero. Keep browser input emulation distinct from phone tests.

For each gesture record the actual host command, original SDK count and
measured pose. Measure the existing 500 ms endpoint from the last
pre-ACK native sample to the first sample at or after ACK + 500 ms.
Retain the 1 cm planar endpoint as the diagnostic bound for these
additional directions. Report angular excursion separately. A missing
precondition or pose window fails the journey explicitly. Check the
peers for advancing camera frames and unchanged original command counts.

The Gazebo operator profile keeps Arm and sends neutral commands after
release to preserve its browser lease. Verify receipt from the host and
the original SDK's transition to zero. During the following neutral
window the host can acknowledge further neutral messages, while the
SDK's motion command and zero callback counts remain stable. Global
STOP must still disarm and acknowledge zero even while a direction
button is held.

For global STOP, verify one SDK stop callback across successful halt
admission and the ordinary end of its relay connection. Losing an
armed relay connection before a validated halt must still request
zero. A neutral command from a still-armed client retains that
disconnect protection.

```bash
SCOUT_OPERATOR_PORT=18581 SCOUT_ADMIN_PORT=18584 \
  python3 tests/acceptance/fleet/matrix.py drive-directions
```
