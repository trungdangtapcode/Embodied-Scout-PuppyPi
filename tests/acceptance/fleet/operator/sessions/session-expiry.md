# Fleet operator session expiry

Run the production session clock on the hosted Compose deployment. Use a
24-second operator session for this case. Keep a separately paired Admin
session and an independent observer cookie alive across the first expiry.

1. Pair from the Fleet landing screen with the keyboard. Keep a second tab
   at the Fleet robot picker and select Alpha in the first tab. Observe
   the actual camera and confirm that Drive awaits Arm.
2. Hold Forward shortly before expiry and observe actual nonzero motion
   through Gazebo and the original Hiwonder SDK. Wait for the host's real
   session clock to expire. Confirm the original cookie is refused by the
   host, the existing socket closes, and Alpha disarms and receives a new
   zero acknowledgement. No tab can reuse the expired selection.
3. Compare the Drive tab and the idle picker. Both should expose pairing
   again with an explanation, without a reload. Save the first divergent
   screen, including whether the old camera and controls are still visible.
4. Pair again from the recovered picker and explicitly select Alpha. Verify a fresh camera,
   a disarmed Drive and the same authorized Admin session. Arm, move and
   stop using the new connection. Check that the peer camera sessions
   continued and no peer SDK motion command was sent.
5. Verify the actual Scout host log records removal of the expired Fleet
   selection after re-pairing. The independently paired observer remains
   authorized and keeps its own Bravo selection and generation. The log
   contains the number of removed records only.

The shorter lease changes only how long an operator cookie is valid. The
test waits for actual expiration and uses the deployed motion and auth
paths. Keep pairing codes and cookies out of retained evidence.
