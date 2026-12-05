# Station Search worker operations on the calibrated console

Host the actual `search-sim` application and its separately paired Admin.
Use the prepared original CPU Search workers and the target's authored
calibration. Begin with an empty store and the existing supported
reference assets. Disable publication for this lifecycle exercise.

1. Enroll a target through Scout and open Station search. Confirm that
   Start search is unavailable while Admin shows the worker off.
2. Start from Admin and inspect the genuine worker's process, parent and
   newly written heartbeat. Start one search from Scout. Wait for
   nonzero motion reported by the simulator and capture its job ID.
3. Click Stop worker in Admin. Verify zero acknowledgement, disarm,
   actual process exit and terminal interrupted state. Sample several
   seconds of the live camera and motion commands. Verify the old run
   has no automatic sighting and does not resume.
4. Restart the worker in Admin. Demand a new PID and an explicit new
   operator search. Let the second run complete real model inferences.
   Inspect the current publication gate and exact source lineage. Stop
   the idle worker or close the host and check cleanup.

Exercise these operations on loopback ports and a disposable evidence
store. Measure renderer command handling separately from learned identity
and publication qualification. Use the existing entry points and motion
limits throughout.

```bash
bash tests/acceptance/search/admin-worker.sh \
  "$PWD/runs/acceptance-search-v4-repeat-current-20261203/cases/single-target-30404"
```

The host retains the simulator's evaluation trace on shutdown. The
runner checks the actual renderer command sequence and pose against
the five-second window measured by Scout's host clock.

The [launcher interruption charter](../../lifecycle/README.md#calibrated-search-and-vision-launcher-loss)
uses this runner and checks the actual model job and both listener ports
after a SIGKILL of the public launcher.
