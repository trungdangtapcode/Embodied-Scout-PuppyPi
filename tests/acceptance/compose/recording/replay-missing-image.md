# Replay with one missing source image

Use the real Scout and Gazebo/Hiwonder SDK Compose deployment, disarmed.
Record actual rendered camera frames and finish the recording in Chromium.
While the recording is active, remove the blue cube from the disposable
Gazebo scene through its native ROS service. Wait for the recorded camera
image to change and then finish the recording. This provides two different
camera images while the robot stays disarmed and the recorder follows its
normal camera input path.

Confirm the scene change in the recorded pixels. The furnished-room blue
cube is the only strongly blue region in this camera view. Decode each
candidate JPEG and count pixels whose blue channel exceeds 50 and is
greater than 1.5 times each of the other two channels. After Gazebo's
acknowledged model deletion, use the first recorded frame with at most
one percent of the pre-deletion blue pixels. This allows isolated
compression pixels. Confirm distinct frame IDs and JPEG hashes. This is
a scene probe for the test with no application recognition result.

1. Select two distinct rendered frames in a finished recording. Save the
   later frame's original JPEG and digest outside the test database. Record
   the source frame IDs, earlier JPEG digest and exported metadata digest.
2. Simulate missing stored media by removing only the later frame's JPEG
   from the disposable recording database. Preserve its original metadata.
3. Open Replay and select the affected sample with the sample slider. Check
   the actual image response and visible result. The selected frame's
   metadata may still be inspected. Its image request must report missing
   media when no copy of that exact source frame is present.
4. Return to the earlier frame and confirm that image still decodes.
   Select the missing sample again, then restore its saved JPEG while
   Replay stays open. Use the image retry action without changing the
   recording or sample. Verify the decoded source, actual retry response,
   original metadata digest and restored JPEG digest. Check that Replay
   never acquired motion authority.
5. Leave and reopen Replay. Hold the first successful metadata response
   for the completed recording at the browser boundary. The selected row
   should show a loading status and reach a five-second request deadline
   with a Retry action. Retry in place while the earlier response is still
   withheld. Verify the actual response's recording ID, decoded source,
   restored JPEG checksum and export digest. Release the older response
   and check that it cannot reset the selected sample.
6. Hold one successful JPEG response during playback. The player must
   stay on the pending sample and stop at its read deadline. Retry and
   decode that sample, then select another sample before releasing the
   earlier response. The later selection must remain in view.
7. Save a real Capture and remove only its JPEG. Open that capture in
   Replay. Memory and Registration actions must remain disabled while the
   image is unavailable, and metadata export must stay reachable.
   Restore and retry the same JPEG. Open it in Memory and verify the
   source bytes and recording ID.

The test modifies only its own copy of the completed recorder database.
The deliberately removed image is a storage fault, with the actual camera,
browser, recording, image lookup and Replay view exercising normal paths.

The first catalog run reached a still scene with six unique camera IDs and
identical JPEG hashes in `runs/acceptance-compose-42d813387fe7/`. It stopped
before injecting an image fault. The scene change gives the charter a visible
difference to verify while preserving its original image and metadata checks.

## Recording detail stalled during reopen

The baseline in `runs/acceptance-compose-dd3cb7b0350a/` restored the
original JPEG and preserved the export. When Chromium withheld a successful
detail response during reopen, the recording row stayed selected and the
detail panel remained empty throughout the two-second loading check.

The corrected deployment in `runs/acceptance-compose-6aff85867998/` showed
the loading status and exposed Retry at the five-second request deadline.
Chromium observed the timeout at 5,459 ms. The operator retried the same
recording while its old response was withheld. The browser reopened the
restored source and verified its JPEG and metadata hashes. Releasing the
old response preserved the selected sample. This read has one active
request per mounted recording and no pending queue. Explicit retry or a
change of recording discards the earlier request.

The screenshot from that repeat still showed the blue cube in the restored
frame. A pixel count on the preserved recording confirmed 4,811 strongly
blue pixels in the selected JPEG. The earlier checksum comparison had
selected a frame before the visible scene change. This evidence remains
in the historical run.

The corrected charter passed in `runs/acceptance-compose-c19cc1c35095/`.
The adjoining samples contained 4,879 and zero strongly blue pixels,
respectively. The newer sample produced an actual HTTP 404 when its JPEG
was removed. After restoration the image and exported metadata matched
their original digests, including after retry and late response delivery.
Chromium observed the timeout at 5,425 ms. The final screenshot shows the
post-change scene and the selected frame ID.

## Source image retry without reopening Replay

With an original source JPEG restored, the baseline
`runs/acceptance-compose-870995e1ede9/` remained on its unavailable
state and issued no retry request. The reported 404 was genuine.
The recorder retained the selected sample's frame ID and metadata.

Replay now admits one selected source read with a five-second transfer
and decode deadline. Selection change or unmount cancels that read
and releases its decoded URL. Explicit retry reads the same archive
recording and ordinal. Playback waits for a pending image and stops
on an unavailable image. Metadata remains available during the fault.
The two Capture handoffs become available when that image decodes.

The intermediate harness runs exposed two independent measurement problems.
`runs/acceptance-compose-8235c013974e/` stopped at the scene check because
five strongly blue pixels remained after Gazebo confirmed the cube was
removed. The scene probe now checks the loss of the visible blue region
with the stated one-percent residual limit. In
`runs/acceptance-compose-1d2aca2aaf6e/` the restored image was already
visible while the browser response-body collector returned no bytes.
The repeat uses the actual browser response status and hashes the bytes
referenced by the decoded image. The host error code comes from its
independent HTTP read when the browser discards the error body.

The final hosted run in `runs/acceptance-compose-ca1403ebf5f3/` passed
the full charter. The missing JPEG returned 404 and in-place Retry
returned 200. The same sample was selected in the same document and
both the decoded JPEG and metadata retained their original SHA-256.
The browser observed the withheld source-image timeout after 5,452 ms.
Playback stayed on the pending sample, and the released older response
did not replace the later selection. A separate Capture with a missing
JPEG disabled both handoffs while metadata export remained available.
After restoration, Memory decoded the exact original Capture bytes.
The run preserved the screenshots and removed its Compose resources.

The hosted Replay deletion and Capture-to-Memory regressions passed in
`runs/acceptance-compose-e59e3b4452c4/` and
`runs/acceptance-fleet-f6840b823905/`. The final landscape walk completed
44 workspace and viewport combinations with zero findings in
`runs/acceptance-fleet-13dc2d8948f1/`. Each deployment's teardown
completed, with no owned container, network, image tag or listener left.
