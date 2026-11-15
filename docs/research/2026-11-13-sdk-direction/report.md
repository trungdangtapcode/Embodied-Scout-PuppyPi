# Why Forward moved backward in the SDK/Gazebo experiment

Date: 2026-11-13. Scope: source-grounded research and isolated CPU simulation.
**The deployed Fast profile still fails Forward. No production fix is claimed.**

The [PDF edition](report.pdf) includes the measured comparison and joint traces.
The [earlier execution report](../2026-11-13-original-sdk/report.md) preserves the
public-browser video, its incorrect magnitude-only movement gate and the later
directional correction. Actual physical travel remains FAIL / unverified.

## Main finding

The integration selected the original **Fast gait at low manual velocities**
without establishing compatibility with the vendor model's actuator/contact
response. This configuration reproduces backward motion. Selecting the original
Slow profile, with the same SDK, geometry, PID, actuator limits and 50 Hz bridge,
changes low-speed travel to forward and substantially reduces measured joint error.
This identifies a significant configuration-level cause; it does not isolate a
single contact/friction parameter or prove general simulator/hardware fidelity.

Independent diagnostic interventions also show:

- The same Fast mapping goes backward at +2.16 cm/s and forward at +5 cm/s.
  A universal reversed-X explanation does not fit these observations.
- Raising only the model velocity limit from 2 to 20 rad/s reduces joint error
  but worsens backward travel. It is not an accepted repair.
- Using a 100 Hz bridge, closer to the original publisher cadence, still moves
  backward at +2.16 cm/s. Publication rate alone does not fix direction.
- The original `VelocityAutogaitFun` callback also moves forward at low speed in
  the tested sequence, but shows larger tracking/speed errors than Slow.

All interventions are separately recorded diagnostics. No callback, gait, gains,
friction, command sign, model or runtime setting was changed in the live app.

<!-- pagebreak -->

## Original source and compatibility mismatch

