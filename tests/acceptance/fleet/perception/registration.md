# Fleet registration browser charter

Host Scout and Admin on their normal Compose entry points with the three
Gazebo and original-controller targets. Start the optional host registration
supervisor with the same registry and durable evidence root. Use the prepared
original SAM 2.1 tiny CPU checkpoint and a real frozen Gazebo frame.

1. Pair to Admin and Scout separately. In Bravo's module row, start the
   worker. Check the launched process, the matching protocol-2 heartbeat and
   availability in Bravo's registration screen. On Alpha, attempt to start
   another worker while the CPU slot belongs to Bravo. Observe a visible
   rejection and verify both stores and the existing worker.
2. Open registration in Bravo, observe the stationary-only request and
   a new zero acknowledgement from the adapter. Freeze the displayed image, draw a tight
   box around an observed object, and wait for decoded mask candidates.
   Try stopping the worker in Admin while editing. Expect the operator's
   draft and the process to survive. Use Back to pause, stop the worker,
   then transfer the CPU slot to Alpha. Select an object by tapping Alpha's
   own frozen frame and check that inference runs on Alpha's worker. Discard
   the Alpha draft and stop its worker. Transfer the slot back to Bravo
   and explicitly resume the same Bravo draft.
3. After restart, make a real selection and refine it with a positive or
   negative point. Check job and parent provenance and inspect the result.
   Approve the crop and save a named object. Reopen it in Bravo, verify the
   saved source and mask bytes, and verify that Alpha cannot serve them.
4. Stop the worker from Admin after saving. Restart it again and verify the
   same reference and image bytes. Check that another robot's camera
   continues to produce new frames, and that neither robot arms on restart.
5. Interrupt a running or pending selection by leaving the editor and
   confirm that reopening the draft cannot commit a late obsolete
   candidate. Separately stop the host supervisor to verify it owns and
   releases the worker and its child. Retain logs, process identities and
   screenshots for failures as well as successes.

## December 5 combined deployment result

The `registration-and-fleet` run `runs/acceptance-fleet-e0edcd7899f5/`
verified twelve registration stages with the original CPU SAM 2.1 worker.
Bravo's saved reference retained the exact source, mask and crop after
refinement. Alpha could use its own registration worker and could not
retrieve Bravo's evidence. After the native SAM child was terminated,
Admin restored the worker and an explicit retry generated a mask on the
original frozen frame. Telemetry restarted independently while the
registration worker was faulted.

The same deployment then verified the operator handoff and three Admin
journeys, including recovery after relay and SDK loss and rejection of
an over-budget simulator start. The matrix retained all five browser
reports and verified teardown. The local resource inventory showed no
remaining containers, networks, volumes, image tags, sockets or listeners
owned by the run.

## Navigate modules while an Admin action is pending

With Bravo's real SAM worker ready and its editor holding a frozen frame,
click the registration row's Stop worker button. Let the request reach
Scout and hold delivery of the real HTTP 409 to this browser. Select
Evidence, confirm the registration row is hidden, then return to Workers
while that response is pending. The same row must show Working with a
disabled action. With that same response still held, open Alpha's Modules
and check that its registration action is independent. Return to Bravo.
Bravo's action must remain pending until the acknowledgement and current
inventory arrive. Release the response and read the actual diagnostic in
Bravo's row. Confirm one Stop request, the original worker PID and the
unchanged editing draft. Pause the draft, stop the worker through Admin
and continue the ordinary CPU slot transfer and restart steps. Preserve
the first UI divergence and the actual HTTP response. The test only delays
response delivery.

After pausing, briefly suspend the managed registration process. Submit an
actual Stop and refresh Admin inventory while the worker is stopping.
Verify the real inventory withdraws the available action and the browser
retains a disabled Working control. Resume the process to allow normal
shutdown, then require the Off row and PID exit before transferring the
shared slot to Alpha.

The first harness attempt in `runs/acceptance-fleet-91964c1354a7/`
received HTTP 409 and stopped because its assertion read the held
response under the wrong key. The corrected reproduction in
`runs/acceptance-fleet-90e9315777ef/` recorded the original enabled
Stop worker button on return to Workers, before the 409 was delivered
to the browser. The visible action and the still-pending request
disagreed.

The repaired hosted run in `runs/acceptance-fleet-05139e4242d5/`
showed the disabled Working control after filtering and displayed
the actual Stop diagnostic on release. A separate refresh during an
admitted Stop returned `stopping: true` and `action: null` for the same
PID. The disabled pending control stayed mounted. Normal worker exit
allowed the CPU slot to transfer to Alpha and back. The complete
registration journey recorded ten stages, including an original SAM
result on Alpha and explicit recovery on Bravo's exact frozen source.
It reported successful scoped teardown.

The same matrix reran the Admin module-ordering journey in
`runs/acceptance-fleet-39871a85780f/`. Its six checkpoints covered delayed
cross-admin Telemetry replies, switching robot while inventory was pending,
and continuing in the same Admin tab after Scout restarted. Neither the
module ordering findings nor the browser error list contained entries.
The test containers, networks, image tags and loopback listeners of all
four runs were absent at the final inventory check.

