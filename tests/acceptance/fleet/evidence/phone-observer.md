# Phone Observer on hosted Fleet

Pair two independent Chromium contexts with the disposable Fleet host.
Use the regular Gazebo RGB path as the source of a short recorded clip
for Chromium's virtual camera. Preserve the native Charlie frame IDs and
JPEG hashes and label the clip as prerecorded. The installed phone
camera and cross-camera calibration have separate acceptance gates.

Before the live share, hold the browser's first successful session-start
response. The actual host should have reserved a session with no uploaded
frames. After the three-second request deadline, the sender should show
the timeout, stop its local media tracks and offer Share again. The viewer
should remain offline. Release the response and check that the timed-out
session never publishes. Wait for the host's five-second idle reservation
expiry, then explicitly start the ordinary live share with a fresh ID.

The baseline in `runs/acceptance-fleet-038345e9b1ad/` held a successful
HTTP 201 response from the real host. The sender's track remained live
and the timeout was absent after a 4.5-second observation. The corrected
build in `runs/acceptance-fleet-c75af3376b2f/` showed the timeout and
stopped the live track. The reserved session had no uploaded images.
Releasing its response did not start a publication. Explicit Share
after the reservation expired produced a different session and a
viewer JPEG that matched the actual uploaded bytes. The same run
passed the normal share, outage, Stop and robot-switch steps.

The publisher owns one active media stream, one start or upload
request and its local preview. Stop cancels the request and releases
the tracks. Start and upload have independent three-second request
deadlines inside that lifecycle. When a start response is lost, its
unpublished host reservation follows the existing five-second idle
expiry. Receiver status and preview presentation keep their own
lifecycle.

1. Open Alpha's Phone camera in both browsers. Start sharing from the
   camera browser. Compare the actual JPEG uploaded by that browser
   with the observed frame bytes served to the viewer. Verify that
   Alpha identifies the phone clock and leaves source age and calibration
   unknown. Check the other robots' observer and robot camera states.
2. Hold a successful JPEG response while the publisher and status polls
   continue. Identify the image that stays visible, then compare its
   displayed age with elapsed time and the advancing host sequence.
   Release the response and verify that the next decoded image and its
   age appear together. The value describes time since host receipt;
   the phone capture clock remains unsynchronized.
3. Intercept the next JPEG request before it reaches the host and wait
   for the publisher to replace that sequence. Forward the request and
   verify a real `OBSERVER_FRAME_NOT_FOUND` 404 reaches the viewer.
   Observe the preview during recovery. It should keep a decoded image
   and its own age until a newer image is ready, without a blank or a
   manual reconnect.
4. Hold a successful JPEG response in the viewer. Stop the sender and
   wait until the viewer observes the real offline state. Release the old
   response before the active transfer deadline. Check the preview DOM
   and image load events through the next status poll. Old pixels must
   never reappear after the offline transition.
5. Start a new session and verify a new ID and a painted frame. Hold
   only the viewer's real status responses past the 1.5-second request
   deadline while an independent publisher keeps uploading. Verify that
   the viewer reports unavailable status and clears the preview while
   the publisher's sequence continues to advance. Restore the response
   path and check that the same publisher's live preview returns without
   a page reload or another camera permission prompt.
6. Change the publisher's selected robot through the Fleet selector. Check
   Alpha's old frame and mailbox, independent Bravo status, and advancing
   original robot camera sequences. End the scene and check owned resources.

### Publisher signs out during an active share

After the target-switch case, return the publisher to Alpha and start a
fresh share. Keep the independent viewer paired to Alpha. Verify a
decoded frame and capture the actual host mailbox sequence. In the
publisher's Settings, sign out without pressing Stop sharing. As soon as
the sign-out response is acknowledged, read the original mailbox and JPEG
from the still-paired viewer. The mailbox must be vacant and the old JPEG
must return HTTP 404. This check runs before the ordinary five-second
idle expiry. The viewer removes the old pixels when it observes the
revoked share, and the publisher releases its local media tracks.

Pair the same publisher browser again. An explicit Share must succeed
immediately with a new mailbox ID. The viewer should paint that new
session without a reload. Record the sign-out receipt, mailbox result,
viewer state and fresh publication independently. This journey exercises
two real sessions and a prerecorded Gazebo clip through Chromium's
virtual camera.

