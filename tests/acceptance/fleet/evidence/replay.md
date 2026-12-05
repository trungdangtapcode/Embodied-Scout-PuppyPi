# Fleet recording and export charter

Use the actual Fleet Compose deployment, current Chromium UI and original
Gazebo/SDK profile. Keep the two browser listeners and all recorder data
isolated from any operator session.

1. Select Alpha. Start and finish one recording from the camera tools. In
   Replay, verify the saved source image decodes and export the session with
   the browser download action. Keep the JSON and source JPEG checksum.
   Before finishing, hold the latest genuine Alpha inventory response that
   still lists the active recording. Let a real Finish request and its
   acknowledgement complete. Wait for a terminal recording in independent
   readback. No old Finish button may be actionable while the browser
   reconciles with current inventory. Release the old inventory and verify
   it cannot restore Finish for the completed recording.
2. Start another Alpha recording. Let the recorder store camera samples.
   In the exact disposable Alpha SQLite file, hold a real write reservation
   with `BEGIN IMMEDIATE`. Keep the file readable. Observe the actual
   recorder failure, action availability, live camera frame advancement and
   the Bravo recorder throughout the outage. Record the state before any
   assertion.
3. Release the reservation on Alpha. Check that the failed session becomes
   terminal in Replay without dropping its committed samples or requesting
   a host restart. Check that a new session can start and finish, and that
   the original completed session still exports with its original evidence.
   Hold the successful Finish response for that new session. Close and
   reopen Camera tools after independent readback observes completion.
   Keep the recording command pending until the original response arrives.
   Use the current inventory to confirm that a new command is then allowed.
   Wait until the original frame is unavailable from the live camera endpoint,
   then compare its saved JPEG and browser export with the originals.
4. Delay the delivery of Alpha's real Replay detail response while navigating
   to Bravo. Open Replay there and verify the delayed Alpha success cannot
   surface in Bravo. Verify direct Bravo access to Alpha evidence fails and
   neither robot becomes armed.
5. Return to Alpha, save a genuine displayed image, and hold the committed
   Capture response while switching to Bravo. Check that the Alpha JPEG is
   still saved with its original frame ID and checksum. Bravo must show its
   own Replay list without the capture or its command feedback.
6. Start another recording on Alpha. Submit Finish once and hold its genuine
   success past the browser deadline. Check that controls recover against
   current inventory without sending a second request. Confirm the completed
   session and the message reporting the missing acknowledgement.

The fault is a real SQLite writer-contention case. It has a bounded duration
and rolls back without modifying the database. It does not qualify disk-full,
corruption, limited-retention capacity or physically captured evidence.

The [recording restart charter](recording-restart.md) covers the separate
case of one live recording across Admin Stop and Start. Its checks follow
the original source JPEGs, the recorded camera gap, the new camera and SDK
sessions, and scrubber geometry in desktop and phone landscape.

The [recording handoff charter](recording-handoff.md) checks two paired
operators and independent recordings on Alpha and Bravo, including a
return to the original robot and an ownership change in the same browser.

## December 5 recording command result

The first hosted run `runs/acceptance-fleet-c07a92471e2f/` received the
successful Finish response while an older inventory response was held.
Independent readback showed the recording was complete. The browser still
offered an enabled **Finish recording** button for the completed session.
`finish-old-inventory.png` preserves the first divergence.

In `runs/acceptance-fleet-65ad3585bcb0/`, current inventory superseded the
older read once Finish settled. Closing and reopening tools preserved an
outstanding Finish until its actual reply was delivered. A second
withheld Finish acknowledgement recovered against current inventory after
5.32 seconds. The browser sent exactly one request, reported the missing
acknowledgement, and the recorder retained the completed session.

The same run compared Alpha's original downloaded export and JPEG
checksum after a real SQLite writer reservation. The committed Capture
before switching to Bravo remained byte-identical in Alpha. Bravo still
showed an empty Replay list and returned HTTP 404 for Alpha's JPEG.
Single-robot Compose passed both the full recording filesystem and
missing Replay JPEG cases. See
`runs/recording-command-review-5HU9T8Mt/` for the planned cases and
deployment receipts.
