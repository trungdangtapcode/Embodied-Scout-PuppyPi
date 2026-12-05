# Drive into the wall and cube in Gazebo

Use the regular hosted three-robot Fleet with Gazebo and the original
Hiwonder SDK. Pair in Chromium and select Alpha in the furnished room.
Keep both peers online so their camera and SDK sessions can be compared.
This case covers simulated contact and the browser camera at contact.

1. Save the free-space camera view. Use **STOP** and wait for fresh
   zero acknowledgement before each approach. In the disposable Alpha
   container only, call the native Gazebo pose service once to initialize
   the two previously recorded disarmed fixtures. Use the native pose
   stream to check placement. All movement after placement goes through
   the browser controls. The initial fixture locations come from the
   [original wall and cube investigation](../../../../../docs/review/2026-12-02-gazebo-near-contact.md).
2. Read the current room SDF from the running Alpha container. Obtain the
   outer X boundary of the wall trim and the rotated cube from the actual
   static box colliders. Keep the computed plane and its source hash in
   the run report. The boundary check follows the simulated body origin
   along the approach axis.
3. Arm, hold **Forward** at 16 cm/s and watch the actual body approach
   the obstacle. Verify a newer SDK command, at least 1 cm of measured
   approach and contact at the expected collision body on two native
   physics messages. Continue the held input briefly after first contact.
   Capture the active Drive screen. The measured body origin must stay
   on the approach side of the wall or cube bound. Contact with the
   floor alone does not qualify this case.
4. Release and use **STOP**. Verify the next zero ACK, disarm, an advanced
   SDK stop count and a current camera. Preserve the entire native pose
   and contact receive windows. Repeat with the other obstacle and
   compare the two peers' camera IDs and SDK counters.

Review near-contact screenshots for visibility and clipping. The automated
check verifies the body-origin bound, real contact, camera availability,
and motion authority. It does not prove whole-mesh clearance, all viewing
angles or physical collision behavior. A simulator fault or missing
positive contact evidence fails the corresponding journey.

```bash
SCOUT_OPERATOR_PORT=18581 SCOUT_ADMIN_PORT=18584 \
  python3 tests/acceptance/fleet/matrix.py drive-obstacles
```

The isolated short-period diagnostic passed in
`runs/acceptance-fleet-8e6653fcbd43/`. Gazebo's effective Alpha
quota was `160000 20000` and the SDK group reported `200000 100000`.
The observer recorded 23 native contact messages at each obstacle.
The measured body origin stayed within both approach bounds, and
both approaches recorded a new Stop acknowledgement.

The cgroup samples under `runs/acceptance-matrix-l35fft4f/` recorded
586 additional throttled periods in Gazebo and nine in the SDK over
the sampled deployment. The pass occurred with those throttles present.
This is one isolated short-period result. The standard-period
failures above and the independent stopping-distance gate remain open.

The default-period run in `runs/acceptance-fleet-7124b806ced0/`
failed before the first contact with an SDK wall/simulation clock
envelope fault. Other test fleets were active on the same host.
The isolated repeat in `runs/acceptance-fleet-657e7490680b/` also
failed before contact. Its SDK response arrived after 52.09 ms against
the 50 ms limit. The final read showed disarmed Drive, a camera frame,
and a Stop acknowledgement. This repeat removes the
other test stacks from the observation while the host remains shared.
It does not establish the cause of either timing fault.

