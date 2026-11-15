# Simulation versus real PuppyPi: end-to-end fidelity audit

> 2026-11-16 correction: this historical audit contains hypotheses, not physical
> measurements. Raw SDK servo-space scaling is 636.62 µs/rad for hips and knees;
> the larger knee regression coefficient was against converted URDF angles.
> The small-stride 28–53% horizontal-envelope comparison is not a general link
> scale error. Wider SDK/KDL validation still fails after a bounded fit. Actual
> servo stiffness/deadband and the cause of earlier timeout events remain unknown.
> See [the source/execution continuation](../2026-11-16-claude-continuation/report.md).

Date: 2026-11-15. Read-only audit, using:

- an independent reviewer that was given code and vendor sources, not prior
  conclusions;
- spot checks of the reviewer's key claims;
- runtime measurements taken from the recorded evaluation runs.

No physical measurement exists, so "real" means the robot-backup source code and
configuration plus published specifications.

**Verdict: the simulation does not yet match reality in every aspect.** The
controller and command semantics match. Low-level physics, actuator behaviour,
calibration, sensors and power remain different or unmeasured.

| # | Aspect | Status | Evidence |
|---|---|---|---|
| 1 | Gait SDK, `puppy.py`, joystick callback and gait | **Matches** | Same `HiwonderPuppy.so` (sha256 00d6c7b3…) and `puppy.py` (eb706f48…); `VelocityAutogaitFun` with boot `GaitConfigFast` |
| 2 | Servo-space mapping | **Matches** | Reviewer regression: hips 636 µs/rad (residual about 1 µs); knees about 834–862 µs/rad (residual 0.3–3 µs) |
| 3 | Actuator dynamics | **Differs, large, unmeasured** | Sim uses an effort PID with p = 3 N·m/rad, i = d = 0, so it needs about 10° of error to saturate and sags about 2.7° per joint under stance load. The real HPS-0618SG is a stiff internal position loop with a deadband of a few µs. Limits come from published specs |
| 4 | Leg geometry, URDF versus the SDK's internal leg model | **Differs** | Forward kinematics of the SDK joint targets through the vendor URDF gives foot travel **+28–53% in x** and **+9% in z** relative to the SDK-planned path, with about 0.04 x/z coupling (`runs/2026-11-13-vendor-sdk-port/foot-geometry-audit.json`). The vendor URDF links do not reproduce the SDK leg model |
| 5 | Knee pulse clamps | **Missing in sim** | Real `servo_controller.py:9-13` clamps ids 2/6 to 650–2300 µs and ids 4/8 to 700–2350 µs, about [-1.04, +0.92] rad at the knee. The sim allows ±2 rad. SDK knee targets reach -0.98 rad already at 5 cm/s, so clamping at 15–25 cm/s is likely on the robot (unverified). Sim faults where the real robot clamps silently |
| 6 | Servo calibration offsets | **Missing in sim; correctness unknown** | `servo_deviation.json`: knees -83/+72/+66/+62 µs (about 4–6°). These compensate assembly error, so ideal sim geometry needs none if the calibration is right. The servo 1 offset reset at boot is a race |
| 7 | Mass, inertia, CoM | **Corrected to 720 g from specs, unvalidated** | Vendor values are CAD volume × 1000 kg/m³. Overlay puts 75% in the body at the CAD CoM; the real battery position and CoM are unknown |
| 8 | Contact | **Unknown** | Vendor foot cylinders (r 9.5 mm); μ = 0.4 against the ground plane (the wood floor is visual only). Real foot material, shape and floor are unmeasured |
| 9 | Command timing | **Differs, small** | Real 100 Hz loop and SDK pulses (about 94 Hz per servo under QEMU). Sim bridge samples at 50 Hz. Measured worst control gap 40–50 ms; one earlier gap 0.33 s. SDK RPC up to 49–54 ms against a 50 ms timeout, which explains the intermittent `ORIGINAL_SDK_FAILED: timed out`. 100 Hz is not feasible at the current RPC cost |
| 10 | Clock coupling | **Differs, small** | SDK gait runs on wall time, Gazebo on sim time. Measured sim/wall ratio 0.943–0.996, so the gait runs up to 6% fast relative to physics. The guard (0.75–1.25, cumulative) hides transient dips |
| 11 | Battery | **Differs** | Sim fixed at 7.4 V. Real 2S pack runs from 8.4 V down to about 6.8 V (about ±12% torque/speed) with sag under load |
| 12 | Startup state | **Matches only after START** | Real boot pose is `LieDown`; the joystick needs START (`go_home`). Sim always runs `go_home` |
| 13 | Camera | **Differs** | Real `usb_cam` 640×480, fx 506.5, k1 -0.466 (strong barrel distortion). Sim 960×720, HFOV 68.8°, ideal pinhole, authored mount |
| 14 | IMU | Matches the default (unused) | MPU6050 present on the robot, `imu = None` in both |
| 15 | Yaw envelope | **Wider than vendor** | Sim guest accepts 0.6 rad/s; no vendor client sends more than 20°/s (joystick) or 25°/s (`cmd_vel`). The host already restricts the joystick profile to ±20°/s |
| 16 | Phone-app (WonderPi) command path | **Not represented** | Topic and values are not in the local sources |

## Fixable now from authoritative robot sources (no robot required)

- Add the real knee pulse clamps (5) to the simulation as joint limits or target
  clamping, instead of URDF ±2 rad. This needs the exact SDK pulse mapping.
- Model the real camera (13): 640×480 with calibrated intrinsics and distortion
  from `head_camera.yaml`.
- Restrict the guest yaw envelope (15) to the joystick value for the joystick
  profile.
- Address the SDK RPC timeout margin (9) through CPU reservation or reduced RPC
  cost. Never relax the motion deadline itself.

## Requires physical measurement

In priority order:

1. Servo stiffness and step response under load (3).
2. Weight and CoM (7).
3. Foot geometry and tilt-plane friction (8).
4. Joint angles at commanded Stand (6).
5. Real foot trajectory on video (4).
6. PWM frame rate and the Pi SDK loop rate (9).
7. Battery voltage under gait load (11).
8. Camera mount pose (13).
9. Knee clamping at 15–25 cm/s (5).
