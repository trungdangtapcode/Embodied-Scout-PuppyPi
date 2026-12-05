# Fleet Admin browser charter

Use separate operator and Admin browser sessions and a host-owned Compose
supervisor. Keep Alpha and Charlie online while the test changes Bravo.

1. Open Admin through the separately published port and sign in. From the
   operator origin, try the Admin action with the operator cookie. Confirm
   access is denied and the three running simulators are unaffected.
2. In the operator, hold Forward on Bravo. Press **Stop simulator** in a
   separate Admin browser context. Verify the maintenance latch, the receipt
   for the actual zero command and eventual Compose stop. Watch Alpha and
   Charlie's frame sequences advance while this occurs.
3. Press **Start simulator** and observe its real SDK/Gazebo health,
   published frames and an explicit return to disarmed control. Check that
   replay and stored captures survive. Verify a second stop/start produces
   a different camera source while using the same evidence store.
4. Exercise overlapping operations and a declared resource limit.
   Inspect the Admin error, terminal operation ID and untouched containers.
   Retry after releasing capacity. Capture a reproducible failure or the
   exact admitted resource calculation.
5. Kill the Bravo SDK and exercise stop behavior with no adapter receipt.
   Preserve the original failed receipt, independent camera monitoring and
   bounded state. Document any operation requiring host intervention.

Keep the runtime control guard independent from the service process.
A browser-visible running status requires observable camera/source readiness
and healthy Compose. Save stdout, browser evidence and owned teardown records.

Run the SDK-only case from three live targets. Arm Bravo and start a held
Forward input on the open Drive tab, then SIGKILL only its SDK container.
Observe the live camera, controller fault, authority and actual Compose
services. Request Stop in Admin and inspect its zero receipt. Try Start in
Admin and inspect whether the original SDK and Gazebo can produce a new,
fresh, disarmed session without intervention. Compare Alpha and Charlie's
frames and service identities. After recovery, hold and release Forward
again and measure displacement from Gazebo. Keep the failed start outcome
if any. The separate relay-loss case still exercises a missing camera.

## Supervisor loss during a real Compose operation

Keep the browser on the Admin inventory after the supervisor dies. The
live Scout socket should continue to show Alpha and Charlie advancing.
Show the deployment service outage separately and disable simulator
Start and Stop while no supervisor is available. Inspect Alpha's modules
and pause/resume its telemetry archive through the normal Admin controls.
Confirm that a direct lifecycle action is rejected while preserving the
original Bravo Start, its maintenance hold and the actual Compose process.
Restart the supervisor in the same browser session and continue the
interrupted-operation and explicit recovery checks below.

1. Stop Bravo in Admin and request Start. Observe the accepted operation
   ID, the maintenance hold and the actual Compose CLI child for that
   project. Pause that owned CLI briefly and SIGKILL the host supervisor.
2. Check that Admin reports its transport outage and Scout keeps Bravo
   locked. Alpha and Charlie keep their camera sessions and containers.
3. Launch a replacement supervisor while the original CLI is paused.
   Verify it retains the operation ID and rejects another Start/Stop
   while the original CLI still owns the operation.
4. Resume the original CLI. Inspect the terminal interrupted outcome
   and retained hold. An explicit Admin Start must confirm a fresh
   camera and original-SDK zero before letting Bravo return disarmed.

The test controls one CLI process belonging to its disposable project.
It captures operation responses and the real Compose state. A completed
container start does not prove that the interrupted Admin action finished.

### Supervisor loss after the SDK acknowledges Stop

Use `supervisor-stop-loss` on a disposable three-simulator Fleet. Start
Bravo moving through Drive and verify signed Gazebo travel and the original
SDK command counter. Submit Stop through Admin. Once the bridge observes a
new original SDK zero and the owning supervisor starts `docker compose stop`
for Bravo, pause that CLI and kill only the supervisor.

Check that Bravo stays disarmed and that Alpha and Charlie retain their
containers and camera sources. A replacement supervisor must keep the
original operation ID and reject overlapping Start while the paused Stop
CLI holds the operation lock. After the CLI exits, the original operation
must be marked interrupted with the hold still active. Compare the
correlated SDK zero recorded from Scout before the crash against the
receipt retained in the interrupted operation and displayed in Admin.
This receipt records the zero step. The interrupted state represents the
outcome of the whole operation. Neither is a physical stop measurement.

Use an explicit Admin Start to confirm fresh readiness and a new zero
receipt before releasing the hold. Verify disarmed Drive, then Arm
explicitly and measure a fresh Forward gesture and SDK Stop. Preserve the
first divergence, real process states and scoped teardown.

## Scout loss while the simulator supervisor remains live

Use the mixed Fleet with one real Gazebo and two offline Pi entries.
Keep the browser on the separately paired Admin after stopping only the
owned Scout container. An available simulator supervisor cannot
establish live robot health. The last observed rows should remain
identifiable, report that live status is unavailable and keep simulator
actions disabled. Restart only Scout and confirm the Admin session
resumes without re-pairing. The simulator retains its camera session,
both Pi entries return to Offline, and a newly paired operator sees the
simulator disarmed.

## Distinguish robot status from the module panel

The ordinary Fleet sequence in `runs/acceptance-fleet-80cfbb9386e6/`
reached the relay-loss hold. Bravo's row header displayed **Maintenance
hold**, and the open Modules panel had its own supervisor-unavailable
status. The browser assertion found both elements and stopped the
journey. The repeat targets the live status in the robot row header and
continues the existing operator and Admin steps without treating a module
notice as the robot's readiness. Keep the baseline screenshot and failure.

The full repeat `runs/acceptance-fleet-7d40b27c91a8/` passed. It kept the
relay-loss hold until Admin Start restored the real bridge, then ran the
separate SDK-only loss and recovery. Bravo moved 2.12 cm after a fresh Arm
and acknowledged a new zero. The budget stage refused an over-capacity
Start and later admitted the replacement within its 20-CPU reservation.
The audit verified all four browser reports and the teardown receipt.