### Return to the same module after selecting another robot

`runs/acceptance-fleet-5f48e28f573c/` kept the original registration Stop
after a filter change. It reopened an enabled **Stop worker** button after
Bravo → Alpha → Bravo while the same HTTP 409 was still withheld. The
browser had sent one real Stop and had no definitive acknowledgement on
return. The screenshot is `registration-switch-robot-during-stop.png`.

The rebuilt run `runs/acceptance-fleet-7ecf56686d64/` kept **Working…**
disabled after both types of navigation. Alpha's row remained available.
The original HTTP 409 reached the same Bravo row when released and the
worker kept its PID. The full journey then paused the draft, transferred
the worker slot, recovered original SAM after its process exited, and
saved the exact reference. The signed-in Admin view owns one active
request and latest diagnostic per robot and module. Each mounted panel
reads its own inventory. Completion while its panel is closed leaves the
panel to read fresh inventory on return. Both deployments released their
owned resources. The before and after builds are recorded in
`runs/admin-module-navigation-YEFp4y9S/`.

## Stop acknowledged by the host but lost at the browser

After the real SAM selection on Alpha, discard the draft and press Stop
worker in Alpha's Admin row. Send the original POST to the deployed service
exactly once and record the actual response. Drop its delivery to the first
browser after the server completes it. Leave inventory reads and the Operator
connection intact. The first tab must distinguish a missing acknowledgement
from a server rejection. It must refresh module inventory without replaying
Stop. Confirm Off and the available Start action from that fresh inventory,
and confirm the original SAM PID exited and Alpha's camera still advances
in its original session. Retain the independently observed worker state,
request count, user-facing message and screenshot.

Continue the existing journey in the same Admin tab. Transfer the released
CPU slot back to Bravo, explicitly restart its worker and make a real
selection on the preserved Bravo draft. An incomplete response must not
revive the stopped worker or prevent a valid transfer. Preserve any server
rejections in the separate editor-open case.

The reproduction in `runs/acceptance-fleet-141bd6455d82/` recorded one
Stop POST and the host's HTTP 200 before delivery was dropped. Alpha's
real worker exited, inventory returned Off, and camera sequence advanced
from 484 to 486 in the same session. The dashboard showed the raw
browser `TypeError: Failed to fetch` despite the new live inventory.
`registration-lost-stop-acknowledgement.png` and the browser report
preserve the observed failure. The repair reports an unconfirmed
acknowledgement and points to current status before a retry. The existing
post-action inventory refresh stays in control of the display. Received
HTTP errors preserve the server's reason.

The rebuilt hosted run in `runs/acceptance-fleet-178180e7f2ba/` passed
the complete registration journey. The same injected delivery fault
produced one POST, an actual host HTTP 200 and a verified PID exit.
The row showed Off and offered Start after refreshing. Alpha camera
frames continued in the same session. Admin transferred the slot back
to Bravo, where the existing draft reopened and produced an original
CPU SAM 2.1 tiny refinement. The saved reference preserved its exact
source, mask and crop hashes. The earlier editor-open Stop still showed
the host's actual denial and retained the worker. The before and after
screenshots use the same `registration-lost-stop-acknowledgement.png`
name inside their respective run directories.

In the same rebuilt matrix, Module ordering passed six checks on
cross-Admin archive changes, robot switching and Scout recovery. Admin
ordering passed four checks on simulator operations, delayed replies
and reloading the dashboard. Both reports have empty finding lists.
The matrix `runs/acceptance-matrix-cbpcyctn/` includes those results and
the independent resource inventory. All four deployments, including the
initial reproduction, released their scoped Docker resources, management
sockets, model processes and listeners.

## Native model process loss during selection

After saving a reference and starting a new draft, identify the actual
SAM child of the dedicated managed Bravo worker. Preview a mask on the
new source, pause only that child and submit a refinement from the
editor. Confirm the job is running on the original frozen source and
binds the preview's exact parent logits. Kill the child while its reply
is outstanding. The test
must observe a terminal selection failure in Scout and a matching Admin
diagnostic. Preserve the draft and exact image, invalidate approval, and
verify the scoped process group exits before reusing the slot.

Open Bravo's Telemetry module and stop and start its archive while the
registration fault is visible. The camera and current Telemetry should
advance and Admin should open a new archive without replacing the old
one. Check for a fresh timestamp and frame on the same Live stream within
three seconds of the archive restart. Check Alpha's independent camera as
well. Start Bravo's worker again
from the same Admin tab, explicitly retry on the original draft and
verify a genuine SAM result from the identical prompt, mode and parent
logits. Keep the original failed job in the trace. The operating system signals target only the identified
child of this run's managed worker. Finish with the ordinary supervisor
loss case and scoped teardown.

The HTTP path is Admin to Scout maintenance to the existing registration
admission lock and then to the host supervisor over owner-only Unix
sockets. The supervisor admits a single worker, with no queued launches.
It owns the child lifetime so a client restart does not inherit or take
over a model process. The Scout API checks the actual supervisor PID and
worker profile, including its host paths, against the stored heartbeat.
This is a deployed software acceptance test, with no model quality claim
or phone and physical-motion evidence.
