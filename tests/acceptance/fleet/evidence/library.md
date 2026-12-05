# Fleet Library history, rename and archive

Use the published Scout operator console against the real Gazebo Fleet.
Keep Drive disarmed. Upload two operator-selected crops from Alpha's
painted camera, record two separately named observations in Missions,
and create a saved assessment for the first object.

Before the first successful save, submit two files in the same upload. Use
the original Blue crop and a deliberately truncated copy of that PNG. At a
900 × 420 landscape viewport, keep the active dialog open while the real
server rejects the batch. The error and Save action must fit together in
the viewport so the operator can act on the error.
Read the Alpha library to check that no partial object was created. Replace
the file selection with the original crop and retry without retyping its
name. Check that this creates one reference with the original decoded image.

Keep the upload confirmation visible and open Drive. At 900 × 420 and
667 × 375, check the same displayed source and the hit areas of Arm and
global Stop. Submit Stop from the compact view and observe its zero
acknowledgement. Return to Library while the confirmation is still visible.

For the second object, hold the successful upload response after the host
commits it. Close the original upload with Escape and open a new upload.
Release the old response. Its saved object must appear in the gallery while
the new dialog keeps its own unsaved name and file selection.

1. Rename the first object through its Library dialog and hold the
   actual PATCH response. Close that dialog and open the second
   object's history. Release the response after the second object's
   observation is visible. Its title, image and station must stay
   together. Returning to Library must show the saved new name.
2. Open the second object's history after interrupting delivery of its
   actual response. The error must appear inside the dialog and offer
   Retry. Retry in place and check the original observation.
3. Archive the renamed object using the native confirmation. It must
   leave the active Library, while its archived record, original photo
   and saved inspection remain available through their existing paths.
   Switch to Bravo and back to Alpha to verify the original saved
   report and the active gallery belong to Alpha.

During navigation, wait for the visible workspace control for the named
tool. Select the matching option if the responsive picker owns navigation.
The December 5 baseline `runs/acceptance-fleet-82db7c63c250/` already
showed Bravo's empty Library and its selected picker. The script timed out
clicking the hidden button while the responsive layout settled. Keep this
failure and repeat the complete browser journey through the visible control.

The visible-control change alone still failed in
`runs/acceptance-fleet-3ba85a261fc4/`. A separate Chromium session on the
running Fleet reproduced Bravo's transitional controls. Memory tools showed
the Library button in the first two observations, then changed to the
responsive picker for all six remaining observations. The picker had the
actual selected `Library` option. The trace is in
`runs/workspace-picker-review-2t4fLeDp/controls.json`. The journey now waits
for both the selected robot value and an enabled Fleet control after the
route changes. That waits for the rendered inventory state before opening
the next tool.

The repeat `runs/acceptance-fleet-166b868c48fe/` passed all seven stages.
After archiving Blue and returning from Bravo, Alpha restored its own
active gallery and saved assessment. The retained Blue photo matched the
original digest. A genuine malformed upload, late rename and failed history
delivery exercised their existing recovery paths. The catalog verified the
browser report and teardown in `runs/acceptance-matrix-gsggeym9/`.

The object names, groupings and station labels are operator inputs.
These checks compare actual application evidence and make no inference
or physical-motion claim.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 bash tests/acceptance/fleet/run.sh library
```
