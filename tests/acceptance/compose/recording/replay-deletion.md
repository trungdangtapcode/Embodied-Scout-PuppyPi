# Replay arrivals and deletion across two paired browsers

Start the single-robot Scout Compose deployment with Gazebo and the original
SDK. Pair two independent browser sessions and keep Drive disarmed.
Capture a live frame through Camera tools in the first browser. Open Replay
in the second browser and let it automatically open the only capture.

1. Hold delivery of one genuine recording-list response to the second
   browser after the server returns it. Save a new live capture from the
   first browser. The list read has a five-second deadline. The second
   browser should report the timeout, keep the selected image and export,
   and obtain the changed list without waiting for the old
   response. Release the old response and verify it cannot remove the
   new row. Download the earlier capture's export and verify its original
   bytes. Explicitly select the new capture, then return to the earlier
   one.
2. Open the earlier capture in the first browser and confirm its deletion. Let Scout
   commit the real DELETE and hold only its successful response at the
   browser boundary. Check that the deleted JPEG returns 404 while the
   other capture still returns its original bytes.
3. Select the surviving capture in the first tab and wait for the decoded
   image. Release the DELETE response and let both tabs receive the new
   listing. The first tab must keep its current image and export action.
   The other tab must move to the surviving capture after its selected
   recording disappears. Inspect and record both tabs even if one fails.
4. Delete the last capture through Replay. Both tabs must reach an empty
   list without stale source images or export actions. Observe disarmed
   authority and an advancing camera source in Drive.

Keep the target IDs, HTTP outcomes, original JPEG hash and screenshots.
Use only disposable captures from this run.

The original build failed the arrival step in
`runs/acceptance-matrix-otgrmdbd/`. The second browser received a list with
two recordings and changed both the decoded image and the export URL to
the new capture without a selection action. The failure screenshot and
the old and new recording IDs are preserved in its browser report in
`runs/acceptance-compose-fa0b9b071366/`.

The rebuilt application passed in `runs/acceptance-compose-efd3fa1c24c3/`
with a landscape viewer and a separate desktop Chromium operator. The
decoded image and export URL stayed on the first recording as the second
arrived. The actual browser download matched the original export's SHA-256.
The operator could explicitly select the new capture. Real deletion then
returned 404 for the removed image, both browsers reached the surviving
capture, and deleting that capture produced an empty list. The Drive camera
advanced while control stayed disarmed.

## Recording-list delivery stall

In the baseline `runs/acceptance-compose-705687a0c018/`, the withheld
response was a successful one-row listing. The first browser saved a second
Gazebo capture and retrieved its JPEG. The Replay browser still showed just
one row with no warning after the seven-second observation window. The
decoded earlier image and its export URL stayed available.

The recorded inventory now admits one read per mounted workspace with a
five-second deadline and no pending queue. On timeout, the cached inventory
remains visible with a warning. The next foreground interval can admit a
fresh read. Closing the workspace cancels the active read and prevents a
late update. Capture, Replay images and drive transport keep their existing
paths.

The fixed deployment in `runs/acceptance-compose-895f5ef27b21/` displayed
the timeout at 5,031 ms and showed both captures without the warning at
6,336 ms, while the earlier response was still withheld. Releasing that
response left both rows and kept the decoded image and export on the
selected capture. The browser export matched the original metadata digest.
Subsequent deletion returned HTTP 404 for the removed image and preserved
the surviving JPEG. Deleting the last capture cleared both views. The
original Gazebo stream advanced and Drive stayed disarmed.

```bash
bash tests/acceptance/compose/run.sh replay-deletion
```