If the standard period faults before contact, preserve the failed
run and repeat at the same eight-CPU cap with a 20 ms Alpha period,
as qualified separately in the [receive timing charter](drive-loss.md#bridge-side-receive-timing).
Record the explicit quota and complete the same obstacle gates.

Save the live readiness response immediately before each Arm attempt.
If a latched simulator fault prevents the approach, capture the browser's
Copy error output alongside the failed motion gate. The test retains the
original failure if a diagnostic read or clipboard action also fails.

The standard-period December 5 run `runs/acceptance-fleet-face4d8919fb/`
failed before Arm, after placement at the rear-wall starting point. The
camera stayed visible and Drive showed its latched controller timeout.
There is no completed wall or cube approach in this run. A matching trace
shows that the SDK guest finished sending 45.20 ms before the deadline.
The bridge finished receiving 55.00 ms after that send. The request took
59.81 ms against the 50 ms limit, although the sampled transfer recorded
only 0.52 ms of receiver run-queue wait. This run did not collect the
matching cgroup window. It establishes late receipt without isolating
the missing time. The paired trace is in
`runs/obstacle-default-review-n9iXr8Te/sdk-receive.json`.

The separate `runs/acceptance-fleet-4953089aa761/` diagnostic used the same
eight-CPU cap with a 20 ms enforcement period. Both pre-Arm observations
recorded fresh images and ready control. The native probe captured 20 wall
and 21 cube contact messages. The recorded body origin stayed on the
approach side by approximately 9.0 cm at the wall and 9.4 cm at the cube.
Both releases produced the required zero receipts. The saved views at
contact are almost entirely occupied by the nearby surfaces. The evidence
establishes simulated contact and the body-origin bound. It does not
establish full camera visibility or whole-mesh clearance. The pass did not
exercise the failure clipboard branch. The launcher released its owned
resources, and this diagnostic does not replace the standard-period FAIL.

```bash
SCOUT_OPERATOR_PORT=18581 SCOUT_ADMIN_PORT=18584 \
  SCOUT_FLEET_ALPHA_CPU_PERIOD_US=20000 PUPPYPI_SDK_RPC_TRACE=1 \
  python3 tests/acceptance/fleet/matrix.py drive-obstacles
```

## Balanced period comparison

Run four isolated browser deployments in the order 100, 20, 20 and
100 ms. Use the same ports only after each owner confirms teardown.
Keep Alpha at eight CPUs, retain the SDK's original quota and 50 ms
reply deadline, and enable the same RPC trace in all four cases.
The order balances a linear drift across the four trials. Each trial
must execute the same two approaches and preserve the first
divergence.

Record `cpu.max` and bracketing `cpu.stat` reads for the test-owned
Alpha Gazebo and SDK cgroups. Compare both completed approaches,
contact messages, body-origin bounds, Stop acknowledgements and
exact SDK failure phases. Report `nr_throttled` per enforcement
period as well as the raw counts. A different period changes the
number of replenishments per second. The cgroup counters describe
the group. Per-request attribution also needs the guest and bridge
timing trace.
[Linux scheduler bandwidth control](https://docs.kernel.org/scheduler/sched-bwc.html)
[Linux cgroup v2 CPU controller](https://docs.kernel.org/admin-guide/cgroup-v2.html#cpu-interface-files)

### Four hosted runs on 2026-12-04

Chromium drove Alpha through the normal operator page while the three-robot
Fleet was hosted. The launcher, source, browser bundle, Python, SQLite and
package fingerprints matched across the four deployments. The effective
eight-CPU Gazebo quotas were `800000 100000` and `160000 20000`. The SDK
quota was `200000 100000` in all runs. Each trial retained the 50 ms SDK
deadline.

| Run | Gazebo period | First divergence or completed path | Gazebo throttled periods | SDK throttled periods |
| --- | ---: | --- | ---: | ---: |
| `c0fea32adcb8` | 100 ms | FAIL before wall contact. Bridge completed receipt in 59.73 ms. | 83/673 (12.33%) | 0/674 |
| `d2dfbded7aa2` | 20 ms | PASS. 20 wall and 21 cube contact messages, body origin within both bounds, new Stop ACK after each approach. | 589/3534 (16.67%) | 0/707 |
| `bf1403b85301` | 20 ms | FAIL before wall contact. Bridge timed out on the header after 50.55 ms. | 407/3819 (10.66%) | 2/765 (0.26%) |
| `70c0a3c2026e` | 100 ms | FAIL before wall contact. Bridge completed receipt in 58.45 ms. | 83/701 (11.84%) | 0/700 |

On the two 100 ms failures, the guest finished sending 45.79 ms and
43.59 ms before the respective deadlines. The receiver spent 55.48 ms and
51.99 ms waiting to run during those requests. Each bracketing cgroup sample
showed one additional Gazebo throttled period and zero additional SDK
throttled periods. The bounds of each sampling window include other activity
in those groups. These measurements establish late receipt and receiver
scheduling delay. The cause of that wait remains unisolated.

On the 20 ms failure, the guest finished sending 2.13 ms after the deadline.
Its header-to-payload interval was 35.87 ms in the recorded request. The
receiver accumulated 0.013 ms of run-queue wait, and neither sampled group
recorded an added throttled period inside the request bracket. This trial
exposes a remaining request/guest timing path even with the shorter Gazebo
period. The path that caused the long interval remains unisolated.

The obstacle gate remains open for the supported configuration. The 20 ms
period passed once and failed once in this comparison and remains diagnostic.
The independent one-centimeter stopping-distance and physical robot gates
retain their prior status.

The raw matrix reports, matched RPC samples and per-run derived measurements
are indexed by `runs/acceptance-drive-period-R0S26fEi/trials.json` and
`runs/acceptance-drive-period-R0S26fEi/summary.json`. The companion
`cleanup-verification.json` records four successful owner teardowns and an
empty inventory for the four test deployments' containers, networks, volumes,
images, management sockets and listener ports.

### Framed read and JSON decode timing

The original `payload_read` timing mark followed JSON decoding. In a new
trace, record the return from the framed read before decoding, and record
the start, completion and outcome of reply sending independently. Keep
the earlier `payload_read` mark for existing reports. Compare marks on
the exact request before attributing a delay to decoding or socket reads.
The optional trace retains wall clock and thread CPU for each stage, with
the existing bounded slow/failure output and one preceding reply on error.
No extra RPCs, queued samples or new recovery attempts are admitted.

Verify the trace in the hosted timeout-recovery charter with both delayed
guest cases. An unsuccessful send must have a start mark but no completion
mark. Repeat the browser obstacle journey under the 20 ms diagnostic period
to observe the added marks during real operation. Attribute a natural miss
only if it occurs and the exact RPC can be paired. The 50 ms deadline,
original controller and browser motion gates remain the same.

The hosted recovery case `runs/acceptance-fleet-4cf2667e023a/` captured
both deliberately delayed RPCs. For the short pause, the guest reached
`response_send_started` and hit `BrokenPipeError`. The completed-send mark
was absent. The same SDK session accepted zero, and a new Arm moved Alpha
2.76 cm. For the long pause, the guest recorded the decoded request and
latched `SDK_HEARTBEAT_EXPIRED` before starting a reply. Drive stayed locked
until the separately paired Admin restarted Alpha's SDK and Gazebo. A new
Arm then moved Alpha 4.41 cm and Stop acknowledged. Four retained successful
guest RPCs carried the full ordered sequence of receive, decode and send
marks. The peer cameras advanced without new motion commands.

The 20 ms obstacle repeat `runs/acceptance-fleet-0350a553deb3/` passed
with 17 native contact messages per obstacle, measured body-origin clearance
of 9.04 cm for the wall and 9.57 cm for the cube, and a new Stop receipt
after each approach. It captured no natural SDK timeout. The new trace
therefore qualifies the induced-fault observation, and the earlier natural
guest-side delay remains unresolved. Both hosted cases and their empty
post-run Docker and listener inventories are in
`runs/acceptance-matrix-rh7tunsh/`.

### Observe the bridge's request send deadline

The December 5 default-period run `runs/acceptance-fleet-688b2ceae749/`
again failed at Arm before either approach. The browser copied a 59.14 ms
RPC timeout shown as `response_header`. The matching bridge trace records
its return from `sendall` at 56.74 ms from request start, 6.74 ms past
the deadline. The original SDK guest first parsed the frame header 6.96 ms
past the same deadline and reported `SDK_REQUEST_EXPIRED_BEFORE_EXECUTION`.
No reply was sent on that request.

The passive host observer sampled only that Gazebo bridge's main task.
All 25 samples inside the start-to-send-return interval landed in
`futex_wait_queue`. The surrounding `cpu.stat` window recorded one added
Gazebo throttled period and no added SDK throttled period. The samples
locate waits within this failed request. They do not identify a particular
mutex or establish a causal link to the group counter. The raw samples,
matched RPC and observed timestamps are retained under
`runs/obstacle-default-cgroup-HRZ32ZCf/`. Teardown was verified.
[Linux wait-channel semantics](https://www.man7.org/linux/man-pages/man5/proc_pid_wchan.5.html)

The bridge now records request encoding, send entry and send return on the
existing opt-in trace. If send returns at or after the absolute deadline,
the bridge reports `request_send_late` and stops the RPC before any reply
read. The original guest's independent expiry guard and the 50 ms deadline
remain in force. The socket-pair regression injects a delayed send return
and checks the request deadline, fault stage and absence of a receive mark.

### Compare receive delay with more Alpha CPU headroom

The rebuilt default run `runs/acceptance-fleet-a4a064efcdae/` failed before
Arm again, at `response_received_late`. The bridge returned from sending
in 0.11 ms. The guest completed its reply 44.23 ms before the deadline.
The bridge received the full frame 47.54 ms after the guest send, with
47.47 ms of receiver run-queue wait during the observed receive interval.
This sample exposes a different phase from the request-send miss above.

Reuse the existing Alpha CPU quota probe to increase its Gazebo limit
from eight to twelve CPUs for one diagnostic deployment. Leave the 100 ms
period, guest CPU allocation, original SDK deadline and all obstacle gates
in place. The Fleet launcher accounts for the increased limit in its
internal budget. Run the direct launcher to keep the diagnostic receipt
separate from the catalog verdict.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 SCOUT_OPERATOR_PORT=19991 SCOUT_ADMIN_PORT=19994 \
  SCOUT_FLEET_ALPHA_CPU_PERIOD_US=100000 SCOUT_FLEET_ALPHA_GAZEBO_CPUS=12 \
  PUPPYPI_SDK_RPC_TRACE=1 bash tests/acceptance/fleet/run.sh drive-obstacles
```

The diagnostic `runs/acceptance-fleet-a5a3f42a7f98/` verified effective
quotas of `1200000 100000` for Gazebo and `200000 100000` for the SDK.
Alpha armed on the wall approach but timed out before contact. Its original
SDK finished sending 31.42 ms before the deadline. The bridge completed
receipt 35.25 ms after that send, with 36.29 ms of measured receiver
run-queue wait. The cgroup window straddling the RPC recorded one added
Gazebo throttled period and no added SDK throttled period. The wall contact
was unobserved and the cube approach was unrun. A later Stop acknowledged
zero and teardown passed. This run rules out treating the larger quota
alone as a fix. The matched RPC and cgroup samples are in
`runs/obstacle-alpha-headroom-s5AJ2q0x/`.

### Observe Alpha with task affinity inside the same CPU quota

Select eight available logical CPUs from separate physical cores on one
NUMA node. Keep the existing eight-CPU quota and 100 ms period. The Fleet
diagnostic launches the original Gazebo entrypoint through `taskset` so
its child tasks inherit the selected mask. Verify the mask on the actual
ROS bridge before interpreting the result. Record the effective quota,
throttle counters, both obstacle approaches and any matched SDK timeout.
The other containers and host workloads can still use those CPUs.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 SCOUT_OPERATOR_PORT=19991 SCOUT_ADMIN_PORT=19994 \
  SCOUT_FLEET_ALPHA_CPU_PERIOD_US=100000 \
  SCOUT_FLEET_ALPHA_GAZEBO_CPU_SET=16,17,18,19,20,21,22,23 \
  PUPPYPI_SDK_RPC_TRACE=1 bash tests/acceptance/fleet/run.sh drive-obstacles
```

The preceding Compose `cpuset` trial `runs/acceptance-fleet-2e03e04ef226/`
did not exercise affinity. The rootless engine discarded `cpuset` and
the running launcher subsequently stopped before opening Chromium when
its shell source was edited mid-run. Teardown passed. Start the replacement
diagnostic from the same staged-launcher procedure used by the matrix.
[Docker service CPU controls](https://docs.docker.com/reference/compose-file/container-spec/#cpuset)

The corrected diagnostic `runs/acceptance-fleet-13127b8f499a/` verified
`Cpus_allowed_list: 16-23` on the actual Alpha ROS bridge and an effective
Gazebo quota of `800000 100000`. The original SDK completed its reply
43.72 ms before the deadline, but the bridge's full read took another
50.44 ms. The receiver recorded 50.41 ms of run-queue wait, and one
Gazebo throttled period appeared in the cgroup window around that RPC.
The case failed before Arm. Neither approach occurred. Teardown passed.
The bridge affinity, exact RPC and CPU counters are retained under
`runs/obstacle-task-affinity-1zZhE8Ti/`. This result shows that the
affinity restriction alone did not meet the original deadline.

### Candidate isolation experiment within the existing Fleet budget

The two processes whose work should be isolated are the original Gazebo
renderer and Scout's ROS bridge. They currently share an eight-CPU
cgroup even though the bridge owns the 50 ms transport deadline. A
diagnostic candidate would put the existing bridge entrypoint into its
own Compose service, with one CPU reserved in the Fleet budget, and
leave seven CPUs for the Gazebo service. The original ARM SDK keeps its
existing two-CPU quota. This is a CPU allocation of ten across the three
services for Alpha, identical to the current per-robot budget. The
budgeted CPU for the bridge is a cap and admission reservation within
Scout. It is not an exclusive CPU reservation from the host scheduler.

The bridge can join the Gazebo service's network namespace so the current
ROS master, relay address and camera topics keep their endpoints. Keep
the original scene build and mount its ready metadata into the bridge as
read-only evidence. Start the bridge once ROS is accepting connections and
the independent SDK readiness check passes. Readiness for Drive still
requires the existing camera and joint feedback plus the correlated SDK
zero check. Stop and restart through the same Admin workflow, with the
existing maintenance hold and explicit Arm. A missing bridge, SDK or
Gazebo service must keep Drive locked and release only the test's resources.

First confirm the actual child affinities, effective per-service quotas,
upstream hashes, original physics inputs and single frame source. Then
compare the standard and isolated placements with the same browser
gestures and the existing contact and body-origin gates. Keep the 50 ms
deadline. Record bridge and renderer throttle counts, SDK and camera
cadence, simulation clock faults, peer continuity, and zero receipts on
Start and Stop. A single passing placement would be diagnostic evidence.
The supported topology stays subject to the existing acceptance criteria.

### First two-service placement and ROS clock boundary

The disposable Alpha layout uses a shared network namespace and a
deployment-owned scene directory mounted read-only in the bridge. Gazebo's
health probe checks for the original ROS robot description. The bridge
then uses the existing live relay readiness check. Bravo and Charlie
keep their normal topology.
[Docker Compose startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 SCOUT_OPERATOR_PORT=19991 SCOUT_ADMIN_PORT=19994 \
  SCOUT_FLEET_ALPHA_CPU_PERIOD_US=100000 SCOUT_FLEET_ALPHA_SEPARATE_BRIDGE=1 \
  PUPPYPI_SDK_RPC_TRACE=1 bash tests/acceptance/fleet/run.sh drive-obstacles
```

The first launch `runs/acceptance-fleet-41ee33c6a43b/` reached the operator
browser. Effective quotas were `700000 100000` for Gazebo, `100000
100000` for the bridge and `200000 100000` for the SDK. Arm failed on
`SDK_SIMULATION_STEP_INVALID` before either approach. Subtracting two
floating-point ROS stamps reported `0.0800000000000054` seconds for an
80 ms interval, over the 80 ms limit by less than a nanosecond. The
bridge now subtracts the ROS timestamps in integer nanoseconds before
converting the interval to seconds. The gate retains the 80 ms maximum.

The first teardown also failed because the cleanup CLI imported the
application's environment through the shared Compose adapter. The layout
helper can now load in system Python without the application dependencies.
The normal scoped teardown was re-run for that exact owned deployment and
removed the retained containers, network, image and socket. The original
failed teardown receipt remains beside `cleanup-recovery.json`.

The rebuild `runs/acceptance-fleet-7f526f6e472d/` used the integer ROS
timestamps and the same world hash. The bridge reported an exact 20 ms
simulation interval when a different fault locked Drive before Arm. The
RPC reached 60.1 ms. The original SDK completed its send 35.42 ms before
the deadline and the bridge completed receipt 45.39 ms later. The sampled
cgroup window recorded one added throttled period on the one-CPU bridge
and zero added periods on Gazebo or the SDK. Neither obstacle approach
ran. The rebuilt scoped teardown passed. Raw CPU samples and the matched
RPC are in `runs/obstacle-separate-bridge-clock-32X1gH2h/`.

Repeat with two CPUs for the bridge and six for Gazebo. Enable the browser
restart walk to confirm that the real Admin stops all three Alpha
services only after a matching SDK zero receipt. Start must wait for a
new camera session and zero on the replacement SDK before the operator
can explicitly Arm. Then run the same contact gates and confirm the two
peers keep their original camera and SDK sessions.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 SCOUT_OPERATOR_PORT=19991 SCOUT_ADMIN_PORT=19994 \
  SCOUT_FLEET_ALPHA_CPU_PERIOD_US=100000 SCOUT_FLEET_ALPHA_SEPARATE_BRIDGE=1 \
  SCOUT_FLEET_ALPHA_BRIDGE_CPUS=2 SCOUT_FLEET_TEST_BRIDGE_RESTART=1 \
  PUPPYPI_SDK_RPC_TRACE=1 bash tests/acceptance/fleet/run.sh drive-obstacles
```

The six/two split run `runs/acceptance-fleet-67ca852d986c/` passed the
Admin lifecycle walk. Stop recorded SDK zero, and Docker stopped all
three services. Start charged the existing 30-CPU, 14,592 MiB Fleet
allocation. All three services started again, the operator received a
new camera session and the new SDK acknowledged zero. Alpha then armed
and generated one native contact message against the rear wainscot.

The obstacle verdict stayed FAIL. The original step/clock gate stopped
Drive at a simulation-to-wall ratio of `0.749661` against the `0.75`
minimum, before the required second contact message. The cube approach
was unrun. After the Admin restart the sampled bridge and SDK cgroups
recorded zero additional throttled periods. Gazebo recorded 104 in 229
sampled periods. This deployment exercised the lifecycle and isolated
bridge without observing an SDK receive timeout. Its constraint failure
moved to Gazebo's physics execution. The run and scoped teardown receipt
are indexed in `runs/obstacle-separate-bridge-lifecycle-SPCacBXI/`.

### Balance the split quotas at the same 100 ms period

The one-CPU bridge hit a receive deadline, while the two-CPU bridge
left Gazebo too little effective physics time in the recorded trial.
Measure the midpoint of those tested allocations: 6.5 CPUs for Gazebo,
1.5 for the bridge and the same two for the SDK. At the existing 100 ms
period, this means exact Linux quotas of 650,000 and 150,000 microseconds
for Gazebo and the bridge. Use the original camera and collision scene and
the same browser gestures. Verify all three quotas from the live cgroups.
The earlier Admin restart walk owns its own lifecycle evidence.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 SCOUT_OPERATOR_PORT=19991 SCOUT_ADMIN_PORT=19994 \
  SCOUT_FLEET_ALPHA_CPU_PERIOD_US=100000 SCOUT_FLEET_ALPHA_SEPARATE_BRIDGE=1 \
  SCOUT_FLEET_ALPHA_BRIDGE_CPUS=1.5 \
  PUPPYPI_SDK_RPC_TRACE=1 bash tests/acceptance/fleet/run.sh drive-obstacles
```

The midpoint run `runs/acceptance-fleet-32878ed5fe03/` passed the wall
approach with 12 native contact messages, an 8.87 cm body-origin margin
from the contact plane and a fresh zero receipt. It then timed out waiting
for the cube approach. The native body stayed within about 0.03 mm of its
placed X position in the Forward direction and recorded zero cube
contacts. The camera and control backend were healthy at the final
read, and no SDK timeout was recorded. This result leaves the whole case
failed and does not identify why the second gesture did not move.

The browser journey now retains control WebSocket actions and errors and
samples the actual applied command, SDK count, camera frame and native
pose during each approach. Those observations survive a failed predicate
and precede the cleanup Stop, so the last safe state cannot obscure the
first divergent command.

### Bound the original OpenCV worker pool at the midpoint

The pinned Gazebo runtime reported OpenCV 4.2.0 with TBB and 64 OpenCV
threads. The environment-only setting `OPENCV_FOR_THREADS_NUM=1`
did not change that build's reported limit. The optional bridge
placement now selects and verifies a thread count via the installed
OpenCV API before creating the existing Brown camera adapter. The codec,
calibration, captured frame identity, 10 Hz source rate and motion gates
remain unchanged. This experiment uses one OpenCV thread with the exact
same 6.5 / 1.5 / 2 CPU limits as the midpoint run.
[OpenCV parallel utility API](https://docs.opencv.org/doc/doxygen/html/d1/d4e/utility_8hpp.html)

The paired image check needs raw frames from `/puppypi/rgb/image_raw`.
Previously stored browser images are downstream of the Brown remap and
have its output size. The adapter rejected them as the input to the
paired check. Capture the original ROS payload once before browser
operation, then compare remap pixels and relay JPEG bytes, on identical
inputs, with the default thread count and one thread.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 SCOUT_OPERATOR_PORT=19991 SCOUT_ADMIN_PORT=19994 \
  SCOUT_FLEET_ALPHA_CPU_PERIOD_US=100000 SCOUT_FLEET_ALPHA_SEPARATE_BRIDGE=1 \
  SCOUT_FLEET_ALPHA_BRIDGE_CPUS=1.5 SCOUT_FLEET_ALPHA_BRIDGE_OPENCV_THREADS=1 \
  PUPPYPI_SDK_RPC_TRACE=1 bash tests/acceptance/fleet/run.sh drive-obstacles
```

The paired artifact `runs/obstacle-one-opencv-thread-iOgDl8yq/paired-camera.json`
verified the installed OpenCV 4.2.0 API at 64 and one thread on four
actual 912×684 ideal Gazebo ROS frames. Both the remap pixels and the
relay JPEGs were byte-identical for each pair. The experiment captured
the raw ideal frames before browser operation, preserved their ROS
stamps and evaluated them after the hosted deployment had stopped.

The hosted one-thread run `runs/acceptance-fleet-28fd63358704/` recorded
the thread selection in the actual bridge and passed the wall approach
with nine native contact messages and a new zero receipt. The second Arm
returned `SIMULATION_ARM_FAILED` with `Edge relay connection closed`.
The browser sent no Forward requests for the cube. The backend reported
ready at the last read, with a fresh camera and no latched SDK timeout.
The bridge cgroup recorded two additional throttled periods over the
sampled deployment, compared with eighteen in the earlier midpoint run.
These two runs preserve independent results and do not establish a causal
improvement in either frame rate or arm admission. Both cleaned up.

The next trace records the exact readiness predicate and whether an epoch
already exists at the bridge's Arm decision. The relay records client
capacity refusal separately. The rejection trace carries no authority
token or command body. Repeat the same two attempts and correlate the
browser error with the bounded simulator log before changing any gate.

The next replay, `runs/acceptance-fleet-8054a9528c49/`, passed the wall
approach with 11 native contacts. The second Arm received `armed` over the
WebSocket after 2 ms. The browser sent one zero drive message and no
positive Forward command. The host first reported armed with control
unready. It then disarmed with `camera_or_connection_lost` while its last
camera frame was still fresh. The cube trial observed no contacts and
confirmed zero at Stop. The logs contain no Arm rejection or SDK receive
failure for this trial. This result leaves the exact readiness predicate
unresolved. The scenario now saves the bridge's reported readiness and
authority reason, joint feedback age, host connection and camera age at
each application sample. It records authority presence without the token.

`runs/acceptance-fleet-a887e6fa5d0d/` reproduced the failure with the new
trace. The wall produced 12 native contacts and stayed 91.3 mm inside
the body-origin boundary. For the cube, Arm succeeded and Scout applied
16 cm/s. The SDK command count advanced from 24 to 25. The bridge then
reported `camera_frame_expired`, with camera age of 554 ms against its
500 ms limit and joint feedback age of 42 ms. The host camera still
reported fresh under its own limit. Scout disarmed, Stop returned a new
SDK zero receipt, and no cube contact was recorded. The same camera
expiry appeared repeatedly over the cube trial. The deployment teardown
exited successfully. This identifies the revocation cause in this run.

The generated URDF had independent 10 Hz limits for the Gazebo sensor
and the original ROS camera plugin. The inspected upstream source is
`gazebo_ros_pkgs` revision `cd9cc952402375be5f274f39b29399c4087aa839`,
`gazebo_plugins/src/gazebo_ros_camera.cpp`, `OnNewFrame`. It documents
using plugin `updateRate=0` to publish at the Gazebo sensor rate. The
capture-clock wrapper publishes metadata for each callback, including
callbacks where the original plugin skips image publication. The
configuration revision keeps the sensor at 10 Hz and selects the
upstream zero setting. The wall-clock capture stamp, bridge camera age
limit, controller and input deadlines are unchanged. Compare paired
capture stamps and mailbox replacements in the repeated browser run.

`runs/acceptance-fleet-90b394f624a1/` verified `10.0 / 0` in the generated
URDF inside the running Gazebo container. The wall passed with 11 native
contacts. The cube still failed. Arm succeeded, the only browser drive
message was zero, and the bridge repeatedly exceeded its camera age
limit, reaching 671 ms in one sampled response. The pairing mailbox
reported zero replacements in both trials. During the cube attempt,
consecutive paired images carried simulation stamps 271–363 ms apart.
Across the native contact observer's samples, simulated time advanced
at 0.588 seconds per wall second for the wall attempt and 0.551 for the
cube attempt. This run shows that removing the second publication gate
did not resolve the capture gap in the split-runtime profile. Stop and
teardown passed. Source render cadence and simulation throughput remain
open for investigation.

The subsequent default Compose matrix run was
`runs/acceptance-matrix-7hulo498/`, with deployment evidence in
`runs/acceptance-fleet-00f7b5969c9d/`. It failed before the wall Arm.
The genuine controller RPC was received at 59.3 ms against its 50 ms
deadline (`response_received_late`). The simulation step was 30 ms
and joint feedback age was 3.2 ms at the fault. Camera freshness was
verified and no Arm command was sent. This default run cannot measure
the cube capture gap because the wall trial was blocked earlier. The
matrix records FAIL and the owned deployment teardown passed.

### Match native camera callbacks to Scout frames

The camera wrapper adds a monotonic `capture_sequence` to existing ROS
capture-clock metadata. The optional `SCOUT_FLEET_CAMERA_CLOCK_PROBE=1`
observer records this topic without subscribing to a second RGB stream.
It runs inside Alpha and stops on harness EOF or after 40 seconds. The
browser receipt includes the sequence and simulation timestamp from
each sampled frame. A gap in the observer's sequence would invalidate
an inference that no intermediate callback occurred.

`runs/acceptance-fleet-cbb9587cc3d2/` used the split bridge profile, two
software render threads and the unmodified 500 ms Drive age limit.
The observer recorded 34 source events and exited cleanly. There were
no sequence gaps during either trial. Source and Scout frame records
agreed on the sequence and simulation stamp for every sampled frame.

| Approach | Native contacts | Source gaps, wall clock | Source median gap, simulation clock | Simulation / wall clock | Browser result |
|---|---:|---:|---:|---:|---|
| Wall | 13 | 324–472 ms | 212 ms | 0.544 | PASS |
| Cube | 0 | 536–686 ms | 340 ms | 0.547 | FAIL |

The bridge observed source frame 360 at 524 ms and revoked authority.
Source frame 361 became available 595 ms after frame 360. The bridge
could not have paired a fresher frame before its 500 ms limit in that
interval. This establishes a source capture gap. It does not attribute
the gap to any individual render or physics thread. The cube trial
acknowledged Stop and the scoped deployment cleaned up. The paired
calculation is in `runs/obstacle-camera-source-9kIyrQEL/summary.json`.

The running packages reported Gazebo `11.15.1-1~focal`, Mesa DRI
`21.2.6-0ubuntu0.1~20.04.2` and ROS Gazebo plugins
`2.9.3-1focal.20250521.004734`. The [Gazebo Classic source at the matching
upstream tag](https://github.com/gazebosim/gazebo-classic/blob/b22c6e15e52299865b31093b8feebc9ca19e26e8/gazebo/sensors/CameraSensor.cc)
separates sensor rendering from `PostRender`. The local sparse checkout
is `.upstream/gazebo-classic-11.15.1/` at revision
`b22c6e15e52299865b31093b8feebc9ca19e26e8`, Apache-2.0. The camera source
SHA-256 is `77dfe1ce437c08dd3442c0d7165805ec00096fbfcb772ea819740c44fba67026`.
The [official performance metrics tutorial](https://classic.gazebosim.org/tutorials?cat=tools_utilities&tut=performance_metrics)
distinguishes achieved simulation-time sensor rate from wall-time frame
rate. Its fetched copy is under `runs/obstacle-camera-source-9kIyrQEL/`,
SHA-256 `ea9d901d3e3f710e078e35ef4afe1fe375f9bf6eb61f188410c1476996352800`.

### Vary only Alpha's software render workers

The next split-runtime trial held the Gazebo/bridge/SDK CPU quotas at
6.5/1.5/2 and selected four llvmpipe workers for Alpha via
`SCOUT_FLEET_ALPHA_RENDER_THREADS=4`. The generated profile and running
container both confirmed the value. Bravo and Charlie retained their
existing settings. The sensor rate, pixel dimensions, lens model,
fixtures, control deadlines and independent observers were unchanged.

`runs/acceptance-fleet-194b253fe3b5/` passed both browser trials. The wall
recorded 14 native contacts with body-origin clearance of 92.1 mm at
the observed limit. The cube recorded five contacts with 95.5 mm of
body-origin clearance. Both Stop actions produced newer SDK zero
receipts. Bravo and Charlie continued to deliver images without
receiving any drive commands. Cleanup passed.

The source median camera interval dropped from 361 to 246 ms at the
wall and from 596 to 384 ms at the cube in these two runs. The camera
observer recorded 47 source events, with no sequence gaps in the
trial windows. The largest cube interval was 502 ms, close to the
500 ms bridge deadline. These measurements qualify this one hosted
run. A repeat and a combined-runtime control are required before
assessing a default change or claiming adequate timing margin.
The calculation is in `runs/obstacle-render-workers-1UEF9Xo9/summary.json`.

The combined-runtime control `runs/acceptance-fleet-6f597f7b1f12/` kept
four render workers in the 8-CPU Gazebo/bridge service and the SDK in its
separate 2-CPU service. The browser could not Arm at the wall. A genuine
SDK response arrived at 58.6 ms against the 50 ms deadline, with a
30 ms simulation step and 1.2 ms joint feedback at the fault. Camera
freshness was verified at the failed Arm gate. The cube was unrun and
cleanup passed. The worker setting alone did not resolve the combined
deployment's control failure.

The repeat `runs/acceptance-fleet-9d0b560591e3/` passed both approaches with
15 wall contacts and 10 cube contacts. The capture observer recorded 45
callbacks. The cube's largest source interval was 478 ms and its median
was 414 ms. Both Stop receipts and deployment teardown passed. The repeat
used the same 6.5/1.5/2 CPU allocation and the same 500 ms camera gate.

The layout can now be prepared by the regular `gazebo_session.py prepare-compose`
entry point through `--bridge-cpus 1.5 --bridge-opencv-threads 1`. The Fleet
scenario uses those arguments instead of rewriting the generated Compose
file from a test helper. For the same runtime and arguments, the generated
overlay matched the previous diagnostic overlay after normalizing the owned
directory. See the [operator deployment command](../../../../../deployment/README.md#experimental-isolated-ros-bridge).

The hosted run `runs/acceptance-fleet-9a216f18ea3a/` exercised this entry
point with Admin Stop and Start before driving. Stop confirmed a matching
SDK zero receipt and stopped all three Alpha services. Start created new
processes, a new camera generation and a new SDK session. Scout obtained
a new zero receipt. The reservation was 30 CPUs and 14592 MiB for the
three-target Fleet.

The subsequent obstacle step failed before the first Arm. The bridge
recorded 8.660 s of simulated time over 11.553 s of wall time, a ratio of
0.749570 against the 0.75 minimum. The camera was fresh, the simulation
step was 10 ms, and the SDK RPC did not time out. Drive remained locked.
The cube trial was unrun and teardown passed. The isolated layout has
repeatable short-drive successes and a separate post-restart timing failure.

### Measure the clock as each observer joins

The opt-in `SCOUT_FLEET_WORLD_TIMING_PROBE=1` run starts after the browser
has received the restarted simulator's zero receipt. It records three
two-second windows: native `~/world_stats` only, world clock plus the
pose observer, and those observers plus native physics contacts. Each
window uses two read-only `cpu.stat` snapshots of the same verified
Gazebo, bridge and SDK cgroups, plus the effective `cpu.max`. Gazebo's
`WorldStatistics` supplies simulation time, world real time, pause
state and physics iterations. The probe uses the upstream message and
transport directly. It takes no motion authority and stops on EOF or
its bounded timeout.

Compare the simulator's own time ratio and CPU throttle deltas by
window. This distinguishes a measurable observer effect from a clock
failure that exists before observation. An optional camera tap can then
join for the unchanged obstacle approaches. This diagnostic adds waiting
time after restart and remains separate from the canonical verdict.

`runs/acceptance-fleet-61f1a08d4f80/` completed Admin Stop and Start, then
recorded 118 native clock samples on the four-worker split configuration.
The sensor, world, SDK and CFS limits matched the previous split run.

| Observer window | Gazebo sim seconds per wall second | Average Gazebo CPU usage | Gazebo throttled periods |
|---|---:|---:|---:|
| World clock | 0.999 | 4.43 CPU | 0/20 |
| World clock and pose | 0.998 | 5.01 CPU | 0/20 |
| World clock, pose and global contacts | 0.548 | 6.49 CPU | 20/20 |

Neither the SDK nor the bridge recorded a throttled period in these windows.
The global contact subscription preceded the slowdown while the robot was
still stationary. The wall attempt then latched the controller clock fault
at 0.749613, with 12.320 s of simulation over 16.435 s of wall time. The cube
was unrun. The test observed a host Stop acknowledgement but did not observe
an incremented SDK zero receipt for that trial. Teardown passed. Source
events and calculation are in `gazebo-world-clock.jsonl` and
`runs/obstacle-world-timing-8qK0PUMC/summary.json`.

At the pinned Gazebo revision, the
[native contact manager](https://github.com/gazebosim/gazebo-classic/blob/b22c6e15e52299865b31093b8feebc9ca19e26e8/gazebo/physics/ContactManager.cc)
collects CPU-intensive contact feedback when the global topic has a
subscriber. Its `CreateFilter` selects specific native collisions. A
scoped observer should use the original collision names from the actual
SDF and retain native contact stamps, endpoints, force and position.
Validate its output against the global observer on paired simulation steps,
then exercise it alone through the same wall and cube browser journeys.
Keep the global path for comparison. Neither this diagnostic nor a
dedicated observer response alone qualifies the original browser gate.

The ordinary `drive-after-monitoring` journey still passed in
`runs/acceptance-fleet-92f1c1db273f/`. It used the default combined layout
and the same shared cgroup reader. The browser sampled 31 fresh frames
over 60 seconds in Observe, armed, measured 1.10 cm of forward travel,
and received a new SDK zero receipt. The Stop HTTP receipt took 51 ms
and the browser's zero verification took 184 ms from that request. No
throttled periods were added during the monitoring window. This is a
separate user journey without the global contact subscriber.

### Sample the native contact manager in the simulator

The first scoped run `runs/acceptance-fleet-8bd3f2194d28/` used the combined
deployment and registered four native collision shapes. It subscribed to
the contact manager's filtered topic, which still publishes a packet on
each physics step. With this observer attached, the stationary world fell
from 0.999 to 0.640 simulated seconds per wall second. Gazebo used its
full eight CPU quota and all 20 measured periods were throttled. SDK
receipt took 61.2 ms against its 50 ms deadline and the browser failed
before the first Arm. Teardown passed. This isolation establishes that
selecting fewer collisions alone did not remove the observer's load.

The revised acceptance plugin registers the same four shapes through
`ContactManager::CreateFilter` to retain native contact feedback. It
reads the original `physics::Contact` records after `WorldUpdateEnd`
and calls the original `FillMsg` only when releasing a sample. The
test-owned topic has one pending packet and at most one publish per
10 ms of wall time. It carries the original physics stamp, collision
names, points and forces. No live subscriber is attached to the per-step
native filter topic in the scored test. The fixture and collision set are
shared by the browser journey and the plugin build. The browser checks
the generated world against the authored world with only the observer
element removed.

For equivalence, `SCOUT_FLEET_OBSTACLE_CONTACT_FILTER=1` and
`SCOUT_FLEET_COMPARE_CONTACT_FILTER=1` select a separate observer validation
run. It places the stopped simulator at each obstacle, subscribes to both
the original global topic and the sampled topic, and compares records at
identical simulation stamps. A contact pair consists of the original
endpoints, points, wrench count and robot force. It requires at least two
matching-stamp messages per fixture and saves both raw streams. This
diagnostic intentionally enables the expensive global subscriber and
does not exercise browser motion. Apply the regular wall/cube motion and
zero-acknowledgement criteria only in the following scoped-only run.

The first paired launch `runs/acceptance-fleet-3538e5f367ca/` verified the
authored-world comparison. Its stopped wall fixture rebounded 5.17 cm
from the requested pose and failed the normal approach's placement
assertion. The raw streams contain one matched wall step with identical
records, which is below the two-step equivalence requirement. The cube
was unrun. The paired diagnostic now repeats an acknowledged, disarmed
pose fixture and checks the contact steps themselves. The scored approach
still enforces its original placement tolerance, real Drive input,
measured motion, native contacts and new zero receipt.

`runs/acceptance-fleet-bc78608b1a65/` passed the paired diagnostic. The
world comparison found only the added observer. The global stream logged
24 wall steps and 14 cube steps. The sampled observer logged three wall
steps and two cube steps. Every sampled step matched a global step at
the exact simulation stamp and all recorded fields were identical. The
unpaired global steps reflect deliberate sampling. Both native observers
exited cleanly and deployment teardown passed. The acceptance matrix
rejects this `diagnostic_only` report as evidence of browser motion.

`runs/acceptance-fleet-33e0c65fd2d5/` then ran the full browser journey on
the default combined CPU layout with the scoped sampler. The stationary
world ran at 0.997 simulated seconds per wall second with the new observer
attached and recorded zero of 20 throttled periods. The browser produced
22 wall contact samples and 27 cube contact samples. The measured body
origin stayed at least 89.7 mm and 94.2 mm, respectively, on the approach
side of the fixture bounds. Both Stop actions produced newer SDK zero
receipts. The longest observed source-camera interval was 148 ms for the
wall and 241 ms for the cube. The other two simulated robots kept their
camera feeds and received no motion. Teardown passed.

The bounded observer is the default measurement path for `drive-obstacles`.
Set `SCOUT_FLEET_OBSTACLE_CONTACT_FILTER=0` to deliberately reproduce the
old global-observer load. The application Drive route and the normal
simulator deployment do not depend on this test plugin.

The standard Fleet matrix command passed in
`runs/acceptance-matrix-iglity9v/`. The deployment
`runs/acceptance-fleet-f17ac321f743/` used the combined Gazebo/ROS bridge
and the separate original SDK. The browser recorded 27 wall and 29 cube
contact samples. The body origin stayed on the approach side by at least
88.5 mm and 95.6 mm. Both SDK zero counts advanced, and Bravo and Charlie
kept delivering camera frames with zero drive commands. The owner and
teardown receipts both passed. This qualifies the canonical obstacle
journey on the tested host. It leaves the separate drive-loss distance
and physical-robot acceptance criteria open.

After sharing the bounded sampler with the Drive-loss floor diagnostic,
the standard matrix passed again in `runs/acceptance-matrix-vj62_jzg/`.
Deployment `runs/acceptance-fleet-0e0c6b93a1ff/` recorded 28 wall and 26
cube contacts, successful Stop acknowledgements and successful teardown.
