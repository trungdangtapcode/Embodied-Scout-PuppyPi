# Fleet Drive after abrupt browser loss

Pair in Chromium and select Alpha on the hosted Scout operator port. Keep an
independent observation connection to read the actual selected robot and its
two peers. Use the normal Drive UI, the Gazebo pose stream and the original
Hiwonder joystick SDK.

1. Arm Alpha and hold **Forward** until Gazebo reports displacement and the
   adapter has acknowledged a nonzero command. Send SIGKILL only to the
   test-owned Chromium browser process. Leave the operator host running.
   Observe the host disarm reason, new zero acknowledgement, original SDK
   status and later measured pose. Reopen Drive with the same authorized
   browser session and check that it awaits explicit Arm.
2. Repeat with a transport fault affecting only Alpha's control WebSocket.
   Pass through genuine messages to the real host, then retain one actual
   held-input heartbeat. Kill Chromium while an independent transport
   keeps the original upstream socket open. Measure the shutdown using
   the advertised lease and control tick, then deliver that unchanged
   heartbeat on the same original connection. Verify the rejection, lack
   of a new nonzero acknowledgement and unchanged disarmed authority.
3. Check that Alpha pose settles within 1 cm during a 500 ms sample window.
   Both peer cameras must keep advancing on their original source IDs.
   In the restarted browser, explicitly Arm, move and release. Inspect the
   new motion and final stop independently of the failed connection.
4. Arm and move again. With the pointer still holding Forward, activate
   the visible STOP button by keyboard. Check the request, next zero ACK
   and revocation before releasing the pointer. Verify that the pointer
   release cannot restore motion authority.

The adapter acknowledgement is a transport result. Original SDK observations
and measured pose are recorded separately. This isolates two failures on a
local simulator fleet. It does not qualify physical stopping distance or an
internet outage. Keep credentials and raw control authority out of artifacts.

### Evidence required by the default charter

Run `drive-loss` on the original Gazebo/SDK Fleet with no optional motion
probes or extra sweep selected. Check that the independent ModelStates
observer is active before Arm. For every completed Stop window, the
report must include the raw native motion, samples on both sides of the
zero ACK and cutoff, and verdicts for both the relay and native endpoint.
A missing native bracket cannot count as a successful run.

Compare the current default command before and after making native pose
evidence mandatory. Keep the input, deadlines and 1 cm thresholds. Use
the archived keyboard Stop with a passing relay endpoint and a failing
native endpoint as a separate counterexample. The browser matrix must
retain the actual disposition of each deployment and remove its resources.

The baseline `acceptance-fleet-f331e24e6a04` used the 16 cm/s input and
Alpha's 12-CPU, 20 ms diagnostic quota. With no optional probe flags it
completed all four gestures and the matrix reported PASS from relay
readback. The four native verdicts were absent.

The [archived recheck](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/drive-native-evidence-S2ed5k/archived-recheck.json)
recomputed the keyboard Stop and +170 ms direct loss from the raw
Gazebo callbacks. The relay distances of 0.70 and 0.75 cm passed,
while the native distances of 1.29 and 1.35 cm failed. A separate
0.23 cm native window passed. Removing the end samples from the
recorded traces failed all three coverage checks. The relocated
measurement code also reproduced seven complete stored controller
and SDK pulse timing windows from `acceptance-fleet-0b7df4bfa704`.

The rebuilt run `acceptance-fleet-fc4e4d4f068a` completed the same
four gestures without optional probe flags. The independent observer
collected 362 native samples and supplied all four ACK brackets. The
matrix reported **FAIL**. In the held-input keyboard STOP, the relay
endpoint was 0.16 cm and the native endpoint was 1.13 cm. In a separate
gesture the relay endpoint slightly exceeded 1 cm and the native gate
passed. The two checks remain separate. The native bracket uses a pose
22.7 ms before ACK and one 11.4 ms after the 500 ms cutoff. The relay's
first reported pose came 49.3 ms after ACK.
[Keyboard STOP measurements](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-fc4e4d4f068a/keyboard-stop-endpoints.png)

The expanded run `acceptance-fleet-25d237b13829` completed all eight
windows and kept controller evidence for seven moving stops. The
+95 ms and +170 ms browser-loss gestures failed the native 1 cm test
at 1.49 and 1.45 cm. The relay measured 0.79 cm for the latter.
Both rebuilt runs compared the same application source hashes as
the baseline. All three runs recorded successful teardown, and an
independent scan found no owned containers, image tags, networks,
sockets or listeners.
[Verification receipt](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/drive-native-evidence-S2ed5k/verification.json)

### Verify native coverage when pose samples are lost

Take an independently sampled Stop from a hosted run. Replay the real
positions and receipt timestamps untouched, and then withhold genuine
samples around ACK, midway through the window, and around the 500 ms
cutoff. Keep the same Stop and its original ACK in every replay. The
intact observation may receive an endpoint verdict. Each reduced stream
must fail the coverage check even if the sampled displacement is below
1 cm. The test places no fault on Scout, Gazebo, the SDK or the live
camera in this archived comparison.

The native reader wakes every 20 ms. Allow a 50 ms gap between
consecutive native poses from the pre-ACK pose through the first pose at
or after the cutoff. This includes both brackets and allows one missed
read plus 10 ms of jitter. Keep the distance calculation and both
original 1 cm checks. Do not apply this native-reader timing budget to
Scout's separately polled pose API.

```bash
node tests/acceptance/fleet/operator/drive/analysis/replay_stop_coverage.mjs \
  runs/acceptance-fleet-fc4e4d4f068a
```

In this trace the intact window had a 29.0 ms largest gap and passed at
0.326 cm. Withholding snapshots in the middle or around the cutoff
previously still produced a PASS with gaps of 195.9 and 210.4 ms. All
three reduced streams now have incomplete coverage, and the intact
verdict is identical. The before and after JSON records are in
`runs/acceptance-matrix-iv5ujdky/stop-coverage/`.

### Reverse at the same stop limit

