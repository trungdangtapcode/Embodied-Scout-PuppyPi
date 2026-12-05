# Scout through a Docker Engine outage

Use a second, private rootless Docker Engine with its own socket, PID,
runtime directory and data root. Start the ordinary Scout and Gazebo/SDK
Compose services there. Keep the original host daemon and its deployments
running. Record both daemon identities and the test image IDs.
The private engine imports the SDK image verified on the original daemon.
The local Compose copy names its exact image ID because Docker's archive
transfer does not retain the registry digest reference.

1. Pair in Chromium, verify a current Gazebo image, and save a still capture
   and its source JPEG. Start a continuous recording and wait for committed
   samples. Observe the original operator and Admin endpoints. Leave the
   robot disarmed.
2. Stop the private engine without using Scout's service lifecycle actions.
   Establish the daemon API's failure separately from what the browser
   observes. Record whether the established socket and published listeners
   vanish, plus the operator's last visible frame and controls. Keep the
   original host daemon reachable.
3. Restart the private engine with the same data root. Inspect the actual
   service state before invoking any recovery. Start the existing Compose
   services and reconnect through the same browser origin. Verify the new
   camera session, explicit pairing in the surviving tab and Arm
   requirements, and the old
   capture's original bytes in Replay. Check the active recording became
   terminal with the samples it committed before the outage.
4. Clean up only the test services, private daemon and its dedicated
   storage. Confirm the original daemon and its ports are available.

Record the exact interruption and Docker policy. The default case sends
SIGTERM to the private engine launcher. The abrupt variant opens a Linux
PID descriptor for the actual private `dockerd`, verifies the executable,
socket and data root, and sends SIGKILL through that descriptor. Keep the
same browser checkpoints and record whether the recorder can close cleanly
or opens as interrupted after recovery. Leave the original daemon running
and verify its unchanged identity. Machine power loss is a separate case.

Run both variants from the same Compose matrix as the other browser
journeys. Compare each case's private daemon receipts and nested Compose
teardown with the browser report. An interrupted outer launcher must
return a nonzero result, release its own resources, and leave the original
daemon reachable. The next catalog case can start only after ownership
has been released.

```bash
SCOUT_OPERATOR_PORT=18841 SCOUT_ADMIN_PORT=18844 \
  python3 tests/acceptance/matrix.py engine-restart engine-crash-restart
```

Run with two unused loopback ports.
The runner builds a source-matched Gazebo image under a private tag by
default and removes that tag after teardown. An explicitly configured
`SCOUT_GAZEBO_RUNTIME_IMAGE` uses its existing build receipt and keeps
its tag.

```bash
.venv-dev/bin/python tests/acceptance/compose/engine_restart.py --operator-port 18841 --admin-port 18844
.venv-dev/bin/python tests/acceptance/compose/engine_restart.py --operator-port 18841 --admin-port 18844 --interruption kill
```

[Running a rootless Docker daemon](https://docs.docker.com/engine/security/rootless/tips/)
