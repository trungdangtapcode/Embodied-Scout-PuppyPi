# Recover a valid Scout session after a failed startup request

Pair once with the hosted three-robot Fleet, select Alpha and wait for
the original Gazebo camera to enable Arm. Leave Drive disarmed.

1. Open the Fleet landing page in the same browser context. Abort only
   the browser's first startup session request. Check independently that
   Scout still accepts the existing cookie and that Alpha is still
   selected. The page should identify the connection failure and offer
   Retry instead of asking for a pairing code. Restore transport and
   retry in the same document.
2. Open Alpha's page while holding delivery of its genuine startup
   response. Observe the loading state and bounded timeout. Retry in
   the same document while the first reply is held. Release that reply
   afterward and verify that it does not replace the recovered UI.
   Check the painted camera, unchanged selection and disarmed Drive.
3. Keep another genuine successful startup reply held. Sign out from
   Scout Settings in a second tab before the first tab retries. Retry
   must now show pairing on the real 401, and releasing the older 200
   must leave pairing visible. Confirm the revoked landing page also
   shows pairing. Count pairing submissions throughout the journey.

The first fault is a browser request interruption and the second holds
an original response. The Fleet host, cookie, camera and robots remain
genuine in both cases. If an older build offers no Retry, reload after
recording the failure so the remaining phases can still be observed.

```bash
python3 tests/acceptance/matrix.py --suite fleet session-recovery
```

## Original failure and repair

In `runs/acceptance-fleet-e384432e4b1a/`, the aborted landing request
showed pairing with no error message. Alpha's previous startup check
kept the form disabled at **Connecting…** after seven seconds while its
successful response was held. The real session endpoint returned 200
in both cases and preserved Alpha's selection. The older UI recovered
only after a reload in this test.

Both entry points now check the same operator session endpoint with a
five-second deadline. A confirmed 401 opens pairing. Other failed
checks show connection feedback and an explicit Retry. Retry issues a
new read, and the previous read cannot settle the newer attempt. The
robot page does not mount its workspace until the session is verified.

The first repaired run `runs/acceptance-fleet-21076d9e0b2c/` recovered
both pages. Its peer-tab step hit a Playwright setup error because the
one-page convenience context did not allow another tab. The repeat used
an explicit shared context.

The final run `runs/acceptance-fleet-fb907f474240/` passed both retries
in the original documents with only the initial pairing submission.
It also held an earlier 200 while the peer tab signed out, observed a
401 from Retry, and kept pairing visible after delivering the old reply.
Alpha retained its selection during the transient faults and returned
with a fresh camera and disarmed controls.
The separately hosted Fleet session-expiry and single-robot Compose
session-boundary journeys passed. All five deployments released their
owned Docker resources, management sockets and loopback ports.
[Retry screen](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-fb907f474240/alpha.png)
[Cleanup and case results](../../../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-x9hsfslw/cleanup-verification.json)
