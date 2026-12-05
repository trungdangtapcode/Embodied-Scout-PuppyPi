# Recover a missing source image in Mind Palace

Pair with a hosted Fleet and save a real Alpha Gazebo camera frame. Register a
viewpoint and an episode. Run with the Memory worker stopped and provider
credentials removed.

In the disposable test archive, remove only the selected capture's JPEG bytes.
Open the saved capture from Camera tools. Mind Palace must identify the same
source, explain the unavailable image, and prevent submission. Restore the exact
bytes and use Retry image. Record the SHA-256 of the JPEG actually shown in Scout.

Remove the image again after it has decoded. Submit the capture once and observe
the real host rejection. Require the UI to check the same source again and keep
the submission locked until the image can be recovered. Verify both failures
leave the capture list and job queue empty.

Restore and retry, then explicitly submit the recovered capture. Verify the
queued job, original camera frame and capture IDs, saved evidence bytes, and
continued disarmed state. Restore the archive in teardown if the journey stops
during a fault. Retain screenshots and the response and image observations.

The December 5 Fleet run `runs/acceptance-fleet-c581f5c1bff4/` recorded
HTTP 404 and a disabled Submit button when the archived image was missing.
Removing the image after it had decoded produced a second HTTP 404 with
`RECORDING_IMAGE_NOT_FOUND` on Submit. Both recoveries displayed JPEG bytes
with the same SHA-256. The final explicit Submit returned HTTP 202 and
queued the recovered capture while Drive was disarmed. The matrix verified
the browser receipt and teardown.
