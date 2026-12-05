# Drive and monitoring across two Scout views

Host the ordinary single-robot Compose deployment with its original
Hiwonder SDK and Gazebo runtime. Pair two independent Chromium processes
on the same operator origin. A separate browser process keeps an action
in the observing view from blurring the held button in the driving view.

1. Arm in the first view. Once the original SDK and Gazebo confirm motion,
   sign out from the independently paired observer. Confirm its session
   now returns HTTP 401 while the first view keeps the same drive grant
   and SDK session. Stop and pair the observer again.
2. In the first view, Arm and hold Forward. Observe actual Gazebo
   displacement, the nonzero host command and advancing original SDK
   counters. While the first view holds Forward, open Source in the
   second view, open the disabled registration workspace, and close
   that browser. Verify that these actions preserve the first view's
   lease and that the robot continues moving in the same SDK session.
   Record any unexpected zero, with the host's reason.
3. Reopen the second view. While the first view holds Forward again,
   press the visible global STOP from the second view. Require a fresh SDK
   zero acknowledgement and explicit Arm for further motion in either view.
   Repeat with the STOP inside Telemetry and first verify that opening the
   dialog itself preserves movement.
   Repeat with only the observing browser's WebSocket uplink interrupted.
   Keep that socket open, preserve real downstream status and camera frames,
   and leave its HTTP connection and the driving browser's link available.
   Use the same visible STOP while the other browser still holds Forward.
   Require a real HTTP stop request, a new original SDK zero and no resumed
   motion from the held input. Retain the first divergent state if STOP has
   not reached the robot.
   Then retain a genuine Arm message from the observing browser. Use STOP,
   wait for its fresh zero, and deliver the unchanged Arm from that socket.
   Record the host response and check that it grants no motion authority.
   Compare the issuance status and the host snapshot after rejection to
   confirm the challenge would still be within its configured time window.
4. Arm the first view again and hold until actual movement. Kill only its
   owned Chromium process while Forward is held. The second view must
   observe a fresh zero and closure of the driver's lease with reason
   `operator_disconnected`. Explicitly Arm in that view, move and stop.
5. Leave a separately paired monitor open. Open a sibling tab sharing the
   current driver's pairing and sign out from the sibling while the driver
   holds Forward. Require a new SDK zero and pairing on both revoked
   tabs. The independent monitor must keep its authorized camera.

Save the first divergent screen, painted state, host ACK and SDK counters.
The test changes the actual browser lifetime, not the state supplied by the
host. This charter verifies motion and stop acknowledgement in Gazebo.
Stopping distance and physical acceptance have separate charters.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 SCOUT_OPERATOR_PORT=18671 SCOUT_ADMIN_PORT=18672 \
  bash tests/acceptance/compose/run.sh control-ownership
```
