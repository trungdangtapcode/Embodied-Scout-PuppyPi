# Walking map acceptance

Decision before testing on 2026-12-13. The requirement is a growing ARTDECO world
while the real PuppyPi changes position on foot. Separate hardware acceptance
from a recorded camera replay, simulator motion and a successful HTTP exchange.
Use a dedicated empty worker and a new map. Do not share the operator's map,
robot control lease or a simulation running for another user.

## Scenarios and evidence to collect

1. **Camera preflight, motion disabled.** On the kit verify the vendor
   /usb_cam/image_raw and /usb_cam/camera_info publisher. Check matching positive
   ROS stamp, optical frame, decoded dimensions and calibrated raw K plus all five
   plumb_bob terms. Record topic, calibration fingerprint, relay session, sample
   age and dropped/mismatched pairs. Check the worker raw and rectified intrinsics.
   A backup YAML alone cannot establish the live calibration.
2. **Failure before mapping.** Withhold CameraInfo, cross stamps, disagree on
   size or frame, publish uncalibrated, cropped or unsupported data. Drive's
   camera should still work. Mapping must reject the sample without silently
   resizing it, assuming an ideal pinhole, or changing the current map.
3. **Observe at rest.** Pair in Chromium. In Memory, open 3D World, create an
   empty map, start a session and stream. Inspect the live RGB, depth, pose,
   keyframes and rendered 3DGS view. Measure a 15 s idle window after warmup.
   Report stationary camera noise and any traffic. Do not treat a pose change
   at rest as travel.
4. **Short walk, hardware only.** After explicit clearance, use the bounded
   manual Hiwonder profile on a clear floor with a human observer. Record initial
   position against a fixed floor reference, Drive input, accepted nonzero
   commands, release, acknowledged zero, STOP and observed settling. While the
   body actually advances, correlate camera acquisition times and accepted
   frame IDs with changing viewpoint, finite poses and fresh scene/depth.
   Require at least three distinct mapped sources during observed movement,
   a new keyframe, updated Gaussian scene and no unresolved tracking loss.
   Inspect drift and direction against the independent reference. A footstep,
   command acknowledgement or SLAM displacement alone cannot pass this gate.
   No autonomous commands. Stop on unsafe conditions or transport fault.
5. **Degraded input and recovery.** Inject dark and blurred frames after the
   initial anchor, then supply a crisp frame. Skips and LOST must never count
   as integrated frames. Pause, resume, interrupt the camera, change source
   session or calibration, and interrupt GPU access. Observe errors, verify
   bounded work and no silent resumption into an unrelated map. Test a map
   replacement under the same name, a slow frame across Stop and restart,
   and save/load. Verify stale inputs cannot update the next session.
6. **Independent software diagnostics.** Use genuine recorded Pi images with
   their corresponding calibration and a separate moving Gazebo sequence.
   Exercise the normal app and genuine GPU worker. Report sample provenance,
   replacements, latency, skips, tracking losses, scene changes, UI screenshots
   and limitations. A replay publisher may inject timing and faults for this
   diagnostic only. Do not convert it to a hardware pass.

## Operational contract

The ROS adapter has one latest image and bounded CameraInfo matching by exact
stamp and optical frame. Manual camera delivery does not wait on the GPU.
Scout reads the freshest available frame at 4 Hz by default with at most one
GPU ingest outstanding and no replay backlog. Missed ticks are skipped.
Use the existing frame freshness bound and 15 s ingest timeout. Stop cancels
new claims. Wait at most 3 s for the current request before rejecting a
conflicting restart. A late completion belongs to its original map and session.
Track attempted, skipped, lost and integrated results separately. Keep motion
leases, the robot watchdog, Stop and the mapping lifecycle independent.

The worker uses the existing pinned ARTDECO integration, CameraTracker, ASMK,
factor graph and h3dgsv3, with the existing square-pixel rectification and raw
image quality checks. These scenarios do not certify metric navigation,
obstacle avoidance or general reconstruction quality.

## Transport comparison

