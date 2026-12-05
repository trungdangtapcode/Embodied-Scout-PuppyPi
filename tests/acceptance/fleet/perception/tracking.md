# Fleet tracking lifecycle charter

Use the opt-in Compose tracking overlay and `--observation-experiments`
simulator profiles. The host supervisor and the operator container use the
same explicit CPU SAM/Cutie configuration. Read both model asset paths
as provenance in Scout. Only the host worker loads those assets. Keep all
robots disarmed and leave the original cadence and model limits in effect.

1. Pair separately to Admin and Scout. Choose Bravo and open Track target
   before starting the worker. Establish that the camera advances and
   no target can be pinned while the worker is off.
2. Start Interactive tracking from Admin. Observe the real process, its
   scoped store, ready heartbeat and profile. Try starting registration
   on another robot while Bravo owns the CPU slot. Preserve the actual
   rejection and show the original worker still owns its slot.
3. Pin an actual Bravo Gazebo image in the operator browser. Submit a box
   on the observed object and inspect the actual SAM preview. Stop the
   worker from Admin while the old target is awaiting confirmation. Check
   that the old generation and approval remain terminal and that all live
   cameras remain available.
4. Start Camera registration on Alpha after Bravo tracking has released
   the slot. Attempt to start Bravo tracking while Alpha owns it and
   record the rejection. In Observe, freeze Alpha's real RGB image and
   select an object. Wait for the original SAM worker's result and
   retrieve its exact mask PNG. Compare the source camera and mask digest
   to the stored job. Discard the draft, stop Camera registration, and
   verify its process and child have exited.
5. Start tracking on Alpha from Admin and select Alpha in Scout. Obtain
   a genuine preview on its own frozen source. Kill only Alpha's owned
   worker and inspect the fault in the surviving Admin and operator tabs.
   Restart Alpha explicitly, select a fresh source and approve the mask.
   Record the first original Cutie result or the actual temporal failure.
   When Cutie advances past initialization, verify a browser paint event
   refers to the stored frame, image and mask together.
   Verify the previous session does not resume. Use Admin Stop to release
   the slot and check that the process and queue are gone.
6. Start an idle tracking worker on Bravo. Pause only that owned child so
   its shutdown can be delayed deterministically, then kill its host
   model supervisor. Keep the child suspended while checking that Admin
   shows the supervisor failure in the collapsed row and treats the
   worker state and configuration as unknown. Verify the child PID
   still exists and that neither worker action is offered. The live
   camera and Telemetry controls remain available independently.
7. Restart the supervisor before resuming Bravo's old worker. In the same
   Admin tab, request Alpha Tracking. Require the real Start request to
   be rejected while the old worker owns the host slot, with no second
   worker PID. Resume the old worker and verify it exits when its owner
   pipe closes. Retry the same Admin action. Verify a new worker owned by
   the replacement supervisor, a genuine SAM preview on Alpha's live
   camera, and an explicit Stop that releases the process and preview.

Keep process ownership, model execution, frame provenance, timing and
tracking quality as separate results. A short hosted observation leaves
the five-minute sustained 5 FPS gate open. The scoped browser action path
is Admin → Scout private maintenance → host worker supervisor. The same
host slot is shared with camera registration. Check PID, stored terminal
generation, camera session IDs and model hashes independently of UI labels.

For the teardown variant, set `SCOUT_TEST_ABORT_AFTER_MODEL_SUPERVISOR_LOSS=1`
when running the `tracking` case. It intentionally ends after step 6,
before a replacement supervisor starts. Expect the case to report its
interruption and teardown to return zero after reclaiming the dead
supervisor's socket. The suspended child must exit and the owned Docker
resources and ports must be released.

Repeat with `PUPPYPI_TRACKING_THREADS=16` to check a non-default launch.
The operator container, Admin's managed execution profile and the original
model preview must all agree on the thread count. Include each worker
restart in this check. This exercise qualifies configuration and lifecycle.
The native [CPU comparison](../../tracking/README.md#hosted-cpu-thread-comparison)
owns the separate timing result.

## Camera source restart during mask review

Start the same tracked Fleet and keep motion disarmed. With Bravo's real
SAM mask awaiting approval, request Stop simulator for Bravo through
Admin. Watch the operator tab until its camera is unavailable. Check
whether approval stays enabled and whether Scout's robot-scoped API will
start the frozen target while the camera is offline. A rejected request
must leave the original mask as evidence and create no observations.
The worker and peer cameras must stay available.

Start Bravo again through Admin. Verify a different camera session with
fresh images, an explicit new target and a new original SAM preview.
Confirm the old target cannot be approved or resumed. Stop the new
preview and release the worker independently. Keep evidence of any
earlier accepted offline start so a later temporal failure cannot qualify
the admission step.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 SCOUT_OPERATOR_PORT=18911 SCOUT_ADMIN_PORT=18914 \
  bash tests/acceptance/fleet/run.sh tracking-source-restart
```

## December 5 hosted lifecycle result

The standard tracking run `runs/acceptance-fleet-7a77773e3874/` passed
all eleven browser stages. Stopping Bravo during SAM mask review recorded
`TRACKING_WORKER_STOPPED`; terminating Alpha's worker during review
recorded `TRACKING_WORKER_UNAVAILABLE`. After Alpha restarted and the
operator approved a fresh mask, Scout painted original Cutie observation
11 with 5,960 foreground pixels on its bound camera frame. That inference
took 378 ms. This result qualifies the handoff and rendered evidence.
The separate sustained Tracking duration gate remains open.

After the supervisor was killed, all three camera sources stayed
available. Admin could not start Alpha while Bravo still held its CPU slot.
Once Bravo released it, the replacement supervisor returned a real Alpha
SAM preview. The matrix verified the deployment fingerprint, browser
report and teardown. An independent check found no remaining containers,
networks, image tags or sockets owned by this run.

The camera restart run `runs/acceptance-fleet-410b011b14eb/` passed in
the same matrix. Stopping Bravo disabled the approval button, and a
separate request to approve that exact mask returned HTTP 503
`TRACKING_CAMERA_UNAVAILABLE`. The previous selection ended with
`TRACKING_EXPIRED` and zero observations. Admin restarted Bravo, after
which the operator explicitly selected a new target from its new camera
session and received a new SAM preview. Alpha's camera session kept
advancing, both robots finished disarmed and teardown was verified.
