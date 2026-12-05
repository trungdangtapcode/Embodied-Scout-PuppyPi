# Fleet landscape workspace walk

Use the current built operator UI and the actual Gazebo camera on Alpha in
the Fleet Compose deployment. Walk at 1280 × 720, 1024 × 576, 900 × 420 and
667 × 375 with touch enabled in Chromium and Firefox, each in its own deployment.
Retain Android shell coverage as a separate case. Inspect browser differences in
form controls, keyboard focus, image layout and navigation.

1. Pair, select Alpha and inspect Drive and its Source dialog. The global
   Stop and Drive Arm controls must fit and accept input without scrolling
   the window. The camera must render the complete aspect ratio of an
   identified Alpha frame. Close the dialog with Escape and verify focus
   returns to its trigger. Measure the selected live robot label against the
   text area of its Fleet picker. The full selected label must fit beside the
   global Stop at all four tested Drive viewports.
2. Open Observe and take a real camera capture. Walk Track target, Compare
   objects and Phone camera. Show the selected host profile's unavailable
   states and keep a route back to Camera. No model inference or phone sensor
   input is required in this profile.
   In the top bar, check that the workspace tools are discoverable without
   scrolling partially clipped labels. A compact picker must expose every
   complete tool name and fit next to the current robot and global Stop.
3. Visit the Missions tabs and Memory tabs. Open the recorded capture in
   Replay. Record the decoded image rectangle and whether its actions can
   be reached by scrolling the detail pane. Verify Stop and workspace
   navigation remain visible and hit-testable throughout.
4. Go back to Drive. Check the original Alpha source still paints and the
   robot remains disarmed. Exercise a delayed real JPEG on reopen and
   observe whether an old or absent image can enable Arm.

Record viewport, element rectangles, image dimensions, scroll owners and
screenshots for the key transitions. Save the first product divergence
before fixing it. This qualifies the browser layout and actual Gazebo
camera/capture workflow within the tested viewports.

The December 5 Firefox baseline `runs/acceptance-fleet-d63ee69e0fde/`
completed all four existing walks. The saved Drive screenshots at 667 px
and 900 px show a truncated Fleet label even though the top bar has room.
The revised Drive walk measures the visible selected option against the
picker's available text width. It retains the existing Stop, image and
workspace-tool checks.

The rebuilt Chromium and Firefox journeys passed at all four widths in
`runs/acceptance-fleet-c82c857949bd/` and `runs/acceptance-fleet-e9c37bcd2700/`.
At 667 and 900 px the selected `PuppyPi Alpha · Live` label measured
123.00 px in Chromium and 125.67 px in Firefox. Each picker supplied
132 px of text area. Drive kept the global Stop in its visible and
hit-testable area, and the existing camera and tool journeys completed.
The new `667-drive.png` screenshots show the full label. The matrix
verified each case's deployment, report and teardown.
