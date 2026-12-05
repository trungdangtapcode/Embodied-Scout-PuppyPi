# Reject contradictory camera source clocks

Start the real Gazebo camera and a second, read-only Scout console
through a test-only loopback relay. The relay forwards original JPEG
bytes from Gazebo. Chromium pairs with Scout and displays the camera.

Replay the last actual frame briefly with changing transport age and
unchanged source ID, capture clock, simulator clock and JPEG. Verify
Scout retains the first host capture time. Then change only the
original capture clock for that same ID and JPEG. Scout must mark the
camera unavailable and reject attempts to save the contradictory frame
through its authenticated capture endpoint. Resume the original live
stream, verify a new source frame can be captured through Observe and
verify the poisoned ID remains ineligible while it is cached.

This is a camera-admission check. Motion and model workers are disabled
on the read-only console. The normal supported relay path and browser
still handle all camera state, authentication and evidence storage.

For changes to the frame buffer, run this charter and the hosted Fleet
[Replay charter](../fleet/evidence/replay.md) against the rebuilt Scout.
The first protects frame identity, capture admission and recovery. Replay
checks that live camera publication continues during archive contention and
that the bytes saved at capture remain available after the short live
buffer has advanced. Run `drive-latency` in Fleet to check that a displayed
fresh frame still gates motion and that Drive recovery can paint new frames.
Camera publication and motion revocation share the runtime lock; the buffer
must finish duplicate validation and JPEG encoding before publishing.
The native [Object comparison charter](../vision/README.md) exercises the
bounded camera window with a real CPU worker. Keep the input end frame tied
to the browser paint and check the saved source IDs in the completed result.

## Compare objects immediately after the same source recovers

Through the read-only relay console, enroll a reference and select it in
Observe → Compare objects. Use the standalone CPU Object comparison worker.
Start with a verified Gazebo feed and observe actual camera paint events.
Change only the original capture clock of one retained frame and immediately
resume the unmodified feed on the next relay read. Record the precise frame
ID and the host's source-conflict status. Keep the camera session unchanged.

Submit Analyze using the first newly painted, fresh frame while the previous
contradictory frame is still cached in the requested trailing window. The
backend must reject the window with HTTP 409 and `CAPTURE_CONFLICT` and
record no new job. The browser should display the reason and allow an
explicit retry. Wait for the conflicting ID to leave the bounded cache.
Submit another window from the live view. The original CPU worker must
execute inference and save a result ending at the submitted, painted frame.
Compare the actual result's IDs with the rejected ID. Keep the same window
size, temporal-gap validation and worker profile between attempts.

Keep the earlier successful reference-upload notification visible during
the rejection and retry at 900 × 420. Record the notification, Analyze and
Stop rectangles and hit-test the center of each button. At 667 × 375 and
390 × 844, reach Analyze using the task pane, then dismiss the notice by
keyboard. Verify the document does not scroll and global Stop stays usable.

The correction refuses an included conflicting frame. It does not shorten
the window around that frame or count earlier historical results as fresh
acceptance. This is an input-admission and recovery test, with identity
quality evaluated separately.

The baseline in `runs/acceptance-tracking-2a3d6305775f/` recorded an actual
conflict on frame 5 and a fresh paint of frame 8. Scout then returned
HTTP 202 to Analyze. The original CPU worker completed six frames and its
saved result still included frame 5. The camera buffer had checked only
the requested end frame, which was valid. The revised buffer checks the
same bounded set it is about to hand to the job service. A contradiction
elsewhere in the buffer does not block a window that never includes it.

The repeat in `runs/acceptance-tracking-b35e3db77556/` rejected the window
ending at frame 11 when it still included conflicting frame 8. Chromium
showed the error, and the Vision job list stayed empty. After frame 8 left
the live cache, the next explicit click queued a new window ending at the
painted frame 30. The original CPU worker inferred eleven frames from that
window and saved frame 30 as its final input. The regular Capture charter
also passed on the same revision in `runs/acceptance-tracking-17b0739e938e/`.

The follow-up layout baseline `runs/acceptance-tracking-97b41ea9cba4/`
measured the success notification at x = 632–876 and y = 326–396 in the
900 × 420 view. The center of the fully visible Analyze button hit the
notification. Global Stop still passed its hit check. In
`runs/acceptance-tracking-21f3fbedcbc0/`, the notice occupied a separate
44 px row below the toolbar. A touch on Analyze reached the actual
retry, and the CPU worker completed it. Analyze and Stop also passed the
hit checks at 667 × 375 and 390 × 844. Dismissing by keyboard kept the
document at its original scroll position.

```bash
python3 tests/acceptance/matrix.py --suite native vision-source-window
```

```bash
bash tests/acceptance/tracking/run.sh source-clock
```
