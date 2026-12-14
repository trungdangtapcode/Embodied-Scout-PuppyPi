# Fleet checklist evidence and report export

Run the published Scout operator console against the original Gazebo and
Hiwonder SDK Fleet. Keep Drive disarmed. Treat test names and locations as
operator assertions. Record the actual painted source and stored bytes.

1. On Alpha, use a crop of the displayed Gazebo block as an operator-uploaded
   Library reference. Create a checklist in Missions and assess before
   recording any observation. The report must show Unknown and identify its
   displayed image as a reference.
2. Record a clear Present assertion at the expected station, then assess.
   Compare the selected observation, stored image digest and camera session.
   Wait for a later camera frame, mark its visibility Obstructed as a test
   operator input, and assess again.
   The historical Report selector must still show the previous Pass.
3. Download the selected Pass report from the UI. Read its ZIP, compare
   its evidence hashes and confirm it contains the same recorded assessment.
   Inspect both this report and the earlier reference-only report at
   1440 × 900, 900 × 420, 667 × 375 and 390 × 844. Scroll the actual
   findings into view.
   Verify image decode, whole-image presentation, a thumbnail at least
   64 CSS pixels wide, and separate bounds for the image, caption,
   item text and verdict. Use hit testing after scrolling to verify
   that each part of the finding is on top. On portrait, scroll to the
   Capture & record action and verify it is reachable as well. Restore
   the desktop viewport, switch to Bravo, and return to Alpha to reopen
   the original report.
4. Reload on Alpha with real JPEG responses held before browser delivery.
   Open Checklists after the host reports a fresh frame. Try to capture
   while the image is still waiting. The button must stay disabled and no
   observation may be created. Verify the server also rejects an empty
   source ID. Release the real camera response and capture a fresh frame
   through the UI. Check the source ID and evidence provenance.

These checks cover the current recorded-assertion method. The report
does not perform learned visual inspection or command the robot.
The browser test uses `unzip` to inspect the downloaded report.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 bash tests/acceptance/fleet/run.sh checklists
```

## Original failure

On the hosted build before the layout repair, the 640 × 480 recording
kept its intrinsic width on desktop. Its right edge extended 532 CSS
pixels into the label's horizontal range. At 667 × 375 the fixed
36 × 36 image rule distorted that same recording. The reference crop
also shrank to 36 CSS pixels. The report ZIP still contained the
original saved image bytes. On the later visit to Bravo, the test
tried to click a responsive tab that was already selected and hidden
behind its native picker. The journey now checks the selected
Checklist view before attempting that action.
[Original report](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-f7378a163457/checklists.json)
[Desktop overlap](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-f7378a163457/desktop-recorded-finding.png)

The first layout repair separated the finding's columns. On portrait,
the Capture panel still covered the report. A hit-test repeat confirmed
that the image, caption, item name and verdict were behind the Capture
form in both report states. The portrait layout now stacks both panes
in one scroll region. Desktop and landscape use separate report and
Capture panes.
[Portrait overlap](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-9fc8a1e485d4/portrait-recorded-finding.png)

## Hosted repeat

The final Chromium run verified both the reference crop and the
saved 640 × 480 camera frame at all four viewports. The thumbnails
measured 72–148 CSS pixels wide and preserved the whole source.
Browser hit testing found the image, caption, item name and verdict
uncovered in all eight observations. On portrait, scrolling revealed
the full-width Capture action on the same page. The run also reopened
the historical Pass after switching to Bravo and back, matched the
downloaded image hash to the saved capture, and refused capture while
the browser was waiting for a real JPEG to paint. Delivering the JPEG
restored capture without arming Drive.
[Browser findings](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-a3dbb34d9ff0/checklists.json)
[Desktop](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-a3dbb34d9ff0/desktop-recorded-finding.png)
[Landscape](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-a3dbb34d9ff0/landscape-recorded-finding.png)
[Portrait report](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-a3dbb34d9ff0/portrait-recorded-finding.png)
[Portrait Capture](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-a3dbb34d9ff0/portrait-capture-action.png)

The companion Fleet landscape walk completed 44 workspace views with
no findings. The disposable frontend suite passed 87 browser cases in
the final build. All six Fleet test deployments were removed, with
their Docker resources, management sockets and listeners checked after
teardown.
[Landscape run](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-b1f639cf4a20/landscape-results.json)
[Cleanup verification](../../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-5hl8e6sb/cleanup-verification.json)
