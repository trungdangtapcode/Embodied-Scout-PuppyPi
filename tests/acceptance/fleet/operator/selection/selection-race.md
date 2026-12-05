# Fleet selection under competing browser requests

Pair once in the hosted product and open two Chromium tabs from the same
authorized browser context. Select Alpha and verify both route-scoped cameras.
Leave Drive disarmed. Use the visible robot picker throughout.

1. On one tab, choose Bravo. Hold the real selection response after the
   host commits it. On the second tab, choose Charlie using the previously
   displayed Alpha generation. The second request must fail safely and
   leave that tab on Alpha. Compare the visible picker, actual route, camera
   source and the host's selection. Preserve the rejected response and UI.
2. Deliver the original Bravo response and verify actual navigation. After
   the second tab receives the current fleet state, select Charlie again.
   Bravo's previous view remains read-only. Both cameras match their own
   routes and both controls stay disarmed.
3. Send several rapid sequential changes across all three targets. For
   every completed switch, inspect the newly decoded image, host generation,
   authority and route. Keep one tab open on the previous robot and verify
   it cannot use that stale view to arm. Check the host observed no movement.

Only selection response timing is manipulated. Both selection requests and
all rendered images come from the actual Fleet deployment.

## Lost acknowledgement after a moving handoff

After the disarmed cases, select Alpha again, Arm explicitly and hold
Forward on the hosted Gazebo/Hiwonder path. Require a newer SDK command
and measured forward displacement before choosing Bravo. Forward the
actual selection POST, receive the host response, and withhold it from
the initiating tab. Observe the committed generation and the correlated
zero acknowledgement for Alpha. Bravo should remain disarmed. The old
tab stays on Alpha until the user opens the confirmed selection.

After the selection request deadline, confirm the picker becomes usable
and explains that the switch response is unconfirmed. Once the live Fleet
inventory has the newer generation, use the visible action to open the
host-selected robot. Opening the route must issue no second selection
POST. Release the old response and verify that the new view stays on
Bravo with Bravo's decoded camera and no motion authority until explicit
Arm. Preserve the original response, UI and motion observations.

Then drop a separate Charlie selection before it reaches Scout. The UI
must keep the Bravo route and usable picker, without offering a committed
switch or sending another POST. A later explicit Charlie selection must
work and open its own camera while disarmed.

The baseline `runs/acceptance-fleet-d71fb56b044e/` observed real Alpha
motion followed by the host's correlated zero and committed Bravo
generation. The old Alpha picker was still disabled after eight seconds
without the reply. Its feedback misattributed the switch to another tab
and offered no way to open the committed target. The browser now bounds
the selection response to five seconds. The host's one-second Stop
check remains independent. For an unconfirmed response, the current
inventory must show a newer generation before Scout offers navigation
to the selected robot. The action opens the read-only or disarmed view
through the usual route; it does not submit a second selection.

The repeat `runs/acceptance-fleet-8c5c50ee3b08/` passed in Chromium at
900 × 420. Alpha moved 0.70 cm before the handoff and its original SDK
motion counter advanced from 0 to 3. The host acknowledged zero and
committed Bravo while the browser still showed Alpha. The recovery
action fit inside the viewport, opened Bravo's decoded camera, and left
Bravo disarmed with no new SDK motion commands. Scout received one
selection POST for that switch. Dropping the next request before Scout
received it left Bravo selected. An explicit retry opened Charlie's
decoded camera with Drive disarmed. See `selection-race-results.json`,
`unconfirmed-handoff.png`, and `bravo-after-lost-response.png` in the run.

```bash
python3 tests/acceptance/fleet/matrix.py selection-race
```