The first camera replay spent 648–1068 ms per moving frame including remote
processing. A 12-request loopback SSH probe against the isolated worker
measured median /health round trips of 482 ms with a new TCP connection vs
99 ms with reuse. Compare the same capture order and camera rate through the
same worker after reusing HTTP/1.1 connections. Preserve original JPEG bytes,
motion gates, inference and the single-in-flight rule. Reserve one connection
for the camera stream and bound the other requests to four concurrent slots.
Discard stale connections before reuse and close all at shutdown. Never replay
a failed POST that could have changed the map. Count unique input files,
source gaps, processing latency and lost frames. This probe does not predict
latency with a second hop to the kit.

## Live simulation cross-check

Use an isolated furnished_room_v1 Gazebo session with the original
hiwonder_sdk_qemu_v1 joystick-autogait controller, Brown camera and diagnostic
Gazebo model state. Pair in Chromium, make an empty world, warm up, switch to
Drive and hold Forward for 4 s. Release, issue STOP, wait for settling, inspect
the world and repeat in Reverse for 3.2 s. The mapping input remains RGB only.
Export the independently measured body path, original SDK target counter,
release and zero receipts, and time-matched visual poses. Check positive and
negative body travel exceeding 3 cm, matching direction of the estimated camera
path, at least three distinct integrated camera captures during each moving
interval, and new visual keyframes across the traversal. Report observed
magnitude error even with the correct direction. Stop on a simulator fault
or loss of control. Never send this scenario to a physical or shared host.

## First live failure and link profiles

The first live run reached 22 integrated frames, then two render requests
failed with HTTP 409. Switching from Drive to 3D World and pausing while
the preview, grid, depth and checkpoint reads are still in flight exhausted
the four interactive slots. Preserve that run. Retest the same switching
sequence without sleep between Pause and Snap. Keep one mapping lane,
reserve an operator path, bound read admission and do not repeat a POST
after an ambiguous transport error. Measure the actual mapping cadence
and inspect the rendered view.

Compare a clean link with these additional isolated Gazebo conditions.
The user selected the same 4 s operator windows as physical-cluster.env.
Keep the simulator's own SDK and ROS timing local. Do not change physical
hardware, default deployments or host network configuration.

* Constrain the Gazebo camera sensor to 3 Hz. Record effective source and
  paint rates separately. Run the same press, release, STOP and 3D view.
* Between Chromium and Scout use real TCP through a disposable network
  namespace. Impair loopback traffic in both directions with Linux netem.
  Try 150 ± 40 ms each way with 1% random packet loss, then 400 ± 100 ms
  with 2% loss. Inspect qdisc counters, displayed frame age and stalls,
  freezes, layout shifts, unrequested disarms and acknowledgement delays.
  The direct measurement reader stays outside this impairment.
* Keep the same 3 Hz input and separately impair the Scout ↔ GPU link
  in addition to its real SSH latency. Check for stale inputs, skipped
  ticks and mistaken double-integration. Preserve every failure, including
  an insufficient number of moving samples. Do not reinterpret packet
  loss as application frame loss or visual tracking loss.
* Interrupt the worker transport during motion, then restore it. Drive
  and STOP must stay usable. The UI must report the failed request and
  require explicit recovery. A previous frame must not be submitted
  again after an uncertain acknowledgement.

Report the monotonic receipt sequence, visual poses against Gazebo
diagnostic samples, signed movement, map growth and coverage. The
monocular coordinate units have no guaranteed metric scale. Record a
separate comparison with the existing floor-derived scale when available.
These conditions are reproducible stress cases. They do not reproduce
an exact historical network trace or establish hardware performance.

## Status backlog regression

The first two 400 ± 100 ms / 2% runs stayed unarmable for the entire
12-second observation window after returning to Drive. In the second run
the browser received status snapshots of about 16 KB each. Their age grew
to more than 13 s on the same machine while the camera was still advancing.
Preserve both failures. Test transport flow control with the same 4 s
settings and network parameters. The browser should send receipt numbers
for status only. They must never arm, renew motion, acknowledge commands
or refer to a previous socket. The server can coalesce unused snapshots
while earlier ones are in flight, always reading current state at send time.
Keep the full HTTP diagnostic and legacy WebSocket status available.
Time the median, high percentile and maximum status age, the UI control
state changes, JPEG age and the ROS observations. Recheck old clients,
separate arm/release/stop messages, disconnects and the slow 3 Hz camera.

## Frame loss is independent of TCP retransmission

