# Vendor-aligned SDK/Gazebo app: executed software subset and remaining FAIL

Date: 2026-11-13. The user approved the original Slow profile and requested the
closest available manufacturer implementation. **Source/component alignment and
bounded app execution pass; complete manual-control quality remains FAIL.**

The [PDF edition](report.pdf) contains the source boundaries, figures, measurements
and remaining failures. The [implementation contract](../../70-vendor-simulation-alignment.md)
was written before the change. Earlier Fast-profile backward-motion evidence
and the [direction study](../2026-11-13-sdk-direction/report.md) remain unchanged.

## What was implemented and deployed

Normal Gazebo startup now explicitly requires the original Hiwonder SDK through
QEMU and selects the original `Stand` / `GaitConfigSlow` constants. Fast is an
explicit comparison profile. The custom KDL controller requires explicit
selection; missing SDK, source, metadata or profile never selects it implicitly.

Scene startup reads the preserved manufacturer `gazebo.launch`, adapts its input
paths and SDK initial joints, and executes its node graph. It no longer authors
an independent replacement launch graph. The acquired vendor package is checked
against its original per-file SHA-256 manifest before xacro executes. Original
model geometry, inertias, contact parameters, actuator limits and PID are unchanged.

The selected profile travels from Settings/CLI through the supervisor and ARM
guest to the bridge. Worker metadata and initial joint targets must match the
requested profile, callback and source hashes. The app shows `Hiwonder Slow / QEMU`
and exposes the exact original profile/callback in Source.

The reviewed host bundle is deployed on the existing simulation URL/store;
Library data, tunnel and pairing token are preserved. This is host-served UI and
backend work; no new APK is required. The physical relay was not redeployed.

<!-- pagebreak -->

## What Hiwonder officially provides

