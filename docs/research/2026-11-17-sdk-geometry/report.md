# SDK-to-Gazebo geometry: conversion, saturation and next experiment

Date: 2026-11-17. CPU-only diagnostic research following the failed geometry fit.
No physical robot access, GPU, paid API, live-app restart or production change.

[PDF report](report.pdf) · [measured summary](evidence.json) ·
[source receipts](sources.json) · [artifact hashes](artifact-index.json) ·
[proposed implementation contract](../../73-sdk-transmission-calibration-proposal.md).

## Finding and decision

**The failed geometry fit is not simply evidence that the vendor URDF has wrong
link lengths.** A deterministic discrepancy exists between the manufacturer's
approximate motor-to-knee conversion and an independent geometric reference,
especially when the leg is folded high. Actual SDK pulse saturation and original
board clipping add a second, separate limitation. Neither is a GPU issue.

The conversion coefficients are original Hiwonder code, not a project-invented
polynomial. Adopting original code without qualifying its operating envelope was
insufficient. This result does not establish a bug in the physical gait SDK or
explain the previous real robot's stepping in place.

An actual SciPy PCHIP experiment improves the unsaturated geometric component,
without changing vendor geometry. It is a **project calibration candidate**, not
a manufacturer mapping, measured transmission model or deployed fix. Accepted
pulse cases still include 5.79 mm and 20.94 mm requested-versus-commanded errors.
The original full geometry gate and physical locomotion remain **FAIL / OPEN**.

## What actually executed

| Dimension | Evidence | Boundary |
|---|---|---|
| Original implementation | Actual backed-up ARM SDK under QEMU; original board setPulse; original driver cubic | Virtual actuator I/O, not hardware |
| Static SDK sampling | 323 original grid poses and 211 dense X=0 poses | Desired/commanded geometry, not measured joints |
| FK | Original native Orocos KDL and vendor URDF | No new dynamic Gazebo locomotion experiment |
| Independent reference | Unmodified original Stanford leg IK function, actual SDK dimensions, explicit frame/sole offset | Reference-space diagnostic; not a replacement gait/controller |
| Candidate | Original scipy.interpolate.PchipInterpolator on CPU | Not imported by the supported app |
| Runtime compatibility | Native Python 3.8, SciPy 1.3.3, NumPy 1.17.4 in a disposable container | Production image and live containers unchanged |
| Gait relevance | 587 paired SDK foot/motor samples in nine virtual-I/O cases | No body translation or physical feedback |
| Closed loop option | Official Gazebo four-bar SDF parsed successfully | No PuppyPi linkage dynamics or closed-loop contact test |
| Physical robot / phone | UNRUN | Previous physical locomotion failure remains unresolved |

The original 323-pose input is X=-4..4 cm in 0.5 cm steps, Z=-5..-14 cm in
0.5 cm steps, Y=0. The pre-existing checkerboard split contains 162 fit poses and
161 held-out poses. The unchanged gate is RMS <= 1 mm and maximum <= 2.5 mm.
All distances below are foot **displacement relative to the neutral pose**, not
absolute world-position accuracy. Norms are over XYZ; four legs are included
unless a table explicitly says RF.

## 1. The residual is concentrated near a folded leg

![Measured original-grid residuals](01-residual-map.png)

The largest held-out residual is X=0, Z=-5.5 cm on all four legs. The original
cubic and vendor geometry give 5.993972 mm; the previous four-parameter geometry
fit gives 4.774225 mm. The fitted RF residual is approximately
(+1.223, -0.005, +4.615) mm. Similar errors on all legs point toward a common
representation/conversion issue rather than random leg-specific dimensions.
This is a diagnostic inference, not proof that the URDF dimensions are exact.

The actual SDK constants include L1=74.53 mm, L2=74.25 mm and foot radius=7.5 mm.
The official motion guide describes a linkage-driven knee. A motor angle from
the SDK therefore cannot be treated directly as the articulated URDF knee angle.

## 2. Original cubic versus original geometric reference

![Actual SDK knee-angle behavior and conversion discrepancy](02-knee-conversion.png)

The unchanged original Stanford leg IK function was extracted from the acquired
source with Python AST and executed directly, using actual SDK configuration.
Glue adds the explicit sole-to-leg offset of +FOOT_RADIUS and converts the
reference joint frame with knee_absolute - hip + pi/2. This reuses the original
leg geometry implementation; it does not execute the Pupper controller or
recover the closed-source SDK's internal linkage implementation.

Across all 323 grid poses, the reference hip agrees with the SDK to
4.44e-16 rad. At X=0, Z=-5.5 cm:

