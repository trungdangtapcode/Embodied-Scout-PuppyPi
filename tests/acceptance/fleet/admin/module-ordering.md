# Fleet Modules during concurrent administration

Start the built Scout and separate Admin services with the original
three-Gazebo Fleet. Use two paired Admin browsers and an Operator
session to inspect the real Telemetry archive IDs. Keep Drive disarmed.

1. With Telemetry's details closed, verify its actual recording action
   fits at desktop, landscape and portrait widths. Stop Alpha recording
   from that collapsed row in the first Admin and delay the real action
   response. Wait until that tab observes Stopped through inventory.
   In the second Admin, start a replacement Alpha recording with
   details still closed. Verify the live Alpha camera advances within
   its original session and the previous archive remains available. Bring
   the first Admin to the foreground and allow one inventory interval and
   read deadline. Both tabs must observe Recording. Release the first tab's old Stop response.
   Check the status and available controls while the new writer runs.
2. Hold an actual Alpha module inventory read and switch the first Admin
   to Bravo. The open inventory and its controls must be visually and
   semantically attached to Bravo's row. Stop Bravo and release Alpha's
   delayed read. Confirm only Bravo stopped and switching back still
   shows Alpha recording. Restart Bravo and confirm its new archive ID.
3. Stop only the Scout service while Bravo's Modules still shows a good
   snapshot. Check that the retained snapshot reports its age or failed
   refresh and that its actions lock. Start Scout again and observe the
   same Admin tab regain current module data and working controls.
   The expanded Telemetry row must stay open. Reopen the existing
   sessions through the Operator API.
4. Hold an actual successful Alpha Stop recording reply, open Bravo's
   Modules, and then deliver Alpha's reply while its panel is closed.
   Bravo must keep its active archive and usable controls. Return to
   Alpha, require fresh inventory with Start recording available, and
   start a new archive. Preserve the completed Alpha archive and verify
   Bravo kept the same archive across the entire transition.

Delay actual service responses in Chromium and change real Compose
services. Preserve the first display divergence and the corresponding
archive records. Never create a replacement service response.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 bash tests/acceptance/fleet/run.sh module-ordering
```

## December 5 cross-panel result

In `runs/acceptance-fleet-f69b41094a11/`, Alpha's original Stop reply
was delivered while Bravo's panel was open. Bravo kept its active
recording and available controls. Reopening Alpha refreshed the stopped
state. A new recording got a different ID and the completed recording
remained in Alpha's history. The same run passed the two-admin ordering,
delayed inventory and Scout restart steps. The browser reported no
findings or page errors.

The standalone Admin built the same frontend bundle and passed the
actual archive quota scenario in `runs/acceptance-compose-a8a83c64da4a/`.
It retained the old archive, started a new archive and kept Live working
through the quota error and repeated retries.