Before the next trials, add one separate sensor impairment. With Gazebo
rendering at 3 Hz, omit every fifth ROS RGB callback before pairing it with
the native capture clock. Keep the original pixel data, stamps and skipped
sequence numbers. Report received callbacks and deliberate omissions apart
from unpaired metadata, missed GPU ticks, transport loss and visual LOST.
The sensor remains installed. The simulator camera readiness period must
honor the configured 4 s image age in this slow-camera scenario, including
ordinary inter-frame intervals longer than the default 500 ms. Leave the
local controller, joint and command watchdogs independent. Verify the same
direction, motion, UI and render criteria with and without network impairment.
Reject a frame-loss test with no observed omitted callbacks.

### Simultaneous links and boundary timing

Run the same gestures with both operator and worker impairments enabled.
Keep combined-10/severe-01 as a failure. Frame 208 reached the host at
4.005 s and was rejected. The browser painted 213 only 43 ms after issuing
that command. Use the existing measured Arm uplink estimate to budget
the next held sample against both the challenge and the exact displayed
frame. Sample a still-held input at paint as well as on a fresh status.
Keep one current input and no command queue. Releasing, hiding or losing
authority cancels it. Verify fresh presses move both ways, release and STOP
are acknowledged, no motion reappears after release, and repeated real
loss trials report all failures. Keep the full capture and HTTP age bound
and the host's authoritative 4 s gates.

In combined-11/severe-01 the operator moved in both directions, but the
second hold lost its displayed image before pointer-up. The status channel
was silent for 2.23 s and both camera slots remained idle for 1.77 s after
image 144. Keep status notifications as the fast path. If no read has
started for 300 ms, poll the same latest JPEG endpoint in an available
slot. Do not mint a frame on a 204, or change the age of a held image.
Recheck that motion stops on actual image loss. No polling of a hidden
preview or a different camera session.

Keep full HTTP request time in the displayed JPEG age. An experimental
clock-offset adjustment in slow-05 did not prevent the failing hold and
was removed. Do not change JPEG quality or count a stop caused by loss
of freshness as a successful operator release. Confirm motion over the
observed nonzero command interval ending at the release acknowledgement,
using the original render callback timestamps and independent body samples.

## Repeated GPU map creation

The worker for loss-08/severe-01 was killed by Docker after 22 retrieval
initializations, including the attempted map. The host had a 24 GiB container
limit. Keep the old worker log, Docker state and failure before changes.
On a fresh diagnostic worker, repeat map creation using the raw Gazebo
camera calibration from a successful run. Sample cgroup anonymous, file,
swap, peak and GPU allocator data after each response. Stop this experiment
before the container reaches the original limit. Check a new map has no
prior frames, agents, Gaussians, or indexed keyframes. Replay and drive on
the new worker after the loop. Checkpoint reload and fresh data after a
populated map are separate requirements. Do not increase the memory quota.

## Live JPEG transport measurement

Combined-13/severe-01 had valid Drive and a render, but only two reverse
captures. One ingest took 1,989 ms round trip. Keep these observations.
Test a negotiated HTTP image/jpeg body with the original encoded bytes
and source metadata. Compare the exact SHA-256 on both sides. Keep the
JSON endpoint for earlier peers. Never retry a timed-out POST or switch
encodings on an error. Compare user-visible software behavior at the same
rates, losses, input durations and thresholds. Log service time separately
from round trip, GPU and client link statistics separately from sensor
omissions. Report repeated trials including failures. Fewer transferred
bytes alone do not establish better mapping quality or lower latency.

### Idle and interruption scenarios

Keep jpeg-01 through jpeg-04, including the failed attempts. A forward
capture took 2,884 ms including 97 ms in the worker after several seconds
of stillness. Another run lost image freshness and another failed during
stream startup. These timings alone cannot identify a failed handshake.
Check actual socket reuse, request write time, header wait and response
read time on each ingest. Compare the same conditions with an advertised
60 s keep-alive, retiring a socket at 45 s or observed EOF. Use the same
5 s read budget for session and inventory as overview. Never reissue a
POST. Verify an older worker still receives JSON on the original policy.