| Quantity | Value |
|---|---:|
| SDK hip angle | 1.240263257 rad |
| SDK knee motor angle | 1.421648291 rad |
| Original cubic knee joint angle | -0.995176396 rad |
| Independent geometry reference knee | -0.920902748 rad |
| Cubic minus reference | -0.074273648 rad / -4.2556 degrees |

The cubic is present in the acquired public ROS1 driver at puppy.py:420 and in
the actual backed-up driver at puppy.py:424. ROS2 inspection also found the same
coefficients. Changing SDK dof from 8 to 12 did not expose a different geometric
knee output in the paired probe. The dense sweep shows a near-flat motor-angle
region at high flexion followed by a much steeper change. An internal branch,
limiter or singularity is a hypothesis; the closed implementation was not
recovered, so no particular internal formula is asserted.

## 3. Controlled ablation isolates the conversion

![Paired component ablation](03-component-ablation.png)

| Knee conversion / geometry | Held-out RMS, mm | Held-out max, mm |
|---|---:|---:|
| Original cubic / unchanged vendor | 1.397891 | 5.993972 |
| Original cubic / previous fitted geometry | 0.856379 | 4.774225 |
| Geometry reference / unchanged vendor | 0.943366 | 1.842633 |
| Geometry reference / previous fitted geometry | 0.316082 | 0.668814 |
| PCHIP candidate / unchanged vendor | 0.938685 | 1.789079 |
| PCHIP candidate / previous fitted geometry | 0.328878 | 0.856587 |

**The reference rows are oracle diagnostics, not deployable fixes.** They consume
the desired foot coordinates and bypass actual servo output and limits. They
show that changing the knee representation removes most of this geometric
residual; they cannot qualify SDK-to-actuator fidelity. The fitted geometry is
still not applied. Passing an isolated reference-space bound does not close the
original complete acceptance gate.

## 4. Actual output limits cannot be fitted away

Ten static cases executed the original SDK sender, including servo_force_run,
sendServoAngle(time=100), a bounded completion wait and the actual original board
policy in virtual I/O. These are real SDK outputs and original policy calls,
not just angles multiplied by a guessed pulse scale.

| Requested pose | Actual SDK sender | Actual board result | Meaning |
|---|---|---|---|
| X=0, Z=-5.5 cm | Knee IDs 2/6: 595 us; IDs 4/8: 2405 us | 650 / 2350 us | Board threshold clipping |
| X=0, Z=-5.6 cm | 654 / 2346 us | Unchanged | Nearby pose avoids that clip |
| X=0, Z=-5 cm | 564 / 2436 us | 650 / 2350 us | Same accepted knee target for a different request |
| X=-4, Z=-5 cm | Hip IK=109.923 degrees; sender=500 / 2500 us | Same accepted endpoints | SDK already saturates before the board |
| X=+/-4, Z=-14 cm | Knee 2353 / 647 us | 2300 / 700 us | Other board thresholds also matter |

A source-derived grid classification, with a 1 us uncertainty band, finds 291
poses without detected saturation, 32 limited poses and no uncertain boundaries. That
classification is **derived**, not actual sender execution of every grid pose.
Even the derived unrestricted held-out subset has a previous-fit maximum of
2.65556 mm, above 2.5 mm. Removing limited poses would neither repair the old
failure nor be an authorized acceptance revision.

Actual joystick-autogait virtual-I/O probes also encounter board clipping:
587 samples across x=+/-5, +/-15, +/-25 cm/s, yaw=+/-0.349066 rad/s and one arc.
The original board observes 8,457 pulse events, with cumulative clipping counts
21, 25, 25 and 21 on knee IDs 2, 4, 6 and 8. These are source-level observations;
they are not actuator tracking errors, Gazebo travel or a measured sample rate
for the application.

## 5. A concrete upstream interpolation candidate

The experiment calls original SciPy PchipInterpolator, with extrapolate=False.
Only the original 162 fit poses produce the calibration. Exact duplicate motor
angles are grouped only when their reference outputs agree within 1e-10 rad;
the resulting table has 86 unique knots. The target values are geometric
reference outputs, **not physical transmission measurements**. This is a new
project-owned calibration using an established numerical implementation.

The 161 different-pose validation set includes 20 poses whose knee input also
appears in training. This is disclosed as a transmission-input overlap; the old
pose split is retained but is not called fully independent angle validation.
Maximum held-out knee-angle error is 0.259802 degrees, RMS 0.030615 degrees.

