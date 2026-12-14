# Drive under delayed control messages

Start the standard Fleet Compose profile and open the actual Scout operator
console in Chromium at 900 × 420. Pair and select Alpha through the UI. Keep
the browser camera and an independent Fleet state reader connected directly.
Require fresh Gazebo pose, the original Hiwonder SDK status, and a decoded
image. Delay the two directions of the real Alpha control WebSocket without
changing its messages or generating control input outside the browser.

1. Apply approximately 200 ms each way before opening Alpha. Arm and hold
   Forward for at least two seconds. Distinguish host admission, original
   SDK motion and measured travel. Release the pointer and require a new
   adapter acknowledgement, zero axes and a newer original SDK stop count.
   Release preserves Arm in this profile. The disarmed Stop receipt is checked
   separately. Use STOP after release. Record
   the timing samples and any rejection, even if the browser can subsequently
   recover. Keep the deployed 450 ms host bounds. Record injection timing
   separately from challenge age measured on the host.
   After release, delay new status messages by 1,400 ms and delay new JPEG
   requests by 850 ms. While neutral, require the same Arm, zero motion, a
   displayed image, unchanged Arm button bounds and a visible delayed-control
   status. New directional input is disabled during the status gap. Restore
   delivery and require directional input to become available without rearming.
2. With the normal path restored, Arm and hold Forward again. Temporarily
   lengthen the uplink delay for new drive messages while keeping real
   status and video flowing. Verify that authority expires and the host
   acknowledges zero. Keep the pointer down until delayed messages arrive.
   Verify that delayed input never restarts Alpha, the UI explains the lock,
   and the peer cameras keep advancing. The pending transport entries have a
   fixed capacity and vanish with the browser route.
3. Release the pointer and restore the original local transport. Verify that
   merely restoring connectivity grants no motion authority. Explicitly Arm,
   move with a fresh Forward input, release and confirm a new zero ACK.
   Hold the first real rejection of an expired motion input and any following
   status in WebSocket order. Deliver it just after the operator clicks Arm.
   The old response must not cancel the new attempt. Capture the recovery and
   teardown evidence.

The configured values model control transport on loopback. Camera transfer,
Android, physical stopping distance and tunnel latency require their own
measurements. The browser proxy measures its hold time and the time between
seeing a host challenge and forwarding the corresponding real browser action.
Keep raw challenges, pairing credentials and motion epochs out of reports.

The synthetic suite's earlier failure logged `challenge_age_s=0.451624993`
against a `0.450` limit while the displayed image was 0.534 s old. The
`400 ms` label describes two injected 200 ms waits. Host challenge age
also includes dispatch, transfer and application scheduling. The trace
does not apportion the additional 51.6 ms. The earlier isolated repeats
preserved in `runs/acceptance-matrix-2anyvq5o/` passed three times.

The first hosted run, `runs/acceptance-fleet-b4de8ddb688d/`, reached and
held real Gazebo motion at the nominal 400 ms round trip. It observed
zero axes and an original SDK stop after release, then failed the oracle
that required a disarmed Stop receipt from an armed legacy release.
That failure is retained. The hosted charter now checks the distinct
release and Stop contracts using the host and original SDK together.

In `runs/acceptance-fleet-c48dffa99fa4/`, release passed and loss of host
authority produced a zero acknowledgement and a newer original SDK stop.
An older motion rejection then cancelled the operator's new Arm locally.
Scout received no new Arm request, even though the page offered it and showed
`command_expired`. The repair associates the host error with its action and
keeps a pending explicit Arm independent of preceding Drive or Release errors
on the ordered connection. The host remains responsible for accepting or
rejecting the new Arm under the existing checks.

