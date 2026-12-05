# Fleet Mind Palace worker charter

Run the ordinary three Gazebo and original Hiwonder SDK pairs with
the opt-in Mind Palace Compose overlay. Use the pinned upstream and
prepared memory environment. Pair to Scout and Admin separately.
Start with a fresh test store and set the host worker's ledger path
with an invalid zero paid-call allowance. Its existing budget guard
must reject every attempted request before the provider client runs.

1. Select Alpha, observe the actual camera, create an episode and
   viewpoint in Mind Palace, and capture the displayed frame while the
   worker is off. Confirm the exact original frame and durable queued
   job in Alpha. The queue may accept operator evidence while inference
   is stopped.
2. Use Alpha's Admin Start. Observe the real host process, the pinned
   upstream import and the scoped heartbeat in Scout. Require the
   queued job to reach the existing budget rejection. Record its
   diagnostic and absence of a remote result or reservation.
3. Use Admin Stop. Confirm process exit, an offline operator status in
   the same view, preserved history and independently advancing cameras.
   Start again, require a new process and show that the terminal job did
   not run again.
4. Stop the owned test supervisor while the worker is ready. Check
   worker exit, loss of readiness, persisted evidence and cleanup of
   only this test's containers, private sockets and published ports.

An alternative run removes the worker's real environment key before
starting it. The original worker must fail with `MODEL_KEY_REQUIRED`.
Admin exposes the reason and offers retry. The other cameras and
their runtime resources stay healthy. Both tests qualify local
worker lifecycle. Paid description and question execution have a
separate acceptance run.

The `memory-interruption` variation uses a disposable already-exhausted
ledger fixture. Hold its real advisory lock before Admin Start. Wait
for the kernel to report the actual worker waiting on a file lock and
verify the operator job is running. Admin Stop must end that process
even while the test holds the lock, mark the job interrupted and
preserve the fixture without issuing a provider request. Release the
lock and restart from Admin. The previous job stays terminal.

```bash
bash tests/acceptance/fleet/run.sh memory
bash tests/acceptance/fleet/run.sh memory-missing-key
bash tests/acceptance/fleet/run.sh memory-interruption
```

The December 5 Fleet run `runs/acceptance-fleet-8c840dcf7e59/` recorded
the pinned Mind Palace worker becoming ready, accepting Alpha's queued
capture, and reaching `MODEL_GLOBAL_BUDGET_INVALID` at the Describe stage.
The budget guard ran before the provider call. The job had one local
stage event and no provider HTTP status, result or recorded reservation.
Admin Stop ended the process. Admin Start created a new worker and left
the failed job terminal. Supervisor shutdown preserved the capture and
the browser verified advancing camera IDs for all three robots.

The interruption run `runs/acceptance-fleet-504e9291c8f1/` observed the
running job and confirmed in the kernel that the worker was waiting for
the budget file lock. Admin Stop ended that process while the test still
held the lock. The job recorded `WORKER_INTERRUPTED`, the seeded ledger
was unchanged, and no provider request ran. The restarted worker left
that job terminal. The matrix verified both browser receipts and teardown.
