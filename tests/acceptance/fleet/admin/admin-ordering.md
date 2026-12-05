# Fleet Admin lifecycle response ordering

Run the built Scout and Admin against the isolated three-Gazebo Fleet.
Pair the Operator and Admin in separate Chromium contexts. Keep Drive
disarmed. Observe the supervisor's real operation states independently
of the dashboard under test.

1. Stop Bravo from Admin. Confirm the actual Stop and its zero receipt.
   Hold a genuine idle inventory response obtained while Bravo is Stopped.
   Start Bravo and confirm the supervisor has accepted Start. Deliver the
   older inventory while Start is still running. Admin must keep the
   operation visible and simulator actions locked. A superseded read may
   be cancelled.
2. Wait for Ready and verify a new Bravo camera source and disarmed Drive.
   Alpha and Charlie must keep their original containers and advancing
   camera sources.
3. Request Stop again, this time delaying its real HTTP 202 response.
   Keep inventory polling. Wait for the completed Stop to appear on Admin
   before releasing the older acknowledgement. Observe the status changes
   during delivery. The row must not go back to Stopping or expose controls
   that require a running simulator.
4. Request one more Start and reload Admin before its acknowledgement
   reaches the browser. Reopen the same dashboard session, follow the
   original operation to Ready and verify that the reload issued no
   second Start. Bravo must return disarmed.

The browser delays responses from the actual running services. It does
not author response bodies or simulate a supervisor result.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 bash tests/acceptance/fleet/run.sh admin-ordering
```

## Work from a deeply nested checkout

Run the same charter from a disposable checkout whose absolute host
`management/supervisor.sock` path exceeds 107 bytes. The host supervisor
must create its socket in that deployment's management directory. Its
requests to Scout and Admin's requests back to the supervisor must reach
the actual running services through that same directory. Use the complete
Stop, Start and reload sequence above. Verify removal of the sockets,
containers, networks and listeners after the run.

The baseline under `runs/sdk-launch-acceptance-Hp0mEmsY/` failed before
the browser opened. The original pathname was 137 bytes and the supervisor
reported `AF_UNIX path too long`. Compose removed the owned resources.
The transport now resolves a long Linux pathname through an open
descriptor for its parent directory during bind and connect. The file
stays in the same owner-only management directory.
[Linux pathname socket limits](https://man7.org/linux/man-pages/man7/unix.7.html) ·
[Linux process file descriptors](https://man7.org/linux/man-pages/man5/proc_pid_fd.5.html)

The repeat from the same checkout passed in `acceptance-fleet-3cea865376b5/`
under that run. The host created both management sockets and Chromium
completed the full ordering charter against the three real simulators.
The report has no browser findings. The matrix accepted the deployment's
successful teardown. A focused Python regression also bound the actual
HTTP listener in a long private directory, read it through the Unix HTTP
client, verified mode `0600` and observed removal after shutdown.