Run the browser against a 15 s stationary source followed by motion. Run
clean, omissions, combined and three severe combined attempts on separate
Gazebo launches. Report every attempt. Independently interrupt each link
while Forward is held. A worker outage must leave Drive and release
available. On operator loss the host must stop and disarm. Release before
restoring the link, check for unintended motion and only then make a new
explicit Arm and gesture. Record real packet drops and the UI on recovery.

### Very low camera cadence

The operator screenshot showed about 1.2 displayed FPS and 3.6 s of image
age. Test the same walk with a **1.5 Hz** sensor, losing every fifth RGB
callback, and both impaired network links. This gives a nominal 1.2 Hz
upper bound before further network losses. Measure actual paint cadence,
age at paint and the longest gap between distinct frames. The screenshot
does not establish where loss occurred, nor its distribution. This stress
case is a sensitivity check. Keep the same motion durations and the same
three distinct captures per direction. Never stretch a gesture, interpolate
poses across a missing frame or relax a control deadline to pass this case.

### Concurrent JPEG requests and delayed UI effects

Preserve drive-03 and drive-06 through drive-08. In drive-03, 25 of 67 JPEG
responses repeated a source. In drive-06 and drive-07 Chromium sent drive
and release together despite the pointer still being down. In drive-08 the
current transfer was no longer fresh. Keep the same two HTTP slots and
full request-time age bound. Tell the host which other request is still
in progress. When both reads select identical source evidence, return one
JPEG and one uncacheable 204, even when requests overtake each other.
Compare suppressed responses, duplicate payloads, fresh paints, motion,
faults and camera layout on new trials. A finished transfer cannot suppress
a subsequent independent request. Do not coalesce explicit evidence, phone
observer requests or requests belonging to separate sessions.

Cancel an invalid hold before image load callbacks can submit it. Recheck
active input after actual browser paint. Log commands sent before release
and check for interruptions in both browser and host observations. A real
expiry during a hold remains an interrupted trial. The disconnect check
must also preserve the viewport including the reconnect notification.

### Package rehearsal without the board

Build a fresh camera-only kit with the real packaging script and a local
test configuration. Run the exact generated start and stop scripts, files,
hash checks, operator entry point and browser flow. Use a private home
directory, a network-isolated ROS Noetic container and the copied vendor
messages. Remap the recorded source to the kit's default USB camera topics.
A local Unix socket bridge joins the container's loopback to the test
operator because this rehearsal uses two network namespaces. Record the
relay PID, motion flags, source topic, instance, UI and final stop. Never
enable the manual profile in this exercise. This covers software packaging
on x86-64. It cannot exercise kit SSH, Pi OS, USB exposure or real gait.

### Independent Drive diagnostics

If the mapping worker cannot be reached, leave that trial failed. Explicit
`--drive-only` runs measure just the simulator, browser and operator link.
Disable the map in the host, label the scope in the report and never use
this evidence to qualify a mapping run. Use the same original SDK, paired
user interactions, body observer, omission counters, stop and layout checks.
Exercise both directions on clean, moderate and severe links at 3 and 1.5 Hz.
Also interrupt the operator link for over five seconds during a hold. Check
acknowledged stop, no automatic movement, stable geometry, a fresh deliberate
gesture and reverse displacement. A separate display outage aborts only the
browser JPEG requests for over five seconds. Check that the host still sees
new camera frames, that moving input ends and that repainting does not
restart motion under a held pointer. Save the timing of the gap and recovery.

### Late Arm and layout under severe loss

In `screen-06`, Arm sent image 26 with little time remaining. The host saw
4.745 s of age and rejected it. A console notice also moved the camera
44 px. Keep the failures in `screen-06` through `screen-09`, including
the interruptions during a hold. The 4 s limits stay unchanged. Use the
elapsed time between sending a live status and receiving its receipt on
the same socket as a scheduling estimate while Arm is pending. Defer
the first send if the displayed image lacks room for that trip. The
original request must still be pending, and only the actually displayed
frame can be used. Do not retry a submitted Arm, carry input over a
disconnect, or use receipts to extend authority. Check both the command
and the independently measured motion. Record actual expiry as failure.
Keep generic notices in the fixed Drive readout, behind specific faults.
At phone size, inspect the actual map legend and canvas together.

### Camera stall based on field observations