The December 5 repeat `runs/acceptance-fleet-3be097cded03/` passed with
the original Charlie Gazebo clip as Chromium camera input. The uploaded
and painted JPEG digests matched. The viewer recovered the same document
after the status route became unavailable. Robot switch and publisher
sign-out each returned HTTP 404 for the old JPEG. After re-pairing, an
explicit Share produced a new session in the still-open viewer. The
catalog verified the deployment and teardown. This scope does not include
an installed Android app, a physical sensor or camera synchronization.

The baseline `runs/acceptance-fleet-cb845af1c6f6/` received HTTP 200 for
sign-out. The still-paired viewer then got HTTP 200 for the old JPEG and
the mailbox reported `available: true`. Both reads finished within about
13 ms of the sign-out response. The mailbox had been relying on the
five-second idle expiry after sign-out removed the browser's authority to
send its usual explicit Stop.

Each mailbox now checks the shared pairing authority while admitting a
publisher, reading status or a JPEG, and again after decoding an upload.
A revoked publisher's bytes and reservation are discarded on that access.
This leaves the independent upload limit and the idle-expiry behavior of
still-paired publishers in place. The fixed journey requests the previous
JPEG before polling mailbox status, so the frame read establishes its own
revocation behavior. The focused Python regression pauses actual JPEG
verification during a pairing revocation and verifies that the in-flight
request cannot restore the publication.

Two rebuilt Fleet runs passed. In the final run,
`runs/acceptance-fleet-07518aafc5c3/`, the earlier JPEG returned HTTP 404
and mailbox status was empty within 12.37 ms of the sign-out response.
The view cleared its decoded image after 80.40 ms and the publisher's
local video track ended. Re-pairing and explicitly sharing again produced
a new mailbox. The JPEG served to the unchanged viewer document matched
the publisher's upload digest. The receiver's offline screenshot and all
12 stage observations are in the Fleet run directory. The final matrix
`runs/acceptance-matrix-q6v_e1ly/` retains the report and verifies teardown
for the failed baseline and both rebuilt runs.

### Publisher pairing expires while sharing

Start the hosted Fleet with the same 24-second operator lifetime as the
Drive expiry journey. Pair a sender and share a prerecorded native Gazebo
clip through the virtual camera. Pair an independent viewer later so its
session survives the sender's deadline. Observe advancing image sequences
and a recent decoded image before that deadline. Let the original cookie
expire on the real host. The test sends no Sign out or Stop action on that
session. Confirm the original cookie receives 401 and the still-paired
viewer receives 404 for the old JPEG and an empty mailbox. Capture the
time of the last live upload to distinguish pairing expiry from the
existing five-second image-idle limit.

Verify the sender returns to pairing and releases its local video track.
The viewer should clear its old preview, retain its session and continue
to receive the native robot camera. Explicitly re-pair the sender and
share again. Require a new mailbox ID in the JPEG response and a decoded
image in the same viewer document. Record the real responses and scoped
teardown separately from any measured browser timings.

```bash
python3 tests/acceptance/fleet/matrix.py phone-observer-expiry
```

The hosted run `runs/acceptance-fleet-b4e559c41fd8/` observed HTTP 401
24.13 seconds after submitting the sender's pairing. The last live
mailbox observation was 105 ms before that detection, with a 172 ms
receipt age and sequence 45. The independent viewer stayed paired. The
old JPEG returned HTTP 404 and the mailbox was empty within 11 ms after
expiry was observed. The browser cleared the old preview within 40 ms
of that observation. The publisher returned to pairing and its local
video track ended. Alpha's native camera continued on its original
session. After re-pairing, a JPEG from a new publisher ID decoded in the
same viewer document. Both the displayed state and the report are in the
run directory. These times are observations on the hosted Linux build.

The same matrix repeated the ordinary Phone Observer journey through the
shared browser helper in `runs/acceptance-fleet-5f015050f101/`. It passed
all 12 stages, including network delay, source replacement, switching and
explicit sign-out. The two report hashes and empty scoped Docker and
listener inventory are in `runs/acceptance-matrix-w4mh3e54/`.

The earlier repeat in `runs/acceptance-fleet-39dcbd839413/` timed out
while looking for a Phone camera button after the switch. The screenshot
showed Bravo already on the right view with the compact selector. The
test now uses the common workspace-navigation helper if the view is not
already open.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 bash tests/acceptance/fleet/run.sh phone-observer
```