Run the same eight-case loss and Stop sweep with **Reverse** at 25 cm/s.
Before each interruption, require a host command of −25 cm/s, an increased
original SDK command counter, and more than 2 cm of measured backwards
travel along the initial body axis. Require the retained payload in the
half-open case to come from the actual Reverse input. Match each zero
acknowledgement and SDK stop to the same session. Keep the 1 cm bound and
the original 500 ms windows. Use the same independent Gazebo pose and
controller observers as in the Forward sweep.

Report the direction and the existing planar endpoint for every case.
Separate subsequent motion on the simulation clock after the eight joint
controllers receive the matching setpoint. Compare with the previous
25 cm/s Forward evidence as two samples of gait phases. This diagnostic
uses the 12-CPU Alpha quota and 20 ms quota period from that run and keeps
the deployed controller and RPC limits fixed.

```bash
SCOUT_FLEET_ALPHA_CPU_PERIOD_US=20000 SCOUT_DRIVE_LOSS_GAZEBO_CPUS=12 \
SCOUT_DRIVE_LOSS_DIRECTION=reverse SCOUT_DRIVE_LOSS_SPEED_CM_S=25 \
SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 \
SCOUT_DRIVE_LOSS_WORLD_POSE_PROBE=1 \
  python3 tests/acceptance/fleet/matrix.py drive-loss
```

### Compare the two existing dynamics profiles

Run the full eight-case Reverse Stop sweep with independent native pose,
controller feedback and stamped model poses. In separate fresh Fleet
deployments, select `puppypi_published_specs_v1` and `vendor_cad_v1` for
Alpha. Both choices use the existing Gazebo scene builder. Keep the same
browser gestures, 25 cm/s input, original Hiwonder SDK, 12-CPU diagnostic
quota, 20 ms period, command deadlines, two 1 cm checks and peer camera
requirements. Verify the prepared and applied physical model receipts in
each run before comparing motion. Only Alpha is part of the comparison.

Retain the number of bracketed Stop windows, every original endpoint
verdict, the largest observed post-match excursions, and any motion or
startup failures. A missing motion prerequisite or missing pose window is
a failed comparison condition. The two profiles each change a bundle of
mass, inertia and actuator parameters. These independent browser trials
sample gait phases and can show profile sensitivity without identifying a
single parameter, certifying the underlying model, or replacing the gate.

```bash
SCOUT_DRIVE_LOSS_ALPHA_PHYSICAL_MODEL=vendor_cad_v1 \
SCOUT_FLEET_ALPHA_CPU_PERIOD_US=20000 SCOUT_DRIVE_LOSS_GAZEBO_CPUS=12 \
SCOUT_DRIVE_LOSS_DIRECTION=reverse SCOUT_DRIVE_LOSS_SPEED_CM_S=25 \
SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 \
SCOUT_DRIVE_LOSS_WORLD_POSE_PROBE=1 \
  python3 tests/acceptance/fleet/matrix.py drive-loss
```

Repeat with `SCOUT_DRIVE_LOSS_ALPHA_PHYSICAL_MODEL=puppypi_published_specs_v1`.
Run `analyze_joint_settling.py` on both artifact directories and verify
teardown of each deployment. Neither diagnostic setting changes the
default Fleet profile.

### Turns during browser loss and STOP

Repeat the eight-case sweep in separate left and right deployments. Use
**Turn left** or **Turn right** on the actual Drive pad. Before each fault
or Stop, verify the commanded yaw sign, zero planar command, an increased
original SDK command counter and at least 0.05 rad of measured rotation
in the requested direction. In the half-open case, retain the genuine
turn heartbeat and verify that it cannot restore planar or yaw control.

Keep the existing two 1 cm endpoint checks and the 500 ms windows.
Report signed yaw from the native sample before ACK to the sample at or
after ACK + 500 ms, and the largest wrapped yaw excursion from the first
post-ACK pose. Record rotation as diagnostic evidence. There is no
qualified angular stopping bound. Use the same original SDK and stop
receipts, and retain failures separately for each direction.
Run `analyze_joint_settling.py` on each artifact directory to measure
angular excursions after all eight controller instances have reported
their first matching setpoints, and within the final 100 ms of the
recorded window. This part uses native sample receipt times. The
separate stamped top-level pose comparison measures translation.

```bash
SCOUT_FLEET_ALPHA_CPU_PERIOD_US=20000 SCOUT_DRIVE_LOSS_GAZEBO_CPUS=12 \
SCOUT_DRIVE_LOSS_DIRECTION=left SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 \
SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 SCOUT_DRIVE_LOSS_WORLD_POSE_PROBE=1 \
  python3 tests/acceptance/fleet/matrix.py drive-loss
```

Set `SCOUT_DRIVE_LOSS_DIRECTION=right` for the paired repeat. The joystick
slider selects linear speed. Pure turns use the profile's configured yaw
rate, which the run reads from the actual host state.

### Compare body movement on the simulator clock

Run the unchanged eight-case 25 cm/s sweep with the controller subscriber
and a separate read-only subscriber to Gazebo Classic `~/pose/info`. The
top-level model pose comes from Gazebo's `PosesStamped`; the controller
state headers carry simulation time. Locate the first complete eight-joint
frame matching the latest published SDK Stop target, using only feedback
received after its publication. Bracket that frame with raw model poses on
the same simulation clock. Reject brackets wider than 50 simulated ms and
report the measured excursion from the first pose at or after the match.
The observation window still closes on the original host-side Stop window.
Keep the 1 cm around-ACK endpoint and its result separate. The new clock
comparison diagnoses residual movement without changing control behavior.

```bash
SCOUT_FLEET_ALPHA_CPU_PERIOD_US=20000 SCOUT_DRIVE_LOSS_SPEED_CM_S=25 \
SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 \
SCOUT_DRIVE_LOSS_WORLD_POSE_PROBE=1 \
  python3 tests/acceptance/fleet/matrix.py drive-loss
python3 tests/acceptance/fleet/operator/drive/analysis/analyze_joint_settling.py runs/acceptance-fleet-RUN_ID
```