The acquired official documentation describes a **VM + physical PuppyPi** ROS 1
workflow: enable `/puppy_control/joint_state_controller_pub_topic`, launch
`puppy_description gazebo.launch` in the VM and run `puppy_demo.py` on the robot.
That physical Pi executes the controller and publishes the original joint targets.
[Hiwonder simulation course](https://docs.hiwonder.com/projects/PuppyPi/en/latest/docs/6.ROS1_Simulation_Course.html)

| Component | Actual selected source / execution |
|---|---|
| Robot model, controllers and original launch | Unchanged `puppy_description` acquired from the official PuppyPi VM; original package hashes verified before use. |
| Gait/kinematics | Unchanged backed-up ARM64 `HiwonderPuppy.so`, executed through QEMU; original Slow constants, `VelocityFun`, `go_home`, stance and joint conversion source components. |
| Launch adaptation | Project XML adapter changes world/GUI inputs, camera-bearing description path and initial SDK joint values. Original node/controller subtrees remain. Source/output hashes and generated patch are retained. |
| Rendering and dynamics | Actual Gazebo Classic with original effort controllers; authored furnished room and virtual camera attachment. |
| Missing physical environment | Virtual servo-output recording, no board/serial/IMU. Full original hardware ROS node and entire manufacturer demo were not executed. |

This remains the explicitly approved QEMU environment substitution. It is not a
native x64 SDK or an unmodified complete manufacturer hardware simulation.
Python/NumPy compatibility differences and the SDK's Python 3.7/3.8 warning remain.
The bridge is 50 Hz; the original source joint-publication loop is 100 Hz. The
prior clean 100 Hz diagnostic did not fix Fast-profile direction, so cadence was
not silently changed as a purported repair.

<!-- pagebreak -->

## Runtime architecture

![Executed integration and separate physical gate; authored architecture diagram](architecture.svg)

<!-- pagebreak -->

## Actual app gesture measurements

These are actual Chromium gestures through the host app, original SDK Slow,
adapted original launch, configured effort controllers and Gazebo dynamics.
They are not physical-phone or robot measurements. Each forward hold lasts
5 seconds. Net travel uses the original phase-start body axes after release,
Stop acknowledgement and a later 1.2-second observation; that is not a measured
instantaneous stopping time.

| App cap / requested speed | While held (cm) | Net after release/Stop (cm) |
|---|---:|---:|
| 20% / 0.72 cm/s | +0.312 | -0.573 |
| 30% / 1.08 cm/s | +3.692 | +2.760 |
| 40% / 1.44 cm/s | +4.570 | +3.998 |
| 50% / 1.80 cm/s | +4.439 | +4.303 |
| 60% / 2.16 cm/s | +8.064 | +7.496 |

![Measured held and complete-cycle travel, including the failed 20% case](complete-cycle.png)

At 20%, the robot initially moves forward only 0.312 cm, then returns enough
that the net result is **-0.573 cm**. This case is **FAIL**. Requested velocity
and measured travel are distinct; higher-cap direction success does not establish
velocity or distance accuracy.

<!-- pagebreak -->

## App image, recording and runtime/failure checks

![Actual SDK Slow app view at 900 by 420](app-900.png)

[Actual 60% app video subset](app-demo.mp4). The clip is trimmed from the genuine
isolated-browser recording, without replacing camera pixels or body motion.
It shows a successful higher-cap subset; it does not conceal or qualify the
20% failure shown in the complete-cycle plot.

The reverse request at -2.16 cm/s produced -11.210 cm while held for 4 seconds.
Left/right requests at +/-0.126 rad/s produced +9.608 / -18.302 degrees over
3 seconds, with -2.903 / -4.619 cm unintended backward translation. Direction
signs are observed, but requested speed and in-place-turn quality remain unqualified.

After 180 seconds of continuous monitoring, another explicit Arm/Forward/release/
Stop subset completed without a native backend fault. Both repeated idle Stops
incremented the actual SDK zero-callback count. This is a bounded idle/later-Arm
check, not five-minute continuous motion or unlimited runtime qualification.

An actual Fast worker was rejected by the Slow host with
`ORIGINAL_SDK_IDENTITY_MISMATCH`; its initial command count was zero. Required SDK
exit during an app motion attempt latched `ORIGINAL_SDK_FAILED: Broken pipe`,
revoked motion and left actual camera frame IDs advancing. No KDL fallback ran.
74 paired coordinate inputs / 592 joint values again matched original conversion
outputs exactly, and expired intent did not increment the SDK command count.
These are separate component/failure gates, not a full-model quality certificate.

<!-- pagebreak -->

## Complete-lifecycle correction and additional original-callback probe

The raw app harness initially set `pass: true` from held-direction, zero ACK and
fault checks. It retained separate post-release measurements. Review of those
measurements exposed the failed net 20% gesture. The raw file and its original
flags are preserved; `app-acceptance.json` explicitly records overall **FAIL**.
The raw flag must never be cited as complete-control acceptance.

The original `VelocityFun` shifts stance X by -0.8 cm for positive commands and
restores the nominal stance on zero. This source behavior is a concrete reason
to inspect the whole motion/Stop lifecycle, not just the positive held segment.
Its exact contribution to body translation is not established by code inspection.

A separate diagnostic executed original `VelocityMoveFun`, which avoids the
nonzero stance adjustment, with the same original Slow gait. Its complete net
0.72 cm/s gesture yielded only +0.267 cm over a 5-second hold plus later Stop
observation, versus a nominal requested 3.6 cm. It improved net direction in that
single probe but still had poor distance response. This callback was **not**
selected or deployed; no new identity/motion algorithm or sign compensation was
invented to turn the deficient case into a pass.

| Evidence dimension | Current result |
|---|---|
| Reuse of selected original source components / launch | PASS on recorded identity, source verification and execution subset. |
| Actual SDK -> Gazebo -> app software execution | PASS for the documented runs. |
| Higher-cap Forward, reverse and yaw direction signs | PASS on recorded bounded subsets; drift/scale errors retained. |
| Complete 20% Forward gesture | FAIL: final position is behind its phase start. |
| Speed/distance accuracy and in-place-turn quality | FAIL / unqualified; no acceptance threshold was weakened. |
| Full original hardware ROS node/demo and exact physical model | Unverified. |
| Actual phone and physical robot travel | Unverified; prior physical stepping-in-place remains FAIL. |

<!-- pagebreak -->

## Running the selected profile and remaining work

The private device SDK/source backup and pinned runtime are prerequisites.
Setup does not distribute a replacement SDK or manufacture missing source.

```bash
make vendor-sdk-setup
make gazebo-setup
make gazebo-vendor-sdk
# Or: make phone-gazebo-vendor-sdk
```

The normal `make gazebo` / `make phone-gazebo` commands also select SDK Slow now.
They build the current UI before startup. Use
`GAZEBO_ARGS='--sdk-profile stand-fast'` only for an explicit Fast comparison;
`make gazebo-kdl-comparison` explicitly selects the different custom controller.
Missing or mismatching required components fail without a substitute.

Do not start another session on the live session's ports/store. Foreground Ctrl+C
cleans only the owned SDK/Gazebo pair. The active session reuses the persistent
`data/gazebo-registration` store and the existing tunnel; reconnect/re-pairing may
be needed after the host restart, but the APK shell is unchanged.

The user requirement has not been redefined to exclude 20%. Its failure remains
open. Further correction needs a separately justified, measured method revision;
neither raising the slider minimum, silently using another callback, increasing
model limits, nor retuning friction constitutes completion of this requirement.

The next actual hardware window must reproduce the manufacturer baseline with
matched pose/gait/callback input and measured travel before comparing application
paths. The current study cannot establish physical servo calibration, effective
actuator dynamics, traction, power behavior or stopping distance while the robot
is powered off. Do not promise simulation-to-hardware equivalence from SDK identity.

<!-- pagebreak -->

## Provenance, tests and cleanup

The preserved original launch SHA-256 is
`b83f9729a42680d202fe22e71945255c17cd011d6d5c801c778c138af92f2d08`.
The SDK and original driver retain the hashes documented in the
[earlier report](../2026-11-13-original-sdk/report.md). The original package
provenance is [recorded with its files](../../../robot_runtime/vendor/provenance.json).
Generated `vendor-launch.json`, `vendor-launch.patch`, `simulation.launch` and
`robot.urdf` are retained from the actual container, including source and output
identities. The reviewed image is
`sha256:d474d08fab3c9ae28fb872661bedb0088f0538dd274b44a79375232e690f91e4`.

Ignored evidence root: `runs/2026-11-13-official-alignment/`.
Key artifacts: `app-result.json` (raw), `app-acceptance.json` (full-cycle review),
`profile-rejection.json`, `paired-worker-result.json`, `move-diagnostic-summary.json`,
`public-result.json`, actual video, source patches and supervisor logs.

Software verification: 297 Python tests, eight scheduler tests and 77 Chromium
browser tests, frontend/package builds and code/docs checks. The first browser
invocation served the older packaged bundle and failed four existing Waypoints
CSS checks. That failed log is preserved; rerunning against the explicitly
selected current bundle passed all 77. These fixture tests do not execute the
SDK; the separately recorded real SDK/Gazebo runs establish that execution scope.

The isolated app run `runs/gazebo/20261113-052201-21a0afc2/`, the wrong-profile SDK
probe, the paired-conversion probe and the original-Move callback diagnostic were
stopped/removed by exact owned name. Old live Fast SDK/Gazebo containers were
also removed during deployment. No global prune, GPU, paid API, SSH or physical
actuation was used. Source materials, historical failure artifacts, Library data
and the user's ignored root `image*.png` files are preserved.

The deployed Slow run is `runs/gazebo/20261113-052919-59cb4e78/`. The subsequent
public-browser 60% Forward/release/Stop subset measured **+2.227 cm signed net
forward travel**, ended unarmed with zero ACK and no backend fault. That limited
public subset does not override the failed 20% or physical gates.
