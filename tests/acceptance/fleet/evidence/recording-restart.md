# Record a Fleet camera outage during Admin Stop and Start

Pair Scout and Admin in independent Chromium contexts on the three-robot
Fleet. Use Bravo's actual Gazebo camera and the original Hiwonder SDK.

1. Start a recording from Bravo's Camera tools and wait for stored images
   from the current source. Retain one saved image and its hash.
2. Stop Bravo from Admin. Verify the correlated SDK zero receipt, leave
   the recording open and wait for several samples after Scout reports
   the camera is disconnected. Check that Drive and Capture are locked.
   Samples during the outage must record a camera gap without attaching
   the previous source frame or losing the active recording.
3. Start Bravo from Admin. Verify a new camera and SDK session, with
   Drive disarmed. Alpha and Charlie must keep their camera sessions and
   advance their frames. Explicitly Arm Bravo, record measured Forward
   travel, then confirm a new STOP acknowledgement.
4. Finish the same recording. Scrub before, during and after the outage
   in Replay. The before and after samples display their matching saved
   JPEG. The gap shows its reason with no image. The scrubber must stay
   on the same row through both transitions at desktop and 844 × 390.
   Verify that the gap cannot
   be retrieved as a JPEG and that the browser export retains the gap and
   both source identities. Compare the first image hash.

Preserve the original report even if the outage sample incorrectly
replays the last JPEG. This charter uses real lifecycle actions and
recording files. The test does not inject a frame, response or recording
row.

```bash
python3 tests/acceptance/matrix.py --suite fleet recording-restart
```

## Observed failure and repair

In `runs/acceptance-fleet-224b51e6b110/`, Scout reported Bravo
disconnected while its recorder added 95 samples with the same previous
frame ID. The last copied reference was already 19.16 seconds old.
Replay displayed the old JPEG at an outage ordinal, and the image
endpoint returned 200. The original recording export and both browser
screenshots are retained.

The recorder now checks connectivity under the runtime lock before
reading the cached image. It writes a `CAMERA_DISCONNECTED` sample with
the original recording ordinal and accepted events. The session remains
open and the first new source frame after reconnect enters the same
recording. Saved JPEGs and exact Capture reads retain their existing
paths.

The first repair run `runs/acceptance-fleet-45da8760ef38/` showed the
explicit gap and returned the actual 404 with
`RECORDING_IMAGE_NOT_FOUND`. Its test had incorrectly expected 422.
The run also measured the scrubber moving 371.61 pixels when the image
disappeared. Replay now reserves the same viewport for the image,
loading, retry and gap states.

The final hosted run `runs/acceptance-fleet-1bab3837877a/` passed. The
SQLite record contained 99 explicit gap samples and saved images from
both real Gazebo source sessions. The sample image endpoint returned
404 during the gap. The scrubber showed a 0 px offset change between
the before, gap and after samples at both tested viewport sizes.
Alpha and Charlie kept their original and advancing camera sources.
Bravo required a new Arm, moved 2.10 cm in Gazebo and returned to zero
with an acknowledged STOP.
[Landscape screenshot](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-1bab3837877a/recording-restart-gap-landscape.png)
[Archived sample comparison](../../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-680wch91/recording-comparison.json)

The same build passed Fleet Replay with an actual SQLite writer lock and
the one-robot Compose source-image retry. All six deployments released
their owned Docker resources, management sockets and loopback listeners.
[Cleanup verification](../../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-680wch91/cleanup-verification.json)
