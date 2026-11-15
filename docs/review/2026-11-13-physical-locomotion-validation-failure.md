# Physical locomotion validation failure

Date: 2026-11-13. Status: **OPEN / FAIL. Physical root cause undetermined.**

Later software work: the user approved and ran the unchanged SDK through QEMU
in Gazebo. [Actual execution](../research/2026-11-13-original-sdk/report.md)
supersedes the earlier source-inspection-only state below. It does not resolve
this physical validation failure or establish full-driver/actuator equivalence.

The user spent the afternoon with the real robot available, repeatedly observed
stepping in place, then went home without the robot. The session improved app
transport, visibility and standing posture but did not establish forward body
translation. The failure is inadequate prioritization and experimental isolation:
basic physical locomotion should have been established independently before
spending that hardware window on successive phone/tunnel repairs.

## What exists and what is missing

- Actual vendor ROS topics and installed native SDK executed; this was not an
  invented gait masquerading as the original driver. However, exercising a native
  callback is not a complete reproduction of the vendor locomotion example.
- The direct on-Pi trial sent x=2 cm/s for approximately 2.51 seconds. The user
  observed stepping without clear translation. This bypassed phone and host
  relay, so tunnel latency cannot explain the entire physical failure.
- The phone path published x=+/-1.2 cm/s, with later ACK timeouts. Its transport
  stability and hardware motion requirements both remain open.
- The manual path incorrectly supplied a -10-degree generic body-pitch default.
  Calling original vendor `go_home` and selecting zero pitch made the body more
  level according to the user. The user then reported continued stepping in
  place. The posture correction did not establish locomotion.
- Gazebo uses a different project-owned KDL gait. Its measured displacement
  provides no physical acceptance for the installed Hiwonder controller.

## Offline comparison with the actual acquired vendor example

The backed-up `puppy_demo.py` sets pose and gait explicitly, then sends velocity.
Its selected Trot uses x=5 cm/s, pitch zero, x_shift=-0.6 cm, overlap 0.2 s,
swing 0.3 s, clearance 0 s and foot lift 8 cm. It sends pose once, waits,
sends gait once, waits, then sends velocity and holds for 0.8 seconds before
cleanup. The project relay instead sends pose on every nonzero request and
does not select a gait; previous tests therefore did not reproduce this example.

These are verified source differences, **not a proven cause of stepping in
place**. Increasing speed, changing gait or removing repeated pose publication
must not be reported as a repair without execution evidence. The actual gait
configuration during the failed trials was not captured. Other native nodes
advertised command publishers; no source-correlated trace establishes that they
actually interfered. Pose and velocity use separate callback paths, so a race
is a hypothesis until measured. No deadband/minimum-speed explanation is proven.

Source hashes, paths and a restricted execution of the original constant-setting
statements are recorded in ignored
`runs/2026-11-13-physical-audit/source-comparison.json`. That inspection does not
execute the SDK or the original ROS example. The native SDK is an ARM shared
object; inspecting its symbols is not running or qualifying it.

## Next hardware session: establish the native baseline first

### Concrete vendor-controller simulation path found in the acquired source

Further inspection of the backed-up original `puppy.py` found an existing
`PUPPY.pub` path controlled by `joint_state_controller_pub_topic`. It calls the
actual SDK's `get_coord()` and `fourLegsRelativeCoordControl(coord/100)`, applies
the original knee-angle conversion and publishes eight Float64 joint targets.
Its topic names and joint order match the current Gazebo controller YAML.
This is stronger than guessing a new SDK-to-simulator API: the original mapping
already exists and must be reused rather than independently rewritten.

This source path has **not** been executed in the current Gazebo app. The saved
SDK is an ARM64 shared object that ran with the Pi's Python 3.8 environment;
the host/simulator is x86_64. Compatible ARM execution/emulation or a verified
compatible vendor build must be established. The original node also initializes
board/servo, IMU and arm hardware paths. A simulator integration needs an explicit
virtual-I/O boundary for those hardware operations while retaining the original
locomotion implementation and joint conversion. Original controller timing versus
Gazebo simulation time also requires measurement. A source flag alone does not
establish an executable or equivalent simulation.

Proposed integration revision, not yet selected or implemented: actual unchanged
SDK gait/kinematics → original vendor joint conversion/publication → Gazebo's
existing joint controllers. Retain the KDL gait only as a separately selected
comparison backend; never as a missing-vendor fallback. Preserve exact SDK/source
hashes, record any minimal I/O patches, compare original/adapted joint outputs on
paired commands, then test dynamics. Even that controller-fidelity gate cannot
replace later physical travel/contact validation. No live backend was changed
by this inspection.

1. Record the actual calibration, controller source/SDK hashes and active ROS
   publishers. Capture velocity, pose and gait traffic with publisher identity
   while observing the robot. Do not infer exclusivity from an idle topic list.
2. On a clear floor area, execute the original installed `puppy_demo.py` as a
   separate, explicitly authorized physical experiment. Its speed and foot lift
   differ from the previous restricted desk trials. Preserve the original source
   and establish an independent zero/Stop path before running it. Do not silently
   raise the production commissioning limits to match the example.
3. Record an external video with fixed distance marks. Separate leg cycling,
   body translation, direction, stopping and physical distance. If the native
   example does not translate, investigate its actual gait, competing commands,
   calibration, power and contact behavior before returning to phone networking.
4. Only after native baseline translation passes, compare the same original
   controller/profile through the project relay, then LAN app, then tunnel/phone.
   Keep one source of command authority and change one boundary per comparison.

Preparation can reduce uncertainty while the robot is unavailable; it cannot
establish traction, assembly/calibration correctness or successful body motion.
Until physical distance is observed, the answer to whether the real robot will
move is **unverified, with the last actual trial FAIL**. No simulator, mock,
source audit or documentation update closes that gate.
