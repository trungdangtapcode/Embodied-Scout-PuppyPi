# Native hosted acceptance catalog

Use the same matrix as the Compose and Fleet suites to walk the existing
native Scout entry points. Each case starts the real host with a disposable
store and its existing browser journey. The catalog covers Tracking
duration, missing worker, camera loss, landscape selection and source-clock
integrity. It also covers calibrated Search Admin, Vision Admin and the
Vision host crash and restart. Gazebo is used for Tracking and the
calibrated kinematic renderer is used for Search and Vision.

1. List all native cases without starting a service. When the inspected
   Tracking box or completed Search case is absent, record BLOCKED for
   dependent cases and continue those that can run.
2. Run the full catalog with the prepared assets. Use the same scoped
   worker ownership and teardown as the direct commands. Hash the actual
   host fingerprints and browser reports, including reports from cases
   that fail their functional gates. A reported failure still exits
   nonzero. Later cases may start once the previous owner has confirmed
   cleanup.
3. Confirm the 300-second and 5 FPS tracking requirements are unchanged.
   Verify real model execution and browser results in the other applicable
   cases. Check the original source-clock rejection, exact media after
   restart and the inventory of test processes and ports.

```bash
python3 tests/acceptance/matrix.py --suite native --list

SCOUT_NATIVE_SEARCH_CASE="$PWD/runs/search-admin-lifecycle/current-qualification/cases/single-target-30404" \
PUPPYPI_HANDOFF_BOX='[0.42,0.34,0.56,0.55]' PUPPYPI_HANDOFF_BOX_NORMALIZED=1 \
  python3 tests/acceptance/matrix.py --suite native
```

Supply an inspected target box for the actual scene. The shown coordinates
are for the orange block in the furnished Gazebo room. The Search case
provides the authored scene and reference gallery. The existing direct
[Tracking](../tracking/README.md), [Search](../search/admin-worker.md),
and [Vision](../vision/README.md) entry points remain available. These
tests leave Drive disarmed except for the isolated Search charter. There
are no paid calls or physical-device actions.

## Hosted result

The missing-input test in `runs/acceptance-matrix-yvg7o66i/` marked three
dependent cases BLOCKED and passed the real source-clock journey. A second
input check in `runs/acceptance-matrix-9d_cfpg1/` rejected an empty fixture
before starting Search or Vision.

The configured suite in `runs/acceptance-matrix-ill5u3qy/` ran all eight
cases. Seven passed. The duration run used the original CPU model and
recorded 14 live results over 6.13 seconds at 2.28 results/s, with 13
matched paints. It ended at `TRACKING_RESULT_STALE`, which leaves both the
300-second and 5 FPS gates failed. The matrix retained the deployment and
failure-report hashes. Its verified teardown let the remaining four cases
start, including the Vision restart that reopened the exact saved image.

The Compose Replay and Fleet Checklist compatibility runs passed in
`runs/acceptance-matrix-b5s701is/` and `runs/acceptance-matrix-vu242v0q/`.
The evidence-loss probe in `runs/lifecycle-compose-evidence-780e6tna/`
retained the real Replay report outside its expected path. The matrix
recorded a failure and then passed the following workspace case. The
combined cleanup inventory in `runs/acceptance-matrix-ill5u3qy/` verified
13 ownership receipts and 27 artifact digests. No test processes,
containers, image tags, networks, management sockets or listeners survived.

The focused repeat on the current application in
`runs/acceptance-matrix-lw9n3jr1/` passed Search Admin and the Vision
host-restart case. Each used its existing native host and original CPU
worker with the specified frozen Search case. The independently paired
Admin stopped Search, and Vision reopened the saved source image after a
host restart. The 5 Hz Tracking duration control still fails the throughput
gate. The separate [6 Hz fixed-slot experiment](../../../docs/80-observation-acceptance.md#experimental-6-hz-camera-admission)
passed the full native journey once and stopped early on a source-gap limit
in another run. This is qualification for the successful Gazebo run.
