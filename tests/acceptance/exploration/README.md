# Exploration settings operator scenarios

Request: adjust the proposed room exploration profile, especially MaxLoopVLA,
from Console settings. The settings screen is available even without a GPU.
Changes must survive an operator reconnect and a host restart, stay scoped to
the selected Scout data directory, and never grant motion or start a job.

## Scope and measurements

Use the normal authenticated Scout API with the production Preact bundle.
The disposable Playwright host has a synthetic camera and disabled workers.
Also check the bundle on an isolated native Gazebo host. Do not touch the
interactive operator trial. Record screenshots of desktop, 900 × 420,
667 × 375 and 390 × 844 Chromium, the saved revision and any failures.
Separate settings acceptance from inference, movement and map quality.

1. Pair, open Console settings from Drive, enter Exploration. Check the host
   scope, VLA availability, editable limits, units, and the calculated cap for
   one target. The calculation is a budget, never measured model throughput.
2. Edit the call budget, per-target limit, rate and duration. Check decimal,
   missing, negative, zero, oversized and valid inputs. The smaller call
   limit wins. An invalid field must remain editable after changing sections.
3. Edit the coverage goal as a percent, frontier count, stall interval, return
   preference, preferred model, history, retries, stream rate, checkpoint
   interval and team settings. Disable and re-enable the team. Preserve its
   choices. Mark plan-only fields and the fixed ARTDECO backend honestly.
4. Save, inspect the actual PUT response, reload and read the values back
   in a second browser. Verify reset is a draft until saved. Restore defaults.
   Verify no inference, Arm, target assignment, map creation or motion request.
5. Open two tabs at one revision. Save one and attempt to overwrite it from
   the other. Preserve the losing draft and offer an explicit reload. Test
   failed reads, failed writes, retry, in-flight double submit, Escape,
   native Back and focus return. No queued offline writes.
6. Check scroll reachability of actual inputs and buttons, including the last
   row and save bar, on each viewport. Check English and Vietnamese.
7. Restart a test host with the same store. Reject stale revisions, unknown
   versions, malformed fields and writes by an unpaired client. A different
   robot store must retain its own defaults.
8. Check snapshot semantics at the optional Follow and 3D World stream
   boundaries separately. A new run reads the saved limits once. An active
   run keeps its captured revision. A failed inference consumes an attempt.
   Waiting for a new frame does not. A result after Stop or expiry cannot
   publish a command. Use labeled transport fixtures only for scheduling
   regressions. They cannot establish navigation or GPU execution.

The requested editor does not implement autonomous exploration, return,
coverage measurement, temporal inference, checkpoint scheduling or a second
robot. No test in this charter can qualify those behaviors.

## Repeating the browser checks

Run `make app-build` and `make app-test` against disposable assets and a
disposable browser host. The focused cases live in
[the Playwright suite](../../../web/tests/exploration-settings.spec.ts).

For the separate simulator walkthrough use a private loopback Scout with
the Hiwonder SDK QEMU backend, an unused data directory, default exploration
values and disabled VLA and mapping workers. Keep it separate from any
operator session. The walkthrough writes and restores test settings, so
never point it at a shared or physical console. Use an empty output path.

```sh
node tests/acceptance/exploration/gazebo.mjs "runs/gazebo/$SESSION" "runs/$OUTPUT"
```

The script reads the port and pairing file from the supplied native session.
It records the returned profiles, sampled control state, painted frame IDs,
screenshots and requests in the output directory. Inspect `report.json` and
the screenshots. Repeat after restarting a dedicated host with the same
data directory to check that the previous restored revision survived.
