# Hosted Object comparison lifecycle

The operator works with recorded camera windows in Observe. The administrator
owns the CPU worker from a second loopback origin. Use the calibrated kinematic
`search-sim` profile, current built Scout and Admin, and the prepared original
YOLOE, DINOv2 and ByteTrack CPU environment. This charter covers software
lifecycle and exact input lineage. Identity accuracy has a separate gate.

1. Pair on both origins. Enroll the frozen fixture references through Library.
   Open Compare objects in Observe. An available camera and saved reference
   must leave Analyze disabled while the managed worker is off. Validate the
   admission boundary with the same real frame and reference.
2. Start Object comparison from Admin. Check the actual child and its owned
   readiness report. Submit an analysis from the painted live view. While an
   original model job is running, stop the worker in Admin. Check the terminal
   job and absent result, the reaped process, disabled Analyze, advancing camera
   and untouched Drive state.
3. Start Station Search from the same Admin while Object comparison is off.
   Verify the original Search worker and release its CPU slot. Start comparison
   again. Require a new worker and submit a
   new job. Examine its model stages and saved frame IDs, return to the result
   after reload and check that the interrupted job never acquired a result.
4. Cancel a second active inference from Scout. Verify that its worker remains
   available and no result appears later. End the actual worker process
   unexpectedly during a new active job while the host remains available.
   Check the Admin fault, operator admission, camera and restart from Admin.
   End the host while an owned worker is ready and check that the resources
   booked for this run are released. Preserve the output and first divergence.

Run `bash tests/acceptance/vision/admin-worker.sh <completed-search-case>` from
repository root. The input case must have the authored manifest and enrolled
references. The runner uses Chromium and disposable loopback ports 19078 and
19079 by default. It leaves the artifacts in the printed `runs/` directory.

Set `SCOUT_VISION_TEST_SHUTDOWN=KILL` to end the hosted operator and Admin
abruptly while the last job is computing. The acceptance runner checks the
actual child process, both listening ports and the durable job status for
either host shutdown path.

The KILL variant also starts a new host with the same isolated evidence
store and browser bundles. Preserve the first host's sealed credential
files separately and let the new host create its own. Pair fresh operator
and Admin browser contexts.
Open Compare objects, confirm the camera is live and the interrupted job
still has no result. Verify Admin shows the worker Off and Analyze is
disabled even with a selected reference. Reopen the successful run from
Vision runs and verify its exact saved result and image bytes against the
original record. None of the previous jobs may return to running or queued.

The [launcher interruption charter](../../lifecycle/README.md#calibrated-search-and-vision-launcher-loss)
also checks model-job and listener cleanup when the outer launcher dies
while the host is still running.
