# Closed-loop room request in a private simulation

Operator request: send an exploration instruction, check whether the whole room
was explored and take screenshots. No physical robot. Use the existing
Field Console, licensed local simulator assets and production inference routes.
Keep both user trials isolated. Never send a command, map reset or write to them.

1. Inspect the real settings dialog. Record the available controls and
   configured coverage goal, worker readiness and original loop limits.
   A plan alone cannot count as a completion test.
2. Use a fresh Hiwonder SDK QEMU autogait Gazebo instance, furnished_room_v1,
   first at 1.5 Hz with drop every 5 per the operator demo, 4 second control
   windows. Private SSH forwards to the dedicated ARTDECO worker and LightNav
   0.5 VLN-CE service on the authorized remote GPU. No global map, operator
   steering, simulated truth or future frames fed to the policy.
3. With Playwright Chromium pair and use the actual 3D World UI to start
   streaming. Open Waypoints. Send one operator instruction using the
   existing single-target Follow interface with its saved default budget.
   Record actual server response, immutable input and waypoint examples,
   control state and read-only ModelStates poses. Capture the browser before,
   during, and after. Capture a top-down map and render after pausing mapping.
4. Separate queued, executed inference, host actuation and measured Gazebo
   change. Verify no resumed command after stop. Report the exact end reason.
   Preserve any failures including missed estimates, lost tracking, poses
   or diagnostics. A model Stop, a time/attempt cap, area in a screenshot or
   a count of views, Gaussians or keyframes cannot certify room coverage.
   Only a validated room occupancy/coverage measurement could qualify the
   target. Do not infer coverage from these proxy measures.
5. Additional trials can check repeatability or isolate sensor/transport
   limitations. Keep each run's actual inputs, motion and results separate.
   Do not change planner, controller, model or actuator semantics. Clean up
   only owned probes and verify container/port teardown.

## Positive control after both exploration runs

Use a new isolated 10 Hz simulation with no injected camera loss and the same
inference + controller + mapping path. Set the per-target budget to three in
the browser. Submit a separate direct forward instruction once, check which
commands reach the host, and measure displacement from the simulator. Compare
whether any forward command was possible through this pathway. This does not
test exploration, prove navigation accuracy or contribute to either room run.

## Manual Drive isolation

The direct forward VLA run failed with INVALID_MOTION. After the failed run
ends, keep its map paused and use only the same private simulation for one
manual Forward hold of about 1.5 seconds in Chromium. Record SDK, browser,
pose and zero acknowledgement separately. This trial can only qualify manual
forward transmission in this simulator.
