# Motion matrix and vendor model mass audit (Gazebo, original SDK)

Date: 2026-11-15. **Diagnostic only; nothing deployed or changed in supported code.**
Raw data and scripts: `runs/2026-11-15-motion-matrix/` and
`runs/2026-11-13-vendor-joystick-diagnostic/`. All runs use:

- the original ARM SDK through QEMU;
- the robot-backup `puppy.py` (sha256 `eb706f…`);
- the original `VelocityAutogaitFun`, which is the official joystick topic;
- the vendor launch and model.

Measurements come from read-only Gazebo `ModelStates`. They are taken 1.5 s after
Stop, in the start body frame. Each case holds the command for 3 s, except
15 cm/s straight runs, which hold for 2 s.

## Vendor model mass defect

The xacro-generated vendor URDF totals **0.287 kg**, and its feet carry
0.0391 kg each, which is 54% of the total. The body link has only 0.066 kg.

The published product weight is **720 g**. The probots listing of the Hiwonder
spec reads "Product Weight: 720g", with "8× HPS-0618SG" servos and a "7.4V 2200mAh"
LiPo battery. Shop listings give 8 kg·cm servo torque; the vendor URDF uses 0.5 N·m.

The official ROS1 simulation course uses Gazebo to display joint states published
by a physical robot. It is not presented as a dynamics model, so its inertial
parameters were likely never tuned for walking. The project camera link adds no
mass.

## Results: vendor model versus a corrected-mass diagnostic

Corrected-mass variants are written only into a private copy of the scene
generator:

- **body720:** the missing mass is added to the body so the total is 0.720 kg.
  Body inertia is scaled by the same mass ratio.
- **lightfeet:** as body720, plus each foot is set to 0.005 kg. The 5 g foot mass
  is an unmeasured assumption.

Both variants are diagnostic models, not vendor material.

| Case (nominal) | Vendor mass (4 runs) | body720 (2 runs) | lightfeet (2 runs) |
|---|---|---|---|
| Forward 5 cm/s (+15 cm) | +7.6..+9.6, yaw -4..-6° | +11.8, +12.2 | +12.5, +13.0 |
| Back 5 cm/s (-15 cm) | -18.2..-20.7 | -15.3, -15.6 | -16.1, -16.7 |
| Forward 10 cm/s (+30 cm, earlier runs) | +21.6..+23.1, **yaw -11..-13°** | not run | not run |
| Forward 15 cm/s, 2 s (+30 cm) | +24.3..+25.6, yaw up to -5.7° | +24.1, +24.8; yaw ≤ 2.4° | +26.7, +28.2; yaw ≤ 3.5° |
| Back 15 cm/s, 2 s (-30 cm) | -31.6..-34.0 | -33.6, -33.8 | -33.2, -33.9 |
| In-place left 20 deg/s (+60°) | +74..+96°, drift -4.7..-7.3 cm | +66..+68°, drift -7.3..-8.4 | +56..+70°, drift -10.4..-12.8 |
| In-place right 20 deg/s (-60°) | -75..-86°, drift -5..-7.5 | -65..-73°, drift -6.1..-6.5 | -61..-72°, drift -6.1..-6.8 |
| Forward 15 + left 20 (arc) | +28.4 / +18.7 left / +66° | +31..+32 / +9..+12 / +55..+63° | +31..+32 / +11..+14 / +56..+64° |
| Forward 15 + right 20 (arc) | +27.3 / -24.4 / -72° | +27.4 / -19 / -59..-65° | +28.5 / -15..-20 / -53..-71° |
| Forward 5 + left / right 20 (slow arc) | +7.4 / +6.8 fwd, ±75° | **0..+2.6 fwd, ±23..33°** | **+0.6..+4.4 fwd, ±40..51°** |

The vendor-mass column for the arcs and the 10 cm/s row comes from one or two
runs. The corrected variants have two runs for the listed subset; a third
lightfeet repeat closed its connection under host load and is retained as a
failure.

### Other observed behaviour

- **Reverse arcs.** Backward 15 cm/s with left yaw turns the body clockwise (-70°).
  The robot-backup `puppy.py` explicitly negates yaw when `x < 0`
  (`corrected_yaw`, lines 353-358). This is vendor behaviour: reversing with left
  steering behaves like a car. The GitHub copy lacks this branch; the robot's copy
  is the one executed.
- **Lateral (`y ≠ 0`).** Both vendor callbacks act only when `y == 0` and silently
  ignore anything else. The project simulator rejects strafe explicitly
  (`unsupported_lateral_command`) and revokes authority. This was observed
  (connection closed, no motion); it is not a defect.

## Interpretation

- **Project code.** No defect was found in the project integration paths tested
  here. The direction signs, the reverse-yaw convention and lateral rejection all
  match vendor code.
- **Direction.** On the vendor model, every straight, in-place and fast-arc case
  moved in the vendor-intended direction, and the results repeated.
- **Effect of the official mass.** Correcting the total to 720 g removed the
  forward/backward asymmetry and the straight-line heading drift. It also brought
  in-place yaw closer to nominal. It **did not** remove the 6–13 cm backward
  translation during in-place turns, and it **degraded** slow 5 cm/s arcs.
  Therefore the mass defect explains part of the simulator bias, but not all of it.
- **Validity.** The real mass distribution, foot mass, servo speed and torque
  curve, and floor friction are unknown. Neither variant is validated. Only the
  physical measurement planned in
  [the first-walk plan](../2026-11-15-physical-first-walk/report.md) can show which
  model is closer.

Adopting a corrected-mass model would modify vendor model constants, which the
approved alignment contract keeps unchanged. It therefore requires explicit
approval. If adopted, it must be labelled "vendor model + published total mass"
and validated against physical data.