Use `runs/2026-12-10-lightnav-physical/offboard-control-diagnostics.json`
or an explicitly supplied diagnostic export from the operator. Derive
median and maximum transfer duration from finite positive client observations.
The original export has 26 observations over 25 painted IDs, large sampling
gaps and one repeated ID at the maximum. These are transfer observations,
not 26 unique exposures, packet times or a distribution of one-way latency.

The `measured` scenario will use Chromium network emulation on only the
real JPEG URL. Select the measured median as a minimum response latency,
switch to the measured maximum after the first accepted Forward motion,
and restore normal latency on release. Keep the 3 Hz Gazebo sensor with
one in five callbacks omitted. Record the source digest, actual request
lifetimes, applied rule IDs, fresh paints, release timing, simulated body
displacement and map progress. Require a real 200 JPEG during the delayed
interval with at least 95% of the requested latency. Keep the existing
hold, map, layout and stop gates. A missing export or no measured effect
fails this case. The separate Linux scenarios exercise packet loss,
bidirectional latency and the worker link.

### Losing the process that owns a worker

Kill only the test SSH tunnel while the diagnostic worker is healthy.
The remote owner must collect the exact container state, exit code and
logs and remove its Compose project even when the host cannot open a
second SSH session. Verify the original ID, project label, network and
forwarded port independently. Losing the foreground launcher, EOF,
an unresponsive owner (30 seconds without a pulse) and the container
exiting itself must also end the session. Retain mounted results. No
cleanup by shared port, image or name prefix is permitted.

Exercise the same remote script with an isolated, CPU-only Compose
lifecycle fixture before the GPU run. Require a real container with the
intended owner, and reject mismatched owner input before launch. This
local check covers ownership and teardown only. Report injected loss
of an actual remote GPU tunnel separately.

### First input after a delayed Arm

In sample-02 and sample-03, Chromium made Forward or Reverse available
when the visible ID had less time remaining than the estimated uplink.
The send path skipped the first command, then expired without sending
any motion. Keep ownership, sequence, lease and camera deadlines unchanged.
A direction must be actionable when first enabled. Observe the same
painted-frame and uplink decision on the button, pointer, keyboard and
joystick, with release and Stop independent. Keep a direction disabled
while awaiting a usable paint. Never replay an input received during the
wait. Record failed camera requests as well as completed transfers and
the times the steering affordance was unavailable. A hold interrupted
before the intended release remains a failure even if the UI stays still.

### Backpressure on repeated Drive updates

In budget-01 one uninterrupted Forward press sent three updates for the
same painted exposure. Motion started, then a late copy of that frame
reached the host aged 4.987 s. Its challenge age was 3.171 s. Keep both
host checks. For continuous Drive when the command lease covers the entire
image lifetime, send at most once per unchanged input and displayed ID.
The accepted command's lease cannot run out before that ID expires. A
new direction or new press can use that ID again. Always send release and
retain short-lease renewals on profiles where the image can outlive a
command. Compare real outgoing IDs, signed body travel, receipt counts
and release time in the same Chromium tests. Also check late HTTP polls
when both image slots are occupied. A poll can only fill an empty
pending slot and a notification always takes its place.

### Local simulator timing control

The original ARM guest missed the 50 ms RPC deadline in combined-12
and budget-05. The second failure took 50.17 ms on the host, with
a 20 ms simulation step and no throttled cgroup periods. Retain both.
Exercise the supported `PUPPYPI_SDK_PYTHON_SWITCH_S=0.0005` diagnostic
override alongside 0.001, using the same actual joystick-autogait SDK
hash, 50 ms RPC and 80 ms step limits, original low-level watchdog and
4 s operator limits. Check the guest's startup event and cgroup figures.
Compare multiple independent Chromium sessions. A lack of a deadline
miss in a finite sample cannot establish the cause or qualify a change
to the default. Keep control failures separate from camera and network
results.

### Temporary loss of video after releasing input

In an isolated Gazebo Drive trial, pair once, Arm once and withhold
subsequent image transfers at the browser. While the last painted ID
still fits the deployed window, press Forward with the keyboard, release,
then Reverse with the pointer and release. Verify both directions reached
the host with that same source ID and two independent zero receipts.
Continue withholding video for more than 6 s with both inputs released.
Require the original still, disabled directions and an unchanged neutral
session if the host remains ready and confirms ownership and zero. Restore
image delivery. Check availability without a new Arm, no unsolicited
command and explicit Stop. Session loss, controller failure and an active
hold interrupted by loss remain separate scenarios.