For each stop, preserve distinct Gazebo ModelStates callback timestamps from
before the action until a fresh observation reaches at least 500 ms after its
correlated adapter ACK. Keep the original 500 ms endpoint check. Also report
the observed peak excursion after ACK, measured from the first post-ACK pose,
and the endpoint comparison from the last pre-ACK pose. Report the sample
spacing and any missing boundary so a repeated cached pose or an unobserved
interval cannot pass as zero displacement. These measurements use the
same-host callback receipt clock and remain separate from actual SDK stop
counter samples and the control lease.

The default charter subscribes read-only to original Gazebo ModelStates
inside the disposable Alpha container and samples its
latest actual callback at up to 50 Hz. The extra observer uses the same
model name and pose conversion as Scout. It has a bounded lifetime and
accepts no control commands. Record the local fault or STOP trigger,
adapter ACK and poses surrounding each. Keep the original browser/relay
check and the denser ROS observations in the same report.

Check the native 1 cm endpoint independently
from the relay's historical poll-to-poll window. Use the last native
callback before ACK and the first callback at or after ACK + 500 ms.
Record the callback brackets at both boundaries and the peak from the
first native post-ACK sample. Both endpoint comparisons must pass.
Missing bracketing samples fail the native check. The peak is a separate
diagnostic so transient displacement remains visible.

The older `SCOUT_DRIVE_LOSS_POSE_PROBE=1` option still requires the
expanded SDK timing and joint evidence checks. Native pose is always
required.

Before a new sweep, use the saved keyboard STOP window in
`runs/acceptance-fleet-vqloktFL/drive-loss-results.json` to check that
the relay pass no longer conceals the native endpoint failure. Confirm
the new assertions in a freshly hosted run with the same browser actions
and active original SDK. Retain both verdicts even if the failing scenario
varies with the sampled gait phase.

Set `SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1` for the same hosted test plus four
extra direct browser-loss trials. After the robot meets the same measured
Forward condition, request additional hold times of 45, 95, 170 and
240 ms before killing the browser. Record the actual duration for each
trial. These offsets sample different movement times without asserting
a measured gait phase. Use a fresh Chromium process and explicit Arm
for each trial. Keep the independent Gazebo observer active, check both
peer sources, and retain every window exceeding the original bound.

On the SDK-backed build, correlate the following same-host timestamps
with the original control and motion records.

- The relay's halt admission, when it actually revokes an armed epoch.
- The original zero callback's entry and return in the SDK wrapper.
  Keep the last moving-to-zero transition so an extra idle Stop cannot
  replace the measurement.
- The first Gazebo joint-target publication carrying that transition,
  with the same SDK session and increasing stop count.

Capture these for each running stop path and compare the native pose
samples after publication. Callback return and target publication are
observable stages. Joint and body settling have separate measurements.
Keep a missing correlation visible and retain failed displacement cases.

For the pulse and joint follow-up, inspect the first matching publication
and count each joint's actual board-accepted pulse written after callback
return. Also record the first matching publication with fresh accepted
writes on all eight joints when one exists. A held joint can legitimately
reuse a target. Measure Gazebo joint feedback against the exact initial
publication targets, report the smallest observed maximum joint error, and
record any interval within the existing joint readiness tolerance.
Keep a board write, a ROS publication and joint feedback separate. Rejected
SDK pulses need an independent regression because normal driving need
not produce them.

For the stop-duration follow-up, retain the duration that the acquired
board method passes for each accepted servo write. Record it alongside
the monotonic write time and the exact joint targets in the first and
latest changed stopped publications. Measure the body excursion and joint
feedback after the latest observed target change. Report the requested
durations remaining at that publication, with the native sample coverage.
These are SDK requests and Gazebo observations; they cannot establish
physical servo completion. Keep the existing endpoint assertion and
repeat the same browser loss, held socket, and keyboard STOP paths.

For the controller follow-up, set `SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1`
with the pose probe. Subscribe to the configured Gazebo effort controllers'
existing `state` topics without publishing commands. Record the applied set
point, joint position, velocity, effort, simulation stamp and callback receipt
time for each joint. The probe drains a bounded callback buffer with each pose
sample and records losses explicitly. Keep the same Chromium actions and
original 1 cm checks.

For each moving stop, match the latest changed SDK target to the first actual
state message with that set point for each joint at or after publication.
Report how many joints already matched before publication, the delay to the
last first match and the body excursion from the first pose after those
observations. Also record the joint velocity and target error in the matching
states. Matches at different times do not establish simultaneous convergence.
Missing state topic evidence and dropped probe samples are explicit diagnostic
failures. The receipt times bound what the observer saw, not the precise
execution time of the controller update or the end of physical motion.

Run the full sweep from the repository root.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 \
  bash tests/acceptance/fleet/run.sh drive-loss
```

Run the same sweep with the effort controller diagnostic.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 \
  SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 bash tests/acceptance/fleet/run.sh drive-loss
```

## Joystick speed boundaries

The standard sweep selects 16 cm/s. Run additional independent deployments
at the joystick slider's two supported extremes, 5 and 25 cm/s. Select
the actual slider value in Chromium and check the acknowledged host
command against it. Before each loss or Stop, require more than 2 cm of
signed forward travel from the measured starting pose and a newer
original SDK command count. A failure to move forward is a failed motion
precondition. Its missing Stop window stays unrun for that gesture.

Keep the same browser-loss, retained heartbeat and keyboard paths,
the original 500 ms endpoint windows, and the 1 cm threshold. Record
the first divergent step and the realized slider and command values.
Each speed starts from a fresh Compose deployment and world reset.

```bash
SCOUT_DRIVE_LOSS_SPEED_CM_S=5 SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 \
  SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 python3 tests/acceptance/fleet/matrix.py drive-loss
SCOUT_DRIVE_LOSS_SPEED_CM_S=25 SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 \
  SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 python3 tests/acceptance/fleet/matrix.py drive-loss
```

## Foot–floor contact follow-up