The unchanged ARM64 SDK and backed-up `puppy.py` are the same pinned sources as
in the approved QEMU experiment. The original driver exposes both fixed-gait
`VelocityFun` and adaptive `VelocityAutogaitFun`. The official joystick source
publishes to `/puppy_control/velocity/autogait`; it does not establish that every
manufacturer app uses that path. [Original joystick source](https://github.com/Hiwonder/PuppyPi-ROS/blob/210708b5f89c1efa176a707599830d6c1970d52e/puppy_control/scripts/remote_control_joystick.py)

| Original profile | overlap (s) | swing (s) | clearance interval (s) | lift (cm) |
|---|---:|---:|---:|---:|
| `GaitConfigFast`, selected in the deployed experiment | 0.10 | 0.15 | 0.00 | 5 |
| `GaitConfigSlow`, diagnostic candidate | 0.40 | 0.30 | 0.26 | 4 |

The VM URDF declares joint velocity 2 rad/s and effort 0.5 N m. Its original
effort position controllers use P=3, I=0, D=0. The independently recorded
Stand/Fast SDK outputs at 2 cm/s require sampled target-angle rates with absolute
P95 11.24 rad/s and maximum 17.68 rad/s, across all eight joints/time differences.
These are finite differences of sampled targets, not measured motor velocities.

The inspected ROS implementation computes position-error PID effort. The effort
limit layer then clips effort and suppresses acceleration in the overspeed
direction. **The 2 rad/s value is not a hard kinematic velocity clamp:** inertia
and external forces may still cause overspeed. The actual joint must be measured.
[Original position-controller implementation](https://github.com/ros-controls/ros_controllers/blob/c2348e85abf35cf33cf654a84d61db206abe9a73/effort_controllers/src/joint_position_controller.cpp),
[original effort-limit implementation](https://github.com/ros-controls/ros_control/blob/6b9fd8b3605e047ae1b925857c92998074c803c4/joint_limits_interface/include/joint_limits_interface/joint_limits_interface.h)

At P=3, a 0.167 rad error already requests approximately the declared 0.5 N m
limit before velocity-dependent restrictions. This source-derived explanation is
consistent with the measured Fast knee errors and effort requests. It is not a
complete causal model of the resulting foot-ground interaction.

The manufacturer documents a simulation workflow using the real robot and its
`puppy_demo.py`. This experiment executes original SDK/callback/conversion
components in a QEMU adapter; it has not reproduced that entire original setup.
[Hiwonder simulation guide](https://docs.hiwonder.com/projects/PuppyPi/en/latest/docs/6.ROS1_Simulation_Course.html)

<!-- pagebreak -->

## Measured directional comparison

Each complete four-phase run requests +2.16 cm/s for 2 seconds, +2.16 cm/s for
5 seconds, -2.16 cm/s for 5 seconds, then +5 cm/s for 5 seconds. Each phase uses a
new authority epoch, followed by zero, halt and a 2-second observation interval.
The public phone/tunnel and host UI are absent from this diagnostic path.

Body displacement is projected onto the model-forward direction at each phase's
start. Negative values mean backward. The following table measures movement
**while the command is held**; stopping/post-release displacement is retained
separately in the raw analysis and is not silently added to commanded travel.

| Diagnostic variant | Forward +2.16 cm/s, 5 s (cm) | Forward +5 cm/s, 5 s (cm) |
|---|---:|---:|
| Fast / 50 Hz | -4.273 | +14.015 |
| Fast / 20 rad/s diagnostic | -27.081 | +7.658 |
| Fast / 100 Hz | -4.944 | +12.170 |
| Original auto-gait callback | +3.358 | +15.747 |
| Original Slow, repeat 1 | +7.748 | +22.252 |
| Original Slow, repeat 2 | +6.416 | +19.881 |
| Original Slow, fresh start | +8.483 | Not run |

![Individual diagnostic captures: signed body displacement](direction-comparison.png)

Figure 1. These are individual recorded simulation trials, not confidence
intervals, a hardware benchmark or a general quality certificate. Raising the
velocity ceiling and changing cadence were hypothesis tests, not deployed fixes.

<!-- pagebreak -->

## Measured joint tracking and near-ground motion

![Original target and measured right-front knee motion](joint-following.png)

Figure 2. The target and actual angle are taken from the same original
`JointControllerState` messages. Plot times are host monotonic capture times;
the control implementation and source timestamps remain recorded separately.

| Diagnostic variant | Largest knee error P95 (rad) |
|---|---:|
| Fast / 50 Hz | 0.331 |
| Fast / 20 rad/s diagnostic | 0.153 |
| Fast / 100 Hz | 0.319 |
| Original auto-gait callback | 0.139 |
| Original Slow, repeat 1 | 0.100 |
| Original Slow, repeat 2 | 0.090 |
| Original Slow, fresh start | 0.096 |

The knee statistic is the maximum of four **per-joint absolute-error P95s**
during the 5-second +2.16 cm/s phase. Effort statistics are controller requests
before the lower-level effort limiter, not measured applied contact forces.

Link-state geometry shows substantial foot-center planar velocity near the
floor. This supports investigating slip/contact timing, but is not a force-based
contact classification. The declared proxy uses the exact foot collision
cylinder's lowest support point within 1 mm of the floor; no contact-force
conclusion is inferred from that threshold. The earlier overly tight 9 mm
center-height proxy, which missed ordinary contact-height samples, is retained
as `feet-analysis-threshold9mm.json` where it was executed.

Capture targeted 100 Hz readout with latest-value snapshots; actual rates were
about 93-95 Hz in the initial completed datasets. Streams are asynchronous.
Typical P95 receipt ages were approximately 9-11 ms; this is neither phone
latency nor exact synchronization of separate ROS messages.

<!-- pagebreak -->

## What the evidence establishes

The first two Slow captures repeat the same four-phase protocol; the third
starts with the 5-second low-speed phase and then tests the app's +3.6 cm/s cap
and both yaw signs. This is three observed low-speed direction successes with
one changed sequence, not three identical trials or a held-out benchmark.
At +2.16 cm/s the nominal 5-second distance is 10.8 cm; the observed 6.42-8.48 cm
still has about 21-41% distance error. Direction improvement is not velocity
tracking acceptance.

The fresh Slow sequence measured +15.241 cm at +3.6 cm/s over 5 seconds. Pure yaw
requests +0.15 and -0.15 rad/s over 3 seconds produced model yaw +12.197 and
-21.970 degrees while held, respectively. They also translated backward by
2.608 and 3.990 cm. Turn direction is observed, but in-place turning quality is
not established. Net body movement between release and the later sample is
retained; neither halt ACK nor the 2-second observation window proves an exact
stopping instant.

| Hypothesis | Current evidence and conclusion |
|---|---|
| Phone, Cloudflare or UI creates the wrong direction | The failure reproduces through the native bridge without those layers. They are unnecessary to reproduce this failure. |
| All forward signs or leg indices are reversed | Positive +5 cm/s moves forward with the same Fast mapping. Original ordering and finite-difference URDF geometry do not show a simple universal inversion. Complete geometry fidelity is not established. |
| The unchanged SDK failed to execute | Real SDK hashes, callback counters and changing controller targets establish execution. That does not qualify locomotion. |
| The model's velocity ceiling alone explains direction | Rejected as a sufficient explanation: 20 rad/s gives worse backward motion despite smaller angle errors. |
| 50 versus 100 Hz alone explains direction | Rejected as a sufficient explanation by the complete clean 100 Hz run. |
| Gait/profile compatibility matters | Supported by the Slow and original adaptive-callback interventions while other major components remain fixed. Slow is a concrete repair candidate. |
| One exact friction, torque, geometry or QEMU defect is proven | Not established. The full physical actuator/contact model and emulation numeric equivalence remain unqualified. |

The initial 100 Hz run additionally subscribed to a three-second Gazebo contacts
echo. A command connection closed mid-sequence; its SDK log records
`SDK_REQUEST_EXPIRED_BEFORE_EXECUTION`. The partial capture and contact messages
are retained. Because workload changed and no terminal native snapshot was
captured in that harness revision, it cannot isolate a publication-rate cause.
A later clean 100 Hz rerun completed. No deadline was relaxed to make it pass.

Complete runs preserve the Python 3.7/3.8 ABI warning and connection-close/reset
messages during owned-container teardown. The recorded completed motion phases
have separate native fault snapshots; teardown messages are not erased or used
as evidence of a locomotion pass.

The direction and magnitude of unrequested yaw vary across runs. This does not
establish a permanent right-turn input. It remains a measured drift/quality issue,
requiring individual turn tests and a declared evaluation envelope.

<!-- pagebreak -->

## Proposed revision and remaining acceptance

**Proposal, not deployed:** use the actual original `GaitConfigSlow` as an
explicit low-speed manual-control profile, retaining original `VelocityFun`, SDK,
joint conversion, vendor geometry/controllers and current watchdog/deadlines.
Keep Fast and the adaptive callback as named comparison profiles. Do not silently
switch profiles on failure, invert velocity signs, increase actuator limits or
retune friction to turn a failed trial into a pass.

Changing the supported selected gait requires user agreement under AGENTS.md.
The independent diagnostic authorization does not approve this deployment.
The original live Fast session and its Forward FAIL remain unchanged.

Before claiming the repaired app:

1. Approve the explicit method/profile revision and define the supported speed,
   direction, yaw, displacement/speed-error and stopping criteria before testing.
2. Run the same selected SDK profile through the actual app, including signed
   body/camera-forward travel, transverse drift, yaw and post-release movement.
   A magnitude-only assertion is invalid for direction or requested distance.
3. Evaluate repeated low-speed forward/backward and both turn commands, then
   sustained operation, Stop, lease expiry and required-SDK failure. A zero ACK
   does not establish an instantaneous physical stop.
4. Keep desired SDK coordinates, delivered target angles, measured simulator
   joints, actual contact evidence and body motion distinct. Do not qualify a
   contact model by tuning against only this development scene.
5. With later physical access, run the genuine manufacturer pose/gait/velocity
   baseline first and measure real travel. Share the configuration/callback path
   before comparing relay, LAN and phone. Simulation does not qualify traction,
   calibration, power or physical stop time.

The concrete progress is a reproducible cause investigation and better-supported
candidate configuration. Native x64 recompilation, broad control quality, actual
phone acceptance and resolution of the physical stepping-in-place failure are
not delivered by this study.

<!-- pagebreak -->

## Provenance, reproduction and cleanup

The original SDK SHA-256 is
`00d6c7b31d7e9e1dd688f945d0f550b80a71479382afff384fa2f6c5cac4ff12`;
backed-up original driver SHA-256 is
`eb706f48115e51be034ada9a29fe77e6b46b506d8dacf0eaed39f5890cd7950d`.
Private SDK/source material is not redistributed by this report.

Inspected pinned sources are `.upstream/ros-controllers-0.22.0` at
`c2348e85abf35cf33cf654a84d61db206abe9a73`,
`.upstream/ros-control-0.20.0` at
`6b9fd8b3605e047ae1b925857c92998074c803c4`, and the already acquired
`.upstream/gazebo-ros-pkgs` at
`cd9cc952402375be5f274f39b29399c4087aa839`. Installed package versions match
0.22.0, 0.20.0 and gazebo_ros_control 2.9.3. Relevant sources carry BSD notices;
Hiwonder assets/SDK retain their existing private/source provenance and limits.

Ignored evidence root: `runs/2026-11-13-sdk-direction-research/`.
`plan.md` records the hypotheses, permitted diagnostics and bounds before runs.
`materials.json` retains fetched primary pages, hashes and checkout identities;
`inspected-source-hashes.json` identifies the actual inspected files.

Each case retains `profile.json`, launch/image identity, SDK source hashes,
source patches for its declared variant, `ros.jsonl`, events, analyses, warnings
and an exact-container cleanup receipt. Newer runs snapshot the diagnostic
runner; the first harness versions did not snapshot their own entry file.
This provenance limitation is retained rather than asserting byte-identical
reproduction of an unrecorded harness revision.

The collector observes the original ROS controller and Gazebo state streams.
The analysis/FK/plot scripts are project-owned diagnostics; they do not replace
SDK gait, inverse kinematics, Gazebo physics or camera rendering. The original
full ROS driver/demo remains unexecuted in this QEMU integration.

Each diagnostic used a separate owned SDK/Gazebo pair, private port 18879,
bounded CPU/memory, a 38-second capture and at most 6000 sampled records.
The active app's SDK/Gazebo pair and tunnel were not restarted or commanded.
No GPU, paid API, SSH or physical actuation was used.

| Completed diagnostic case | Variant / scope |
|---|---|
| `baseline-b8259bcb` | Fast / 50 Hz |
| `velocity20-d672f6d3` | Fast / 20 rad/s diagnostic |
| `original100hz-41111172` | Fast / 100 Hz |
| `original-autogait-ad5c4739` | Original auto-gait callback |
| `original-slow-9b3f3626` | Original Slow, repeat 1 |
| `original-slow-8f5e0a6e` | Original Slow, repeat 2 |
| `original-slow-1454858b` | Original Slow, fresh start |
| `original100hz-305c4030` | Partial run with contacts echo; deadline rejection preserved |

All eight exact diagnostic SDK/Gazebo pairs were removed, confirmed by their
cleanup receipts. Only the pre-existing live app pair remains intentionally active.