### Recovery layout and late status

A latched SDK timeout in budget-05 moved the camera 118.84 px. Its
screenshot also reported another driver while the same connection
was stopping. Distinguish a locally cleared grant with an old owned
status from a different controller. Show recovery in the Drive controls
without changing the live image rectangle. Keep copy, recovery, timing,
disabled directions, Arm and global STOP accessible. Compare the actual
camera rectangle before, during and after an injected diagnostic and
inspect the 667, 900 and desktop browser layouts. A browser-only fault
fixture qualifies presentation only.

### Stale responses occupying both camera slots

In cadence-05 the transfer of frame 87 remained active well past the
successful paint of 88. It occupied one slot while the other was also
delayed. The held image expired before release. In cadence-02 frame 67
similarly finished after 70. Preserve both runs. Keep two active requests
and one replaceable trigger. Reclaim a slot only if a verified response
header identifies strictly older evidence in the same session as an
already decoded, delivered JPEG. Unknown, equal, different-session and
newer identities cannot be superseded by this rule. A status update alone
cannot cancel a request. Check order, disposal, abort and timeout accounting
and that no superseded frame is marked as displayed. Repeat the walk with
both links impaired, count retired requests, measure the interval between
new paints and retain any expired holds as failures. Keep the complete age
bound, source JPEG and all operator and SDK windows unchanged.

### Actionability between updates

In link-04 the button was still enabled during a 630 ms status gap.
The operator held Reverse for 3.23 s. The visible frame had only 631 ms
left at pointer-down and could no longer reach the host in budget. The
browser accepted no gesture and sent no Reverse. Preserve this failure.
Use the current frame and status expiry instants for both input and UI,
including the interval without renders between status deliveries. Withhold
new browser images and status while neutral. Verify the control becomes
unavailable before the next packet, and cannot queue a press that executes
on return. Never wait past a hold's expiry to show a successful trial.
For live walks check readiness at the button immediately before mouse-down.
Record every gesture and reject an ignored press, including during jitter.

### Throughput visible to the operator

The paused view in link-02 showed Processing FPS of 28.661. The observer
measured 1.13 unique paints/s and 15 integrated exposures in 28.335 s.
Distinguish the worker's existing compute rate from displayed RGB and
the mean wall time rate of acknowledged INTEGRATED results in Scout.
Use elapsed monotonic time from stream start to exit, including missed
ticks, static skips, network and worker waits. Accumulate active intervals
across resumes of that same session. Freeze the average during pause and
clear it for a new map or session. Compare the browser label against a
paused HTTP receipt count and measured duration during a walking test.
Check small landscape and desktop layouts. No change to inference,
sampling, quality or command budgets is part of this measurement.

### Interactive launcher teardown

Start the actual `make gazebo-field` on free test ports with its default
Drive-only profile. Record the SDK, Gazebo and network container IDs, its
private evidence directory, all three listeners and a successful HTTP
response through the impaired link. Simulate loss of the foreground process
by killing only this invocation of Make. In a separate launch kill only
its trial runner. Require the three original containers and listeners
to disappear within 25 s without manual intervention and preserve link
counters. Run a fresh interactive session with Chromium, drive both ways
and end it normally. Keep any incomplete teardown on record and never
clean up another instance by port or name.

### Normal SDK logging and slow-network qualification

The instrumented clean trial `qualify-07` missed the unchanged 50 ms RPC
deadline during Reverse at 50.202 ms. The caller detected the overrun at
decode. The matching guest trace captured 20.88 ms from the host send to
header read and another 29.22 ms to return from send. The added trace
hooks and synchronous log writes run on the real sample path. This is not
enough evidence to attribute the delay to tracing. Preserve the original
12 attempts. Exercise the normal deployment setting with RPC tracing off
on three fresh clean sessions and the same field, edge and extreme walks.
Print the effective trace setting, retain normal fault timing and confirm
the same SDK SHA, interpreter interval and command windows. An explicitly
instrumented trial must still be available for diagnosis. Keep all failures.

