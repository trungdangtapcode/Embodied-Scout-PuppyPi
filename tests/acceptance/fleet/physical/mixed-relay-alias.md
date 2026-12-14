# Mixed Fleet with a distinct Gazebo relay alias

Run Scout and Admin on the published Fleet Compose ports using
`mixed-relay-alias.json`. The simulation ID is `sim`, and its Docker
network alias is `lab-sim-camera`. Both physical entries are disconnected.
The registry must determine which profiles are prepared and how Compose
names their relay endpoints. Keep robot URLs and simulator project IDs
based on the registry IDs.

1. Observe the actual Gazebo Compose network alias and open Scout. Pair,
   select the simulator by its robot ID and verify the browser displays
   live Gazebo RGB. Confirm both Pi entries remain offline.
2. While the Pi is selected, open separately paired Admin and walk the
   existing mixed-fleet journey. Restart Scout, stop and start the
   simulator through Admin, and return to the new camera source. After
   the acknowledged Stop, remove only the stopped test-owned Gazebo
   container, then use Admin Start to recreate it.
3. Verify actual Stop and Start receipts from the original SDK, with
   a different SDK session after restart. Confirm the Gazebo alias
   survives recreation. No simulator service pair may be created for a
   physical entry. Drive remains disarmed throughout.
4. Verify scoped cleanup. A running Gazebo container with a wrong
   address is a failure even if its own health probe passes.

```bash
python3 tests/acceptance/matrix.py --suite fleet mixed-relay-alias
```

## Original failure

Compose started the original Gazebo and SDK containers. The Gazebo
container had `sim` on the private network while the registry
specified `lab-sim-camera`. The paired Scout listed the simulator as
Offline. The browser failed before it could select a live camera.
[Original browser and Docker observations](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-06545f0e6ae9/mixed-offline.json)

The first host repeat reached both physical rows, the live simulator
and the real Admin 503 during Scout shutdown. The journey still
expected an old phrasing of that error and stopped there. It now compares
the alert with the actual 503 from the Scout service and still
requires the simulator's unavailable status and disabled Stop action.
[Alias repeat before updating the assertion](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-084a12f34ea5/mixed-offline.json)

## Hosted recovery

The revised Fleet launcher prepared only the `sim` profile. Docker used
`lab-sim-camera`, and the URLs and Compose project suffix still used
`sim`. Scout painted the actual camera, Admin observed Scout's real
503 and recovered after it returned, and the Stop and Start actions
each returned a matching original SDK zero receipt. The returned
camera and SDK sessions were new and Drive was disarmed. Both Pi
entries stayed offline.
[Alias restart](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-0a100ed4b35e/mixed-offline.json)
[Restored Scout camera](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-0a100ed4b35e/mixed-new-simulator-source.png)

The recreation repeat removed the stopped test-owned Gazebo container
after the SDK zero receipt. Admin Start created a different Docker
container with the same configured alias. The browser returned to
the simulator's new source while Drive remained disarmed.
[Recreation observations](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-2495a13a784f/mixed-offline.json)
[Camera after recreation](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-2495a13a784f/mixed-new-simulator-source.png)

Regression runs covered the standard mixed alias, cold-start Admin
with three simulators and the missing-key Memory overlay. The Memory
worker reached its recorded missing-key failure without paid inference.
The CLI also accepted a physical-only registry with zero simulator
rows and rejected duplicate aliases. Resolving the same prepared profile
through Docker Compose with the two aliases changed only the private
Gazebo alias. No simulator service published a host port.
[Default mixed run](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-6d941d1795b4/mixed-offline.json)
[Cold start](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-3c1899e99dcd/fleet-cold-start.json)
[Memory missing-key run](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-96d91a91eb39/memory-lifecycle.json)
[CLI verification](../../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-8bb8zglz/registry-cli-verification.json)

Eight owned deployments reached terminal teardown with no retained
containers, networks, image tags, volumes, sockets or listeners.
[Cleanup verification](../../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-62p_evda/cleanup-verification.json)
