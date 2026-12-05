# Mixed Fleet commissioning charter

This is the A10 acceptance walk for two physical PuppyPis and one Gazebo
PuppyPi under the same Scout operator origin. Follow the [agreed Fleet
design](../../../../docs/77-fleet-console-redesign.md) and reuse the
[installed HiWonder control and camera path](../../../../docs/65-physical-pi-control.md).
Record the actual setup first and open the normal browser and installed APK
entry points.

## Current readiness

The [Fleet launcher](../../../../teach_and_find/mobile/fleet/__main__.py)
constructs both the existing
[Pi relay adapter](../../../../teach_and_find/mobile/devices.py) and the
Gazebo/SDK runtime from the same registry. Each target has its own
evidence store. The hosted browser walkthrough retained the original
Gazebo source during offline physical selection. An independent test
used two actual local OpenSSH connections with the project relay and a
test image to check kit matching and command-channel loss. Both physical
relays and an installed Android client are needed for the final walk.
No local 2222 listener or Android device bridge was available for this run.

The existing [frame adapter](../../../../teach_and_find/edge_client.py)
identifies a frame by relay session and sequence. Commission the stable
kit identity separately and verify the transport mapping when either Pi
reconnects or changes address. The [Pi launcher](../../../../scripts/pi_relay.py)
binds the ROS relay to the Pi's loopback and forwards camera and command
separately. Keep both private and keep the app's operator and Admin
origins independent of those internal transports.

## Reproduce the software checks

Use unused loopback ports. The first command builds the actual simulator
image and runs Scout and Admin with the mixed registry and both Pi
entries offline. The second command runs the actual relay protocol and
two authenticated local OpenSSH connections in an isolated directory.
Pass an existing Scout image with `--container-image` to additionally
check the camera socket mount from inside a container.

The mixed-offline walkthrough records connection, camera source, arm and
readiness observations in its exported JSON. The raw control challenge
and pairing code stay in the live test context. Check the saved report
after teardown for the required observations and the absence of these
credentials.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 bash tests/acceptance/fleet/run.sh mixed-offline
PYTHONPATH=. .venv-dev/bin/python tests/acceptance/fleet/physical/relay_transport.py \
  --output runs/mixed-relay-transport-check
```

### Restart the simulator while a physical target is selected

1. Pair Operator and Admin independently. Select the current live simulator,
   record its actual camera and SDK session, then select offline Pi B in
   Drive. Keep that tab and its operator session open.
2. In Admin, click **Stop simulator** and wait for its accepted operation
   to finish with a matching SDK zero receipt. The simulator camera must
   lose freshness. Both Pi rows stay offline, and the Operator tab remains
   on Pi B with Arm locked. Record the actual operation and both views.
3. Click **Start simulator** and wait for completion. Verify the new startup
   zero receipt against the new SDK session. Pi B still has no camera and
   cannot Arm. Switch to the simulator using the same browser session.
   The painted camera must belong to the new source, and an enabled Arm
   must still require an explicit operator action. Confirm Admin keeps
   both physical rows offline without simulator controls. Compare the
   source IDs and confirm the new SDK has received no nonzero command.

## Pair, identify and observe

1. Register Pi A, Pi B and Sim S with three stable robot IDs and isolated
   evidence stores. Record each physical kit identity at installation and
   correlate it with the authenticated private relay endpoint and current
   session. Record the simulator's actual Gazebo and vendor SDK instance IDs.
   Verify duplicate IDs and duplicate physical targets are rejected before
   use. Confirm every target can fail offline independently.
2. Open the installed Android app and a desktop browser on the same operator
   origin. Pair once in each client and select A → B → S → A. Identify each
   physical feed by placing a distinct visible marker in front of that kit
   while both are stopped. Change the marker and verify fresh content.
   Record the selected ID, frame source and captured JPEG hash each time.
3. Capture from A, open Library and Replay, then switch to B while an image
   is still loading. Check that B cannot resolve A's old frame or capture as
   its own. Return to A and reopen the same capture. Verify that both
   physical networks and S retain independent readiness and state.

## Commission Drive

1. Verify the Hiwonder controller mode and the expected command watchdog
   on each Pi. Confirm a fresh zero acknowledgement per robot while the UI
   remains disarmed. Record the recipient, relay session, request and
   acknowledgement. Confirm the workspace, bounded test distance and
   equipment for measuring displacement before commanding movement.
2. In separate runs on a clear floor, explicitly Arm A, apply the pre-agreed
   short input, then release. Repeat on B. Record touch, host receipt, relay
   acknowledgement, measured chassis displacement and measured stop. Use
   an overhead video with a scale or another calibrated measurement
   independent of wheel/leg command. Verify the nonselected kit and S stay
   without motion commands. Record any leg-only movement as a failed
   displacement check.
3. Repeat with a second browser tab and a simulated target switch while a
   drive input is held. For the physical variant use the approved controlled
   floor and motion bound. Reuse no old motion command. Observe the old
   target's zero receipt and actual stop. Check that the next target needs a
   fresh explicit Arm and fresh displayed frame.
4. Interrupt only A's command transport. Record A's watchdog stop and the
   source of each acknowledgement, then observe B and S from the same
   client. Restore the connection with zero-only recovery. Confirm there is
   no automatic rearm, investigate any late command and retry the intended
   path only after the inactive target returned to a known stopped state.

Preserve first divergences, runtime and image IDs, the release-to-stop
measurement method, screenshots and command/physical traces. Record whether
each case used the installed APK or desktop, so browser responsiveness,
command acknowledgement and measured physical motion remain distinguishable.
