# Capture feedback during live monitoring

Pair with the hosted Fleet in a 667 × 375 Chromium touch viewport. Select
Alpha and open Drive with a decoded Gazebo frame and disarmed controls.
Use Camera tools to save the displayed frame. Compare the contained image
rectangle and its hit-testable pixels before and after saving. The saved
feedback must be visible without covering the frame, shrinking it, or
moving STOP and Arm out of reach.

Start a second Capture through Camera tools. Let the actual Scout request
commit, but wait to deliver its response to the browser. Close Camera tools
and open Console settings. Deliver the unchanged response. Settings must
remain open with focus inside it. After closing Settings, use the latest
capture in Memory. Compare the browser image bytes with the exact captured
JPEG from Alpha's recording store. Open Replay and reopen the same
recording without enabling motion.

Repeat Capture with a successful host write whose acknowledgement never
reaches the browser before its request deadline. The same dialog must
allow a new explicit Capture after the deadline, and the workspace must
explain how to find the possibly committed image. Verify that the real
recording is in Replay and there is only one Capture request.

Record the first divergence, the actual response, both screenshot states,
the capture identifiers, decoded image geometry, and the SHA-256 of each
read. No vision worker or physical robot is required.
