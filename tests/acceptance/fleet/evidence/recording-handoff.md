# Recording ownership through a robot switch

Start the regular hosted Fleet with three Gazebo cameras and the original
Hiwonder SDK. Pair two independent Chromium contexts as operators A and B.
Use the normal Camera tools and Fleet selector. Keep Drive disarmed.

1. A starts a recording on Alpha. Confirm a stored sample and retain its
   source ID and JPEG checksum. B selects Alpha while A is still recording.
   The inventory must show the same active recording. B can view it but
   must not be offered an actionable Finish command. Check the existing
   server rejection separately and verify the active ID stays the same.
   Resize the open observer dialog to 667 × 375 and verify that the
   complete disabled control is visible. This is a Chromium viewport check.
2. A switches to Bravo and starts a separate recording. While both
   recordings are active, read new samples in Alpha and Bravo. Verify each
   came from the corresponding live camera session. A returns to Alpha,
   finishes the original recording, and reopens its exact JPEG in Replay.
   Bravo must retain its own active ID and keep sampling.
3. In the existing B browser, start a new Alpha recording after A's
   recording ends. A must now see the observer-only recording state on
   Alpha without pairing again. A returns to Bravo and completes its own
   recording. B completes the new Alpha recording explicitly.
4. Confirm only the new owner could stop each active recording, the original
   evidence remains readable, cross-robot evidence reads fail, and no
   recording or robot switch armed motion. Check scoped teardown.

Keep the original API result, visible control and measured camera identity
together. The server policy applies to already paired operators in this
test deployment. The checkout's browser and simulator use the normal
operation path. No camera, recording or response is replaced by a fixture.

```bash
python3 tests/acceptance/matrix.py --suite fleet recording-handoff
```

## December 5 hosted result

In `runs/acceptance-fleet-e4e24add9714/`, the second operator saw an
enabled **Finish recording** action. The host rejected the request with
HTTP 422 and `RECORDING_OWNER`. Alpha kept the active recording.

The first rebuilt Fleet did not reach the browser because Charlie failed
its original SDK clock-envelope check. The startup failure and teardown
receipt are in `runs/acceptance-fleet-1ce3b3e560d7/`.

The repeat in `runs/acceptance-fleet-0f3e21f6ae62/` passed. Camera tools
displayed a disabled **Recording by another operator** control for both
ownership transitions. It fit in the 667 × 375 Chromium viewport. Alpha
continued sampling while Bravo recorded from its own camera, and A
reopened Alpha's byte-identical JPEG after Finish. B started and finished
a new Alpha recording. Bravo finished separately, cross-robot JPEG access
returned HTTP 404, and all three robots remained disarmed. The browser
report, screenshots, deployment fingerprint and teardown receipt are in
the same run directory.

The related Fleet Replay charter and the single-robot Compose recording
storage charter also passed. See
`runs/recording-handoff-review-P46VogXu/verification.json` for the report
digests and scoped cleanup checks.