The rebuilt Fleet passed in `runs/acceptance-fleet-169ab818f9c5/`.
Alpha moved 33.3 cm forward during the 200 ms / 200 ms phase and its
original SDK stop count advanced on release. The proxy observed 401–404 ms
between receiving a challenge and forwarding its matching motion command
in this phase. During the 650 ms uplink phase, Scout recorded
`command_expired` and acknowledged zero. The old command was refused.
Alpha's original camera source advanced six decoded frames, and both
peer cameras advanced. The proxy delivered the held Drive rejection
1.1 ms after observing the Arm click, then observed one new Arm request and
an acknowledgement about 27 ms after the click. A fresh press moved Alpha
and release produced another original SDK stop. The host advertised 450 ms
for both the challenge and lease throughout. The run retains the wire
schedule, SDK evidence and `drive-latency-expired.png`.

The December 5 repeat after the deadline-aware host wait passed in
`runs/acceptance-fleet-b45332d24349/`. The real Gazebo pose advanced
23.16 cm along room X during the two-way 200 ms phase. At the higher
uplink delay Scout acknowledged zero with `command_expired`. The browser
painted newer frames on the same camera and rejected the old input.
The observed fresh Arm reply arrived 42.96 ms after the operator clicked
Arm on the restored path. That explicit Arm allowed a new Forward and
Stop. The configured lease and challenge both remained 450 ms.

```bash
python3 tests/acceptance/fleet/matrix.py drive-latency
```

## December 10 neutral-delay regression

The extended journey reproduced an unexpected re-lock in
`runs/acceptance-fleet-477c26c6b232/`. The vendor joystick simulator
still used browser zero commands to renew a lease after release. The real
SDK acknowledged zero at 400 ms of injected round-trip delay, but the
browser lost Arm before the new neutral-gap test could begin.

The Hiwonder joystick Gazebo profile now uses Scout's continuous Drive
policy. Scout sends the bridge's existing zero heartbeat while the operator
is armed and idle. A new nonzero command still requires a recent host
challenge, and the 450 ms command lease and the bridge watchdog stay
independent of browser liveness. The console stays visible during a brief
status gap, with a delayed-control label in Drive. An interrupted hold or
a closed connection ends authority. The Drive panel reserves space for
the freshness hint and keeps the Arm button in place across transitions.

The first continuous-profile run
(`runs/acceptance-fleet-a1f07a0a0770/`) failed at the first held
Forward. At the proxy, the first command's challenge was 458.9 ms old,
including about 59 ms beyond the two configured 200 ms delays. The host
logged 464.7 ms and revoked the command. Later requests were too late to
retain authority. The operator now sends held motion in response to a
newly received status, with the existing 80 ms lower bound on send spacing.
Release retains its independent ordered zero path.

The follow-up in `runs/acceptance-fleet-034362511280/` held Forward
successfully at 400 ms. It preserved the Arm during the neutral pause,
then failed immediately after the pause because the WebSocket delivered
buffered statuses. A recent browser receipt does not establish a recent
host challenge. Scout now includes its challenge issuance time and the
Arm acknowledgement time from the host monotonic clock. The client uses
the existing JPEG request timing to bound the offset between the clocks.
It leaves headroom from the observed Arm uplink and skips expired
statuses. The host still authorizes every command independently.

The hosted run `runs/acceptance-fleet-e0d5f68dbde3/` passed all four
phases on the Hiwonder joystick/QEMU backend. The 400 ms phase produced
28.4 cm of forward travel before release. Proxy challenge ages for its
held motion were in the 401–404 ms range. The neutral pause preserved the
Arm, camera, button rectangle and SDK command count. A fresh Forward
press after recovery moved 2.0 cm before the motion poll returned.
At 650 ms uplink, the active lease expired, the original SDK stop count
advanced, and queued commands failed to restart motion. A new Arm later
succeeded after receiving the preceding epoch's error.

The final build repeated the four-phase pass in
`runs/acceptance-fleet-a36af5f0ec3b/`, with Alpha's configured CPU
period of 20 ms. Measured forward travel during the 400 ms phase was
28.95 cm. The fresh press after the neutral pause advanced 2.69 cm
before the motion poll returned. The route closed after the test and
launcher teardown removed the scoped Compose containers and listeners.