### Loss of visual overlap

Packet drops and deliberate source omissions need not cause a tracking
loss. Check the separate S-B1 and S-B2 cases in document 85. In the
furnished room use only manual Chromium gestures to turn toward a blank
wall, approach it, release and STOP. Switch back to the map and inspect
the banner, actual agent state, receipts and Gaussian count for five
seconds. Back out and turn back toward the previously mapped scene, then
observe for at least four seconds. Do not click relocalization or reset
the session. Require actual LOST, no integration of lost frames, recovery
to ACTIVE, zero consecutive loss, new integrated frames and renewed map
growth on the same worker session. Retain the full pose, action and
source evidence. A wall trial with no tracking failure cannot qualify
recovery. A controller failure cannot qualify tracking loss either.

In `visual-01` the worker correctly retained an ACTIVE ingest session
while reporting `last_lost=true` and `consecutive_lost=25`. The first
test incorrectly checked for a session state named LOST and stopped
before the return. The browser showed LOST in the banner and ACTIVE
on the map marker. Check the actual tracking fields, unmatched receipts
without poses, five seconds of frozen map counts and an unchanged
ACTIVE session. Inspect the actual drawn label and 3DGS snap action
during loss. Both must identify the last known pose. After backing out,
require new integrated poses in the same session and an ACTIVE marker.
Keep the initial failed trial and distinguish loss on a fast turn from
loss first observed at the wall.

### Distinguish a failed match from an unmatched submission

The recovered view in `visual-02` showed both "Lost 5" and "6 lost".
The worker counts each initial tracker failure before attempting immediate
relocalization. The Scout stream records the final outcome per submission.
Keep both counters, the current consecutive count and the existing worker
contract. Use separate labels. In Chromium compare final unmapped counts
to LOST receipts after pausing, and tracker misses to the session snapshot.
Exercise the labels with unequal counts, inspect the recovered marker and
make sure the row remains readable on a small display.

### Changing reception on one Arm

Use the field sensor at 1.5 Hz with every fifth callback suppressed
and the remote GPU link. Pair in Chromium, start the real mapper and
click Arm once. Perform two Forward/Reverse pairs of four seconds each.
While the first Forward is active change the isolated operator network
from moderate to severe. Restore moderate during the first Reverse.
Retain both phases' actual kernel options, qdisc handle and packet counts.
Use the existing TCP sockets through the same two isolated links.
After each release require acknowledged zero, no motion without a new
press and the same SDK and ownership. Observe at least five seconds of
neutral after the first pair. Do not retry ignored presses. Require one Arm,
no early release or unrequested command, unchanged Drive geometry and
explicit STOP. Check each leg against at least three distinct integrated
exposures and independent ModelStates samples within 50 ms. Require a
consistent signed direction, new keyframes and scene growth, fresh depth,
no unresolved loss, one map and one worker session. Preserve all failures,
including a premature neutral during poor reception.

### Neutral guidance during network jitter

`variable-01` completed four holds with one Arm, but the footer text
appeared and vanished twice after releasing Forward. The two intervals
were about 250 and 700 ms. Keep immediate disabled directions, actual
age/status checks, release, STOP and all fault messages. Use one stable
hint while continuous control is armed explaining what dimmed controls
mean. Require the hint to stay in place through changing reception and
through the six-second camera interruption at neutral. Capture its
text, height and width, button state and viewport positions in Chromium.
A stable hint cannot turn a disabled press into an accepted gesture.

For the same neutral interruption, inspect the landscape sizes
896 × 414 and 667 × 375 as well as desktop. A legacy landscape
stylesheet can hide guidance below 600 px. Collect actual client
dimensions, clip and position, keep the direction buttons, STOP and
Disarm visible and verify that no press is queued at recovery. These
are Chromium viewports, not physical phones.

### Inspect the full result at phone size

`variable-04` reached 3DGS on a 896 × 414 viewport. Its screenshot
showed a decoded image but only the top portion was on screen after
clicking Snap. Record that limitation. Repeat at 896 × 414 and 667 × 375.
Scroll the map into view, require the full decoded render to fit and
capture it. Select Top-Down and check the entire canvas and legend
together. Use the same actions with the packaged ROS replay. A view
that can be reached by scrolling does not establish automatic framing.