Repeat the browser sweep at 25 cm/s using the optional native
contact observer. The observer subscribes to Gazebo's existing physics
contacts topic. It keeps the collision names, the actual contact points,
the summed force on the robot side of the pair, simulation time and the
local receipt timestamp. It does not publish commands or modify the scene.
At most one observation every 10 ms is saved. A missing or empty observer
run fails the diagnostic explicitly.

Compile the observer in a short-lived container of the selected Gazebo
image before starting the Fleet. Mount the resulting binary with the
prepared Alpha profile. During the browser journey Alpha runs the
observer without a compiler in the live simulator. Preserve the built
binary hash, build log and the same sample cadence and stop checks.
The observer's transport load remains part of this diagnostic.

Set `SCOUT_DRIVE_LOSS_CONTACT_SOURCE=ground-plane` with the contact probe
enabled to use the bounded native sampler from the wall-and-cube journey.
It selects the installed `ground_plane` model's collision shapes through
the original Gazebo contact manager. This variant checks foot and chassis
contact against the floor. Use the global observer when the diagnostic
requires contacts with other objects. Both paths retain the incoming
simulation stamp and force components. The source selection does not
alter Drive gestures, contact geometry or the distance limit.

For each moving stop, compare observed support and robot contact forces
between the last controller target receipt and ACK + 500 ms. Separate
foot–floor pairs, chassis contact and contact with room objects. Gazebo
ODE 11.15.1 publishes these force components in the collision link frame.
Use their frame-invariant magnitude unless a separately verified link
orientation is available at the same simulation stamp. Contact observations
and body motion do not establish causal propulsion or physical foot forces.

```bash
SCOUT_DRIVE_LOSS_SPEED_CM_S=25 SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 \
  SCOUT_DRIVE_LOSS_CONTACT_PROBE=1 SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 \
  python3 tests/acceptance/fleet/matrix.py drive-loss
```

Read the saved contact data using `python3 tests/acceptance/fleet/operator/drive/analysis/analyze_contacts.py <run>`.
The analyzer preserves missing windows and counts sampled contacts after
the last first matching controller state. The reported force statistic is
the sum of individual foot–floor force magnitudes in one sample.

For an SDK deadline that interrupts this journey, rerun with
`PUPPYPI_SDK_RPC_TRACE=1`. The simulation Compose layer forwards that
diagnostic setting to the original SDK guest. Match the latest bridge RPC
failure with the SDK guest's slow or failed request in `alpha.log` using
the exact `deadline_monotonic` value sent on the wire. A missing match
leaves the guest-side request progress unknown. Keep the browser gesture
and 50 ms RPC deadline fixed.
When a connection ends, trace mode also retains its last successful
response timing if it did not meet the usual slow-call logging condition.
The bridge's `request_sent_monotonic` and the guest's end time are sampled
after their respective socket sends return. Compare the guest's header
read to the bridge's request send. This interval includes transport and
guest scheduling. The bridge can still encounter the deadline before
consuming the framed reply.
Trace mode can affect timing. Record it as a diagnostic variation and
report a missed movement precondition separately from a measured stop.

### Bridge-side receive timing