The table was then frozen and evaluated on the previously acquired 211-point
X=0 sweep, Z=-4..-14.5 cm, step 0.05 cm. Static SDK v4 and v5 raw angles agree
exactly for all 323 grid and 211 dense inputs, validating their paired reuse.

| Fresh evaluation | Original cubic | PCHIP candidate |
|---|---:|---:|
| Fresh-angle poses, excluding training-angle overlaps | 181 | 181 |
| RMS displacement error on those poses | 1.638886 mm | 0.836037 mm |
| Maximum displacement error | 6.954812 mm | 1.492684 mm |
| All in-range poses | 191 | 191 |
| Explicit outside-support failures | N/A for cubic | 20 / 211 |

The 20 requests outside calibration support remain failed requests, not omitted
successes. This is still reference-space, planar component evidence. The table
has not been qualified for other SDK configurations, arbitrary 3D abduction,
assembly changes or actual hardware.

![Fresh component comparison and actual accepted-pulse counterexamples](04-fresh-and-accepted.png)

The following separate comparison starts from the **actual accepted pulse
targets**, decoded with actual SDK servo parameters, then calls original KDL on
unchanged vendor geometry. It measures RF displacement error against the
requested foot displacement:

| Requested X, Z (cm) | Original cubic, mm | PCHIP candidate, mm |
|---|---:|---:|
| 0, -5.5 | 3.058236 | 1.139756 |
| 0, -5.6 | 3.865848 | 1.171770 |
| 0, -5.8 | 2.237624 | 1.167259 |
| 0, -5 | 2.542053 | **5.787891** |
| -4, -5 | **20.811533** | **20.937544** |
| +4, -5 | 1.265589 | 1.017766 |
| -4, -14 | 1.085867 | 1.156768 |
| +4, -14 | 0.638695 | 0.673712 |

The candidate is worse on some saturated requests. A conversion error can
accidentally make an infeasible requested position appear closer; that does not
justify hiding real limits. PCHIP does not make the full original pose domain
reachable. No full-pipeline or physical acceptance is claimed.

## 6. CPU runtime compatibility, not an end-to-end deadline claim

The current native Noetic image initially lacks SciPy. A separate disposable
container installed Ubuntu SciPy 1.3.3 and NumPy 1.17.4 for Python 3.8. The
production image was not rebuilt. Native _cubic.py matches the pinned SciPy
1.3.3 checkout exactly, SHA-256
f747909a855d55258a7adf2175111dbc6b1280e8639afa3acdea76b322d153ac.

Native and host SciPy 1.15.3 produce identical mapped outputs on all 323 grid
motor angles. In 2,000 native evaluations of four knees, P50=7.82 us,
P95=16.27 us, maximum=65.96 us. This excludes SDK RPC, scheduling, ROS, physics,
rendering and phone transport. It does not qualify the unchanged 50 ms loop.
The previous measured SDK RPC maximum of 47.49 ms leaves little margin; a new
complete lifecycle/load test is mandatory after any approved integration.

## 7. Official simulation and a fuller linkage model

Hiwonder does provide a simulation course and assets. The inspected official
workflow starts the controller on a connected physical Pi, enables its joint
publication and starts Gazebo in the VM. The present QEMU/virtual-I/O adaptation
is not that complete original hardware workflow, even though it executes the
actual SDK and uses acquired vendor model assets. No matching native x64 SDK
source/build or fully specified offline PuppyPi closed-linkage model was found
in the acquired materials. This is a search result, not proof none exists.

The acquired Gazebo official four-bar example demonstrates a valid closed-loop
representation in SDF. Its actual model parsed successfully after giving Gazebo
a writable temporary HOME. An earlier read-only HOME attempt failed with exit
139 and is retained. No four-bar dynamics/contact experiment ran.

The current vendor transmission declares SimpleTransmission with reduction=1.
The actual gazebo_ros_control default hardware implementation applies effort
directly to joints. The inspected ROS1 SimpleTransmission represents a constant
ratio, not this nonlinear linkage. Angle matching therefore does not establish
the correct motor-to-joint torque or speed relationship. In an ideal one-DOF
linkage q_joint=f(q_motor), virtual work gives torque_joint=torque_motor/f' and
joint_rate=f' * motor_rate; this explanatory relation is not a measured servo
model or an implemented dynamics correction.

A full closed-loop PuppyPi model would require actual pivot locations, assembly
branch, inertias, joint/servo dynamics and measured validation. SDK L3..L8
constants alone do not establish those missing details. No STEP/STP/SLDPRT/
SLDASM asset was found in the inspected vendor ROS1/ROS2/VM source. Resizing a
generic four-bar and calling it an official PuppyPi model is not acceptable.

