# Diagnose a slow simulator clock in Drive

Start the regular three-robot Compose Fleet. Pair independent Scout and
Admin Chromium contexts. Select Charlie in Drive and leave it disarmed.
Record the original camera ID and ROS physics properties. Keep Bravo live
as the unaffected comparison.

1. In Charlie's disposable Gazebo container, use the real ROS physics
   services to change only the update rate to 400 Hz. The normal physics
   step is 1 ms. Read back the change and keep the timestamp. This induces
   a real slow simulation clock without sending drive intent. [Gazebo
   physics parameters](https://get.gazebosim.org/tutorials?cat=physics&tut=physics_params)
2. Wait for the original SDK bridge's clock-envelope fault. Record the
   operator alert, its copyable details, the bridge metadata and a failed
   scheduled Docker health probe. They should show the simulated duration,
   wall duration, measured ratio and accepted range for the same fault.
   Verify freshness and new frames on the same Charlie camera despite
   Drive staying disarmed. Bravo should retain its original live source.
3. Click **Start simulator** on the faulted Charlie row from Admin. Observe
   the actual operation ID reach completion, a fresh camera source and a
   matched startup zero receipt. In the original operator browser verify
   Arm becomes available without acquiring authority. Check the restarted
   server uses the original physics profile. Confirm teardown.

The induced failure establishes the actual diagnostic and recovery path.
It cannot identify the cause of a past fault for which only the fault code
was captured. Leave the original clock and command limits in place.

```bash
python3 tests/acceptance/matrix.py --suite fleet simulator-clock-fault
```

## December 5 hosted results

In `runs/acceptance-fleet-1ce3b3e560d7/`, the normal Charlie pair failed
the clock-envelope check during startup. The healthcheck retained the
fault code. It did not retain the ratio or the two elapsed durations,
so the original trigger remains undetermined.

In `runs/acceptance-fleet-8917b545e697/`, the live slowdown exercise stopped
on a different failure. Charlie's original SDK RPC timed out before the
clock fault could be observed. The run is retained as a failed attempt.

In `runs/acceptance-fleet-6a99b4aa88a8/`, the real clock fault was captured
in the browser and Docker. Charlie advanced 18.840 simulated seconds
over 25.124 wall seconds. The measured ratio was 0.749877757, and the
three-decimal display rounded it to 0.750 at the lower limit. This prompted
the six-decimal display and explicit below/above wording. Admin restored
the original physics rate, a new camera session and a verified SDK zero.

The rebuilt repeat in `runs/acceptance-fleet-3797a3434a07/` passed. The
operator copied **Simulator clock too slow** with ratio `0.749466` and
the two elapsed durations. Docker reported the same measurement and
that it was below the minimum. Charlie's camera continued on the
original source during the fault. Bravo's source kept advancing.
Admin restarted Charlie at 1000 Hz. The new source and matching SDK
zero receipt preceded Arm availability in the original browser tab.
`simulator-clock.json` contains all three diagnostics and the operation
receipt. `simulator-clock-fault.png` shows the operator's view.

The repeat in `runs/acceptance-fleet-880ee9e40dbf/` passed with the shared
clipboard helper. From the actual Drive alert, Chromium copied ratio
`0.749960`, 20.860 simulated seconds and 27.815 wall seconds. The native
health probe reported the same fault. In the original tab Admin recovery
restored a new camera and 1000 Hz physics before Arm became available.
The deployment and teardown receipts verified for both recovery cases in
`runs/acceptance-matrix-2d28dh7p/`.
