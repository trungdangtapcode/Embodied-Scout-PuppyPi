# Restart Scout during Drive and recording

Run the built Fleet Operator and Admin with their usual Compose manifests,
isolated stores and three Gazebo/Hiwonder SDK pairs. Pair separate operator
and Admin browser contexts. On Alpha, start a recording with Camera tools
and save the first frame's digest. Arm Drive and hold Forward until Gazebo
measures movement and the original SDK command counter increases.

While Forward is still held, stop only the test's `scout` service with
Compose. The operator socket must close. Alpha must settle with Scout
offline, observed from the existing independent Gazebo pose subscriber.
Admin must remain paired and identify its unavailable Scout dependency.

Start the same Scout service with its original store. The old operator
session must be rejected and the open tab must offer re-pairing without
restoring the held input. After releasing Forward, pair with the new code,
explicitly select Alpha and verify Drive is disarmed. Preserve all three
camera source sessions. Alpha's original SDK must show a newer Stop and
its motion counter must remain stable until a new explicit Arm and press.

In Replay, open the pre-restart recording and compare the saved frame
bytes and source identity. The recording should be closed with
`host_shutdown`. Then explicitly Arm and measure a new Forward/STOP cycle.
Keep browser screenshots and measured pose records. The stationary window
after Scout goes offline is distinct from the separate 25 cm/s Stop gate.

Repeat with `scout-crash`. Send SIGKILL to the disposable Scout container
through Compose and verify exit code 137. Leave the simulator-side control
and watchdog running. Measure a half-second stationary window beginning
500 ms after the container is offline. The recording must reopen as
`interrupted` with reason `host_restart`, with its committed frame bytes
intact. An Admin module pane opened before the outage should show the
refresh failure and recover without re-pairing or a page reload.

```bash
python3 tests/acceptance/fleet/matrix.py scout-restart scout-crash
```

## December 5 repeat after the Drive deadline change

The graceful restart in `runs/acceptance-fleet-03ee00546057/` passed.
Alpha's sampled peak movement in the offline observation window was
0.0021 cm. Scout rejected the old Operator session with HTTP 401. Admin
recovered in the same browser session. The recording retained 19 samples,
closed with `host_shutdown` and reopened with its original JPEG digest.
After re-pairing and explicitly rearming, Gazebo measured 2.41 cm of
Forward travel. The original camera and SDK identities were preserved by
the simulator processes. The matrix verified the deployment and teardown
receipts. The offline position window does not qualify the separate
one-centimeter endpoint immediately after ACK.

The SIGKILL repeat in `runs/acceptance-fleet-d5b0a247eebc/` also passed.
The owned Scout container exited with code 137. Alpha's peak in its
offline observation window was 0.0053 cm. Replay reopened the original
JPEG in the interrupted recording, which retained 12 samples and showed
`host_restart`. The Admin module pane recovered in place. After a fresh
Arm, Gazebo measured 1.31 cm of Forward travel. The matrix verified the
deployment and teardown receipts for this case as well.