## 8. Recommended experiment and unchanged gates

![Current and proposed execution boundaries](05-proposed-boundary.png)

Keep the original SDK, actual accepted pulse policy and unchanged official URDF.
Propose a separately identified experimental profile that maps **accepted motor
angles** through original native SciPy PCHIP in the existing x64 Gazebo bridge.
The calibration's reference-derived provenance must remain visible. Missing or
mismatched tables and unsupported inputs fail explicitly; no cubic fallback,
desired-foot-coordinate shortcut or new inference service is permitted.

The [proposal](../../73-sdk-transmission-calibration-proposal.md) specifies the
dependency, protocol ownership, calibration identities and staged acceptance.
It needs explicit method approval before supported-path implementation. The
old fitted geometry stays unapplied. Neither the original full pose gate nor
the previous physical stepping-in-place failure is closed by this report.

## Reproduction, negative results and cleanup

Raw artifacts live in ignored runs/2026-11-17-sdk-geometry-research/. The
published artifact index binds scripts, plans, inputs and numerical outputs to
hashes. Upstream files/revisions/licenses/local paths are in sources.json.
Vendor license declarations are incomplete; no SDK binary or vendor source is
copied into this report. This record does not establish redistribution rights.

Recorded diagnostic entry points include replay_residuals.py, run_dense_with_board.py,
analyze_angles.py, run_ablation.py, run_pulse_cases.py, fit_interpolator.py,
run_pchip_fk.py and run_fresh_validation.py. Their manifests retain actual SDK
Docker commands and adapter hashes. These scripts use fixed experiment output
paths; archive/select a new run directory before rerunning acquisition. The
native compatibility experiment's JSON/log and script are retained; a separate
full package-install transcript was not captured. Shared kdl-service.log is the
last service stderr capture, not a complete separate log for every experiment.

The original manufacturer's static IK example executed successfully with eight
actual virtual-board calls after preserving its force-run setup and a bounded
completion wait. Earlier probe versions read before SDK asynchronous completion
and saw no initialized targets. They remain in the run as **harness failures**,
not evidence of an SDK API/ABI defect. The Python compile/runtime warning remains
visible; no causal link to these geometric errors is established.

Experiments used bounded CPU/RAM containers, no motion on hardware and no GPU.
Two independent SDK probes briefly overlapped; therefore the planned maximum
of one concurrent SDK probe was not met throughout. No throughput qualification
uses that overlap. Outputs used here are deterministic static values or bounded
source observations. Current task-owned diagnostic containers were removed;
the two old November 13 live PuppyPi containers and unrelated services were
left untouched. No broad prune, root image deletion, commit or push occurred.

Documentation verification: make check passes. The complete report/proposal PDF
has 11 pages; all pages were rendered for visual inspection, with no detected
out-of-page words. No production code changed, so application tests/build were
not rerun for this documentation delivery. Diagnostic execution results above
remain distinct from integration and physical acceptance.

## Primary materials

- [Hiwonder motion/IK course](https://docs.hiwonder.com/projects/PuppyPi/en/latest/docs/4.ROS1_Motion_Control_Course.html): linkage and coordinate conventions; corresponding source MD acquired locally.
- [Hiwonder simulation course](https://docs.hiwonder.com/projects/PuppyPi/en/latest/docs/6.ROS1_Simulation_Course.html): documented Pi/VM workflow, also acquired as source MD.
- [Hiwonder ROS1 original conversion](https://github.com/Hiwonder/PuppyPi-ROS/blob/210708b5f89c1efa176a707599830d6c1970d52e/puppy_control/scripts/puppy.py): inspected original cubic.
- [Stanford original leg IK](https://github.com/stanfordroboticsclub/StanfordQuadruped/blob/dc0c5e2089cf2c0aac3c59982a4f140c31803175/pupper/Kinematics.py): original function executed for diagnostics.
- [SciPy PchipInterpolator documentation](https://docs.scipy.org/doc/scipy-1.15.3/reference/generated/scipy.interpolate.PchipInterpolator.html): original implementation called, without extrapolation.
- [SciPy native source](https://github.com/scipy/scipy/blob/802f4eac0eadd6c1372b0cf6c04d97ea26c00c57/scipy/interpolate/_cubic.py): matches the actual native-runtime module hash.
- [Gazebo official closed-loop tutorial](https://classic.gazebosim.org/tutorials?tut=kinematic_loop): actual acquired four-bar SDF parser test, not a PuppyPi dynamics model.
