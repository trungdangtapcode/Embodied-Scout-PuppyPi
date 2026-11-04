# Gazebo startup order: paused world and controller readiness

Date: 2026-11-05. Found while deploying the dedicated phone UI. This is an
orchestration defect in the existing Gazebo path, not a reason to swap renderers,
relax motion readiness or fabricate camera frames.

## Preserved failed run

`runs/gazebo/20261105-035713-a5dbdefe/` used image/runtime code from before the
startup repair and enabled the separate original SAM CPU registration worker.
The host HTTP service and worker became ready, but `/api/state` reported
`camera.available=false`, `control.ready=false`, `camera_disconnected` and
`ConnectionError`. Chromium never received its first camera image and timed out.
This run is FAIL; its advertised tunnel was not given to the user as a working app.

Read-only ROS diagnostics found `pause: True` and time zero. Controller-spawner
logs reached “Loaded controllers”; the list-controllers diagnostic did not finish
within its explicit 4-second CLI budget. A later explicit diagnostic unpause
produced a physics tick and “Started controllers”. That manual intervention is
not an accepted startup mechanism or a successful normal run. The bridge/container
then exited; its exact final traceback was lost because `--rm` raced the manager's
final `docker logs`. Preserve that missing evidence rather than inventing a final
exception. The captured tool diagnostics support the dependency-cycle repair;
they do not establish every detail of which Gazebo callback restored pause.

The old bridge unpaused before the control plugin existed, then made an unbounded
list-controllers call before observing joint feedback. Model/plugin initialization
can restore the initial paused state; switching controllers needs physics ticks.
The outer deadline did not bound a service call blocked inside that loop.

## Repair through the same runtime

The supported bridge now waits for the unpause and loaded control-plugin services,
unpauses that loaded model, waits for actual joint feedback, then checks original
controller-manager running states and publisher connections. Startup has its
original 90-second total budget and a separate 5-second RPC budget. One daemon
RPC call may be outstanding; timeout fails the bridge process, without a retry,
substitute controller or ready relay. The relay starts only after readiness.
The original ROS service implementations, Gazebo physics/RGB, vendor robot assets,
project gait/KDL backend, sensor freshness and motion thresholds are preserved.

The manager streams container logs from startup and retains the exact named
container until cleanup. It stops/removes that owned container after preserving
logs; unrelated containers are untouched. This fixes the demonstrated loss of
final logs to Docker auto-removal. No global Docker pruning is introduced.

## Actual validation and limits

Original ROS service code installed in the container was inspected before adding
the deadline wrapper; `ServiceProxy.call` performs a blocking receive. The wrapper
calls that implementation directly. Two isolated tests exercise original results,
original error chaining, a blocked call's deadline and absence of a replacement.
The full Python suite passes 233 tests; image build pins the retained base/vendor
assets and records its new source hashes. No new learned algorithm is involved.

Fresh normal run `20261105-040557-1923053b` records the actual stages in
`container.log`, receives camera frames, permits explicit Arm, produces measured
native Gazebo displacement and acknowledges Stop. It used no manual unpause.
This establishes that recorded normal startup/software subset; a repeated final
release run and its exact result belong to the release report. Neither establishes
physical PuppyPi behavior or exhaustive startup reliability. The broader capability
integrity incident remains OPEN.