With SDK RPC tracing enabled, record the bridge's userspace receive
start, parsed header, complete frame and JSON decode on the exact
failed RPC. Sample the bridge thread's CPU time, context switches and
Linux schedstat around the receive interval. Log one record per
failed request and do not log payloads. Match the guest send by the
exact deadline. The receive timestamp includes the time before Python
can resume execution after a socket read. Scheduler counters cover the
whole observed interval and cannot locate a particular wake-up.
[Linux scheduler statistics](https://docs.kernel.org/6.6/scheduler/sched-stats.html#proc-pid-schedstat)

Repeat the 16 cm/s sweep with the same 12-CPU Alpha quota and native
pose, controller and contact probes. Compare any natural miss with the
deliberate SDK pause in the standard recovery charter. Keep the 50 ms
RPC timeout, 300 ms guest watchdog, and 1 cm stop bound fixed. Report a
missing timing mark as an unobserved phase, and preserve a missing
kernel counter as unknown. Keep the trace off by default.

Repeat at the selectable 25 cm/s boundary with the deployed eight-CPU
quota. Keep the same browser actions and observation set. Record this
as its own speed/budget case so a failed precondition does not count
as a measured Stop or qualify 16 cm/s.

If that run shows throttling around a bridge receive failure, keep
Alpha at eight CPUs and repeat with quota renewed every 20 ms.
The previous 100 ms budget permits longer bursts and a longer wait
for replenishment once the group exhausts its quota. Set explicit
`cpu_period: 20000` and `cpu_quota: 160000` in the disposable Compose
overlay, and charge the same eight CPUs in the supervisor. Keep
Bravo, Charlie and the SDK containers on their usual settings.
Confirm the effective `cpu.max` and compare natural misses, wall-clock
phase marks, completed Stop windows and measured endpoints. One
independent run cannot establish an absence of timeout or an effect
on locomotion.
[Linux CFS bandwidth control](https://docs.kernel.org/scheduler/sched-bwc.html)
[Docker CPU quota and period](https://docs.docker.com/engine/containers/resource_constraints/#configure-the-default-cfs-scheduler)

```bash
PUPPYPI_SDK_RPC_TRACE=1 SCOUT_DRIVE_LOSS_GAZEBO_CPU_PERIOD_US=20000 \
  SCOUT_DRIVE_LOSS_SPEED_CM_S=25 SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 \
  SCOUT_DRIVE_LOSS_CONTACT_PROBE=1 SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 \
  python3 tests/acceptance/fleet/matrix.py drive-loss
```

Read the completed observations using
`python3 tests/acceptance/fleet/operator/drive/analysis/analyze_sdk_receive.py <run>`.
For a natural timing miss, an optional host sampler reads only the
test-owned Alpha CPU quota and throttling counters at a 20 ms target
interval for at most 6,000 samples. The analyzer retains the actual coverage
around the failed RPC. Cgroup-level throttling covers sibling
threads and does not prove the bridge was throttled.

### Gazebo CPU budget under contact observation

Repeat the 25 cm/s sweep with the same observers, gesture sequence and
deadlines. Compare Alpha Gazebo's standard eight-CPU quota with a
twelve-CPU quota on a separate disposable run. The change applies to
Alpha Gazebo only and is included in the test supervisor's reservation.
Record CPU throttling counters on both sides of a fault and retain the
exact bridge and SDK deadline correlation when available.

```bash
PUPPYPI_SDK_RPC_TRACE=1 SCOUT_DRIVE_LOSS_GAZEBO_CPUS=12 \
  SCOUT_DRIVE_LOSS_SPEED_CM_S=25 SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 \
  SCOUT_DRIVE_LOSS_CONTACT_PROBE=1 SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 \
  python3 tests/acceptance/fleet/matrix.py drive-loss
```

This diagnostic leaves the 1 cm stop requirement and the deployed
resource profile in place. It records whether increased runtime CPU
headroom permits the measurement.

Run the same contact and controller probes at the standard 16 cm/s to
compare with the relay-only journey. Inspect the nearest native pose
samples around ACK and keep the 1 cm endpoint check. Separately report
motion after the last changed controller target. The 25 cm/s boundary
still requires its own stop measurements.

```bash
PUPPYPI_SDK_RPC_TRACE=1 SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 \
  SCOUT_DRIVE_LOSS_CONTACT_PROBE=1 python3 tests/acceptance/fleet/matrix.py drive-loss
```

### Foot velocity at the floor after Stop

Repeat the 25 cm/s Chromium sweep with the 12-CPU Alpha diagnostic
profile, the original SDK and the same Stop acceptance limits. Before
arming, verify actual link motion samples and foot contacts are arriving.
Record the Gazebo link origin, world linear velocity at that origin and
world angular velocity from the existing ROS LinkStates publisher. Save
at most one observation per 10 ms sampling interval, with a bounded
buffer drained by the pose observer. Attach each floor contact to its
actual collision-owning link, including Gazebo's fixed-joint reduction.

For each Stop, use the interval between the first and last sampled
body poses after all eight effort controllers first report their new
targets. For each point touching the flat ground plane, estimate its
horizontal velocity as the XY component of `v + ω × (contact − origin)`.
Use the nearest received link observation within 15 ms. LinkStates has
no simulation timestamp, so preserve both receipt times and the
contact simulation stamp. Report pairing coverage, missing points,
receipt-time difference and sampled horizontal speeds. Samples describe
simulation contact kinematics and cannot establish the cause of
displacement or a distance slid on hardware.
[Gazebo ROS LinkStates publisher](https://github.com/ros-simulation/gazebo_ros_pkgs/blob/cd9cc952402375be5f274f39b29399c4087aa839/gazebo_ros/src/gazebo_ros_api_plugin.cpp#L2191-L2245)
[Gazebo Link velocity contract](https://github.com/gazebosim/gazebo-classic/blob/b22c6e15e52299865b31093b8feebc9ca19e26e8/gazebo/physics/Link.hh#L226-L250)

```bash
PUPPYPI_SDK_RPC_TRACE=1 SCOUT_DRIVE_LOSS_GAZEBO_CPUS=12 \
  SCOUT_DRIVE_LOSS_SPEED_CM_S=25 SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 \
  SCOUT_DRIVE_LOSS_CONTACT_PROBE=1 SCOUT_DRIVE_LOSS_FOOT_KINEMATICS=1 \
  SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 python3 tests/acceptance/fleet/matrix.py drive-loss
```

### Joint position and motion after target receipt

Analyze the original raw pose-probe records from the 25 cm/s sweep.
Repeat the full Chromium sweep at 16 cm/s with the same 12-CPU Alpha
diagnostic quota, native probes and original SDK. Keep the deployed
controller profile and both existing 1 cm endpoint assertions.

For every moving Stop, start at the first observed body pose after
all eight controllers report the latest changed target. End at the
same measured native pose after the ACK window used in the earlier
analysis. Match recorded joint positions to the exact eight SDK
targets. Report the best and last maximum joint error, number of
joint snapshots within the existing readiness tolerance and measured
angle changes. The readiness tolerance is a reference for this
analysis and does not change the Stop acceptance gate.

Group the effort-controller feedback by its original simulation
timestamp to measure the angular speeds and requested effort reported
alongside exact setpoints. Use complete snapshots of all eight joints,
track omitted snapshots and reject conflicting repeats. Compare early
and final windows to distinguish transient joint motion from remaining
position error. Preserve the latest body pose movement and joint
movement on the same sample interval. Pose time is based on host
receipt and controller velocities are stamped with simulation time.
Receipt overlap can show concurrent motion, with no causal assignment
to a joint or ground contact. Split the native endpoint displacement
vector at the first body pose after all eight target receipts. Report
each segment's signed projection onto the total endpoint vector and
each observation's time relative to ACK. Negative projections indicate
a reversal along that direction. The projections locate displacement
in the trace and do not estimate how much any component caused.
[ROS effort controller state publisher](https://github.com/ros-controls/ros_controllers/blob/c2348e85abf35cf33cf654a84d61db206abe9a73/effort_controllers/src/joint_position_controller.cpp#L190-L242)

```bash
PUPPYPI_SDK_RPC_TRACE=1 SCOUT_DRIVE_LOSS_GAZEBO_CPUS=12 \
  SCOUT_DRIVE_LOSS_SPEED_CM_S=16 SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 \
  SCOUT_DRIVE_LOSS_CONTACT_PROBE=1 SCOUT_DRIVE_LOSS_FOOT_KINEMATICS=1 \
  SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 python3 tests/acceptance/fleet/matrix.py drive-loss
```

Read the saved probe and browser records with
`python3 tests/acceptance/fleet/operator/drive/analysis/analyze_joint_settling.py <run>`.

At 16 cm/s, repeat once with `SCOUT_DRIVE_LOSS_FOOT_KINEMATICS` unset.
Keep native pose, effort and physics contact observations, quota, stop
cases and gates intact. Compare the largest wall-clock publication-to-
target-receipt delay and how many native endpoints exceed 1 cm. The two
separate sweeps can expose failure without the LinkStates subscriber.
They cannot estimate its isolated overhead across different gait and
load samples.

### Wake the bridge on an armed Stop

The bridge normally checks for newer joint feedback every 20 ms. An
armed Stop releases authority immediately, then the existing SDK worker
sends zero on an eligible tick. Wake that same worker when an armed
Stop is admitted and again when it has a newer joint-state stamp.
Coalesce the wakeup into one pending flag and permit at most one early
tick within each regular interval. Keep the single SDK RPC
owner, the fresh feedback and clock checks, and the normal tick
deadline. Send the original forced zero before a newly armed command.
An SDK call already in flight can finish and cannot publish revoked
motion. An idle Stop retains the existing periodic path.

Host the rebuilt Fleet and repeat all eight gestures at 16 cm/s with
the same 12-CPU Alpha diagnostic quota and contact/controller probes.
Use the same 1 cm gates. Record when the first matching published
stop target came from a tick started ahead of its regular deadline,
the number of such observations, and the original SDK callback and
pose brackets. Require at least one observed expedited SDK stop in
this diagnostic. Runtime wakeup depends on the gesture and physics
phase, so individual cases can still run on the regular deadline.
Repeat the SDK timeout recovery and the original SDK stop/rearm
ordering scenario to check that waking the worker does not bypass
fault handling or allow revoked movement.

```bash
PUPPYPI_SDK_RPC_TRACE=1 SCOUT_DRIVE_LOSS_GAZEBO_CPUS=12 \
  SCOUT_DRIVE_LOSS_SPEED_CM_S=16 SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 \
  SCOUT_DRIVE_LOSS_CONTACT_PROBE=1 SCOUT_DRIVE_LOSS_REQUIRE_EXPEDITED_HALT=1 \
  SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 python3 tests/acceptance/fleet/matrix.py drive-loss sdk-timeout-recovery
```

### Attribute elapsed time in the original SDK halt

Use the same eight browser gestures at 16 cm/s with the existing
12-CPU diagnostic quota, its default CPU period, and the read-only
controller and stamped world-pose probes. Keep both endpoint gates.
Record the first divergent action and keep every completed window.

```bash
PUPPYPI_SDK_RPC_TRACE=1 SCOUT_DRIVE_LOSS_GAZEBO_CPUS=12 \
  SCOUT_DRIVE_LOSS_SPEED_CM_S=16 SCOUT_DRIVE_LOSS_CONTROLLER_PROBE=1 \
  SCOUT_DRIVE_LOSS_WORLD_POSE_PROBE=1 SCOUT_DRIVE_LOSS_DIRECT_SWEEP=1 \
  python3 tests/acceptance/matrix.py --suite fleet drive-loss
```

Use `analysis/analyze_sdk_receive.py` against the deployment directory.
For each moving halt, join the opt-in bridge and guest trace at the same
monotonic request deadline. Require the same original SDK snapshot
sequence and stop counter as the first target publication. Observe relay
admission to RPC start, guest receive and lock wait, callback return,
bridge decode and first target publication. The guest's send-return mark
and the bridge's decode mark run on different threads. Either thread can
resume first after the kernel delivers the reply.

Use `analysis/analyze_joint_settling.py` on the same directory. Identify the
first target, first target with all eight writes after the zero callback,
and latest observed changed target. Require a complete matching controller
frame and report missing stages. Keep native pose displacement, the
original SDK's requested durations and the stamped model excursion
separate. A matched setpoint establishes controller receipt. The original
physical actuator response remains outside this measurement.

### Separate the motion before and after the zero acknowledgement

Replay an existing hosted run with `node tests/acceptance/fleet/operator/drive/analysis/analyze_stop_trigger.mjs <run-directory>`.
Use the trigger and acknowledgement from each completed browser gesture and
the original Gazebo callback receipts. Reproduce the saved native endpoint and
confirm the trigger and ACK sample identities against the raw trace. Record
trigger-to-ACK wall time and the sampled distance between the last poses at
each boundary. A half-open trigger is the start of heartbeat withholding.
The other triggers are harness timestamps before issuing process termination
or activating STOP. Explicit STOP after release begins with neutral input.

Use the native sample gap limit for the trigger interval and mark intervals
that share a pose as unresolved. Record the sample ages so an endpoint is
not interpreted as exact motion at an event. The published native 500 ms
distance verdict stays independent. Callback receipt is not a stamped Gazebo
physics event or a physical stop measurement.

### Measure scheduling at the existing Drive lease deadline

Use the half-open journey in the hosted `drive-loss` case at the current
lease and motion settings. Retain a real heartbeat on the upstream socket
and stop the browser. Match the watchdog receipt to the same motion intent
and its last accepted sequence. Require a host monotonic deadline and the
first control-loop observation of expiry at or after that deadline. Save
the watchdog receipt, the host zero ACK and the rejection of the delayed
heartbeat. Use the host monotonic observations to calculate scheduling
lateness. Preserve the independent pose and SDK evidence and 1 cm verdict.

For the deadline-aware control-loop update, compare the fixed-tick baseline
with a fresh Fleet using the same config and observers. The periodic send
wait is capped at the remaining time on the active lease. A new command,
release or STOP still wakes the worker through the existing event. Preserve
the original zero path, stale input rejection and explicit rearm. Report
lateness and endpoint displacement separately even if they disagree.

Only expirations observed by the sending loop appear in this receipt.
An explicit STOP, disconnect, or expiry first observed while validating
an API request uses its own existing path. The receipt carries no motion
authority, does not move the deadline, and cannot establish physical stop.

## Stop followed by a new Arm before the next SDK sample

Run the original ARM SDK guest using the expanded URDF captured from a hosted
Gazebo session. Initialize the bridge adapter with the SDK's reported initial
joint targets. This focused diagnostic controls the interval between two adapter
ticks and measures SDK callbacks. It does not sample Gazebo or physical motion.

1. Arm an epoch and issue Forward through the same authority and adapter used
   by the Gazebo bridge. Observe an active SDK sample.
2. Between ticks, revoke the epoch, request Stop, then explicitly Arm a fresh
   epoch and admit another Forward command. Take the next SDK sample. It must
   acknowledge the original moving-to-zero callback and expose inactive joint
   targets before consuming the newly admitted command.
3. Take the following sample with the fresh epoch still valid. The command
   counter must advance once and the stop counter must retain the previous
   sample's stop. Another tick with no new input must not replay that command.
4. Repeat the between-tick sequence and revoke the second newly queued epoch
   with another Stop before sampling. Neither following sample may consume its
   queued Forward. Record sample counters, source IDs and the callback record.
5. While moving in another epoch, prepare the bridge's next Forward sample
   with a new sequence. Revoke that epoch after preparation and before the
   adapter claims the sample for the SDK socket. Include a maintenance
   receipt and admit a fresh explicit Arm and Forward before sampling.
   Confirm the prepared Forward never reaches the SDK. The first SDK sample
   acknowledges zero against the maintenance receipt. The fresh Forward is
   allowed in the following sample. A sample already claimed by the socket
   path is a distinct in-flight case.
6. Apply the real bridge publication policy to the SDK samples in that
   interleaving. Record that a moving sample from the old epoch remains
   ineligible after the new Arm. The SDK-confirmed zero sample must be
   eligible across the epoch change, followed by moving targets from the
   fresh epoch. Ordinary inactive samples are still epoch-bound. This
   diagnostic checks the policy using real SDK outputs; the hosted browser
   suite separately observes the ROS publications and controller states.
7. Submit neutral from the moving epoch and confirm the first zero reaches
   the original callback. Submit two more admitted neutral intents while
   armed and idle. The original command and stop counters must stay fixed.
   Send an explicit halt from idle and require a new SDK stop confirmation.

```bash
PYTHONPATH=.:scripts CUDA_VISIBLE_DEVICES=-1 .venv-dev/bin/python \
  tests/acceptance/fleet/operator/drive/probes/sdk_stop_order.py --urdf /path/to/session/robot.urdf
```

## Ground-plane scoped repeat on the original SDK

The standard matrix run `runs/acceptance-matrix-9sc_0cv8/` failed in the
first held-Forward movement precondition. The original SDK response was
received at 52.1 ms against 50 ms. The harness did not terminate the
browser for a loss trial or measure a Stop window. Teardown passed.

The diagnostic run `runs/acceptance-fleet-b9105dc0a125/` used the split
6.5/1.5/2 CPU layout with four render workers, the bounded native
ground-plane sampler and the existing controller and stamped-pose probes.
It exercised all eight browser windows at 16 cm/s and recorded 1,618
contact samples from `ground_plane::link::collision`. Its 741 native pose
and 979 stamped pose samples covered all recorded endpoint windows. The
SDK stayed healthy through the final disarm. Four native endpoints still
exceeded 1 cm, with a maximum of 1.66 cm. Three separate relay endpoint
checks also failed. Teardown passed. This diagnostic does not replace the
standard deployment verdict.

The exact stamped pose brackets around the last first matching controller
target were 17–19 ms for the four failed native endpoints. Peak excursion
from the first stamped pose after that match was 0.36–0.54 cm. Projected
onto the eventual endpoint direction, 1.15–1.63 cm was already present at
the first receipt-time pose after the match. The remaining contribution to
the final projected endpoint was 0.03–0.18 cm. These metrics use distinct
origins and measure motion at sampled times.

Each failed case's first zero-associated publication carried eight held
targets from before the SDK callback returned. The original callback ran
for 0.33–0.44 ms. Its return to the latest accepted pulse in the final
changed publication took 10.7–24.5 ms. The last pulse to bridge publication
took a further 9.5–20.7 ms. The larger displacement precedes the complete
target match. A shorter delivery interval has an observable timing target,
but the measurements do not show that it meets the 1 cm criterion.
The accepted pulses are targets and do not prove physical servo response.

The three derived reports are in `runs/drive-loss-ground-contacts-3yUGOZzy/`.
They retain the transport, native pose, and original actuator observations
separately. The same timing and distance thresholds remain in force.

## Compare the bridge period at 10 and 20 ms

Use `SCOUT_DRIVE_LOSS_BRIDGE_PERIOD_MS=10` and `20` in two private Fleet
runs. Keep the 16 cm/s browser input, all eight Stop gestures, the
6.5/1.5/2 CPU allocation, four render workers, the 50 ms SDK deadline,
and the native ground, controller and stamped-pose samplers. The original
vendor joint-state controller advertises at 100 Hz in simulation. The
bridge still requires a newer actual joint stamp before requesting an SDK
sample. Record the configured period, measured snapshot cadence, latest
accepted pulse age at publication, endpoint distances and any terminal
fault. The matrix excludes this diagnostic from canonical Drive-loss
credit. A faster bridge sample alone cannot qualify the 1 cm gate.

The pinned device `puppy.py` with SHA-256
`eb706f48115e51be034ada9a29fe77e6b46b506d8dacf0eaed39f5890cd7950d`
uses `move_stop(servo_run_time=100)` and `stance_config` in the neutral
branch of `VelocityAutogaitFun`. Its zero-millisecond `move_stop` occurs
after a standing or self-balancing preparation sequence. This diagnostic
keeps the original joystick neutral function and original servo outputs.

Both hosted Chromium runs completed all eight cases with the original SDK
and no controller fault. The generated Compose overlays were identical
after normalizing the Alpha directory. The prepared profile differed in
the bridge period and the per-run image tag and artifact directory.

| Bridge period | SDK snapshots/s | Median / max latest pulse to publication | Native 1 cm failures | Largest native endpoint |
|---|---:|---:|---:|---:|
| 10 ms | 88.10 | 8.93 / 12.38 ms | 4 of 8 | 1.56 cm |
| 20 ms | 49.45 | 14.99 / 24.99 ms | 2 of 8 | 1.25 cm |

The snapshot rates use actual SDK sequence increments and simulator-host
monotonic snapshot timestamps over roughly 14 seconds per run. The pulse
timing covers seven moving stops per run, from the latest accepted pulse
in the changed target to its bridge publication. Different gait phases
and wall scheduling remain uncontrolled. The shorter period reduced this
measured transport interval and did not pass the stopping-distance gate.
These runs cannot establish that it caused the endpoint difference.

The browser reports are in `runs/acceptance-fleet-0fef74f4a58f/` and
`runs/acceptance-fleet-98db59aa427a/`. The paired calculation is
`runs/drive-stop-cadence-jKOhRxLh/comparison.json`. Both deployments passed
teardown. The regular 20 ms bridge period remains selected for the app.

## Vary when Alpha loses the browser heartbeats

Use `SCOUT_DRIVE_LOSS_HALF_OPEN_SWEEP=1` with the same 16 cm/s
command, original 20 ms bridge profile, SDK timing limits, and
500 ms measurement window. After the four regular actions, repeat the
half-open journey with 45, 95, 170 and 240 ms added after observing
initial forward displacement. Record the actual added hold for each case.
This varies loss timing during the real gait. The offsets do not identify
the exact SDK gait phase.

Keep the real upstream connection open, wait for the original watchdog
and SDK halt confirmation, then deliver the original retained heartbeat.
Require rejection, no new nonzero SDK command, no restored Arm, and a
complete native pose window. Run the separate Camera checks for Bravo
and Charlie. Recompute the original native verdict from the saved pose
samples, then compare the first post-ACK sample with the accepted endpoint.
This comparison quantifies sampling sensitivity and preserves the original
acceptance rule. Compare relay ACK, original SDK callback, first target
and refreshed target timestamps. Keep the sweep out of canonical results.

The December 5 canonical repeat reached all four operator actions on the
combined Gazebo runtime. Direct loss, explicit Stop and keyboard Stop
passed the native endpoint criterion. Half-open loss failed at **1.41 cm**
in the native 500 ms window. The console rejected the delayed heartbeat
with `NOT_CONTROLLER` and kept Alpha disarmed. The watchdog detected
lease expiry 4.62 ms after its scheduled deadline. The native poses show
3.57 cm between the sample before withholding began and the last sample
before the ACK, over a 298 ms trigger-to-ACK interval.

Replaying the raw Gazebo samples reproduced the failing verdict. The two
samples around the ACK were 19.97 ms apart and 0.40 cm apart. The first
sample received after the ACK still measured **1.02 cm** to the end of
the window. These are receipt-clock measurements. The SDK callback
started 9.39 ms after the ACK. The bridge published the first SDK target
16.35 ms after the ACK, with zero of eight accepted joint writes from
after the callback. It published a refreshed set of eight at 42.11 ms.
The run used the original SDK and completed cleanup. These observations
show the delay between the relay acknowledgement and new joint targets.
The effect of each stage on the final displacement needs a controlled
comparison.

[Canonical browser results](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-3b349c887bb7/drive-loss-results.json)
[Raw pose comparison](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-3b349c887bb7/ack-bracket-comparison.json)

The sweep ran on the split 6.5/1.5/2 CPU Alpha layout with four render
workers and both effort-controller and stamped-pose observers. All eight
browser cases reached the original SDK. All five half-open cases rejected
the retained heartbeat with `NOT_CONTROLLER`. Alpha remained disarmed, no
new nonzero SDK command was recorded, and the two peer cameras advanced.

| Extra hold requested | Extra hold observed | Native endpoint | After first post-ACK pose | First refreshed target after ACK |
| ---: | ---: | ---: | ---: | ---: |
| 0 ms | <1 ms | 0.11 cm | 0.28 cm | 21 ms |
| 45 ms | 54 ms | 0.05 cm | 0.12 cm | 21 ms |
| 95 ms | 103 ms | 0.75 cm | 0.23 cm | 24 ms |
| 170 ms | 179 ms | 0.60 cm | 0.38 cm | 21 ms |
| 240 ms | 250 ms | **1.25 cm** | 0.69 cm | 13 ms |

The 240 ms case had the shortest delivery time to the first target with
eight post-callback writes. The last changed target followed about 32 ms
after the ACK, and all effort controllers reported that target about 3 ms
later. The native receipt-time endpoint still failed. From the first
source-stamped pose after the final target match, peak excursion was
0.53 cm. The sweep therefore leaves the 1 cm gate open despite a case
with faster SDK delivery. The relationship between loss timing, starting
motion and endpoint warrants measurement across additional gait states.

[Sweep browser trace](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-2066233013ce/drive-loss-results.json)
[Raw pose replay](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-2066233013ce/ack-bracket-analysis.json)
[Controller and stamped pose join](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-2066233013ce/joint-settling-analysis.json)

A second canonical run after the harness refactor passed all four
operator actions on the unchanged combined runtime. The native endpoints
were 0.62 cm for direct loss, 0.80 cm for half-open loss, 0.15 cm for
explicit Stop and 0.30 cm for keyboard Stop. Peer camera isolation,
explicit rearm, stale heartbeat rejection and teardown passed. The
canonical receipt is a verified pass for this execution. The earlier
1.41 cm canonical endpoint and 1.25 cm sweep endpoint remain reproducible
from their saved data. The product controller was unchanged between
these runs, so the contrasting outcomes leave stopping repeatability
open.

[Second canonical receipt](../../../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-jopvjamg/matrix.json)
[Second canonical browser results](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-8061505c3abd/drive-loss-results.json)
[Pose replay for all 16 stop windows](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-8061505c3abd/ack-bracket-comparison.json)

The later rebuilt-image repeat passed all four canonical stop actions.
Native endpoint distances were 0.20, 0.31, 0.48 and 0.68 cm for direct
loss, half-open loss, explicit Stop and keyboard Stop. The same matrix
also passed the rear-wall and orange-cube collision journeys with actual
Gazebo contact samples and zero acknowledgements. Both deployments
teardown cleanly. The earlier failed motion windows still establish
variation across loss timing on the unchanged controller.

[Rebuilt-image Drive matrix](../../../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-j840wxcj/matrix.json)
