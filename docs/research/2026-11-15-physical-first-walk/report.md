# Physical first-walk readiness: vendor motion paths and a replay of the failed probes

Date: 2026-11-15. **Research and diagnostic only.** Supported code, the live
simulation session and the robot were not changed. No physical actuation was
performed. Goal: on the next hardware session, make PuppyPi walk the way the
manufacturer's own software makes it walk, with the fewest possible attempts.

## Summary

1. **The failed physical probes were outside every vendor operating point.**
   - On 2026-11-12 the on-Pi probes sent `x = 2 cm/s` on `/puppy_control/velocity`,
     with the boot gait `GaitConfigFast` and no pose or `go_home`. The robot was
     very likely still in the boot `LieDown` stance.
   - The phone path sent `x = 1.2 cm/s` in bursts shorter than 1 s, with a pose
     message before every velocity.
   - Vendor clients use 5..25 cm/s and set the stance first.
2. **Gazebo reproduces the failed probe and predicts that the vendor sequence works.**
   The replay uses the original ARM SDK, original `VelocityFun` and the vendor
   model and launch:
   - the exact physical probe moves the body **2–3.7 cm backward**, in both
     `LieDown` and `Stand`;
   - the official first-run `puppy_demo.py` sequence moves it **forward**.

   The physical outcome was observed by eye, with no measured distance, so this
   is a qualitative agreement only.
3. **Repeated callback invocation is not the failure.** The simulation calls the
   original callback at 25 Hz with the identical `.so` and still walks at vendor
   speeds. Resending a velocity under a deadman lease is therefore compatible with
   the vendor gait engine. This is simulator evidence, not physical evidence.
4. **Smallest physical plan:** first the vendor baseline, then a vendor-identical
   app path. Each step has a defined pass/fail outcome and a defined next action
   (see the plan below).

## How the manufacturer drives the robot (robot backup, verified)

Sources are the `.upstream/puppypi-device-20261112/` backup taken from the robot.
`puppy.py` there is identical to the kit backup.

| Vendor client | Topic / call | Values | Order and rate |
|---|---|---|---|
| Joystick (`remote_control_joystick.py`, starts at boot) | `/puppy_control/velocity/autogait` (`VelocityAutogaitFun`) | x = ±15 cm/s (adjustable 5..25); yaw = ±20 deg/s; y = 0 | Publishes on change only; zero axis on release; START calls `go_home` |
| Official first run (`puppy_demo.py`, docs course 4) | `/pose` → `/gait` → `/velocity` | pose x_shift -0.6, height -10, `run_time` 500; gait 0.2/0.3/0/8; x = 5 | Each sent once, 0.2 s apart; hold 0.8 s; zero on exit |
| `/cmd_vel` | `Cmd_velFun` | Forces Stand, then 16 cm/s or 25 deg/s if the value exceeds 0.5 | — |
| Phone app (WonderPi) | `rosbridge_websocket` | App topics and values are not present in local sources | — |

Further verified facts:

- **Boot state.** At boot, `puppy.py` sets `PuppyPose = LieDown.copy()` (height
  -5, x_shift +2; line 49) and `GaitConfigFast` (0.1/0.15/0/5). Velocity callbacks
  use the current pose, so a client that never sends a pose walks crouched.
  `go_home` (lines 476-488) sets Stand and forces the servos.
- **No arming service is required.** Walking does not need `set_running`,
  `set_mark_time` or self-balancing.
- **Servo offsets.** They are stored in `servo_deviation.json`, with servo 1 = +15.
  At startup, `ros_robot_controller_node.py` line 45 sets PWM servo 1's offset to
  0, while `pwm_servo_control.py` loads the saved offsets. Whichever runs last
  wins, so servo 1's +15 offset may be lost. The physical effect is unmeasured.
- **Battery.** The charger is 8.4 V; recharge below 6.8 V. Use a wide, flat surface.

## What the project's physical path sends (current code)

`scripts/puppypi_ros1_relay.py` publishes only `/puppy_control/velocity`, with
`y = 0`. Its current behaviour:

- **Limits:** commissioning caps of 2 cm/s and 0.1 rad/s. With the default UI cap
  of 0.6, the effective speed is 1.2 cm/s and 0.06 rad/s.
- **Burst rule:** any nonzero burst of 1 s or longer is rejected and the
  connection drops.
- **Pose:** a pose with `run_time = 0` is sent before every nonzero velocity.
- **Not used:** no gait selection, no `go_home`, and no `/velocity/autogait`.
- **Zero commands:** sent on both `/velocity` and `/velocity_move`.

Recorded physical runs:

| Time | What was sent | Outcome |
|---|---|---|
| 17:25 | On-Pi probe: x = 2.0 for 0.57 s | — |
| 17:26 | On-Pi probe: x = 2.0 for 2.51 s; no pose or `go_home` | User observed stepping, no clear translation |
| Later | Phone path: two commands, x = 1.2, 229 ms apart | — |
| 18:53 | `go_home` called for the first time | — |

The gait in effect and any body motion were never measured.

## Executed simulator replay of the physical probes

Script and raw data: `runs/2026-11-15-physical-replica-diagnostic/`. A private
guest copy sets only the controller pose and gait to values extracted at runtime
from the acquired vendor files. The diff is recorded per run. Measurements are
from read-only Gazebo `ModelStates`, in the start body frame, 1.5 s after the
halt. Each value is one run unless stated.

| Replayed sequence | Command | Net forward after Stop |
|---|---|---:|
| Boot state: `LieDown` + Fast (most likely physical state) | x = 2, 0.6 s | -1.77 / -1.72 cm (2 runs) |
| Boot state: `LieDown` + Fast | x = 2, 2.5 s (the observed probe) | **-3.67 cm** |
| Counterfactual: `Stand` + Fast | x = 2, 0.6 s / 2.5 s | -1.95 / **-3.21 cm** |
| Official `puppy_demo.py`: pose and Trot gait | x = 5, 0.8 s (vendor hold) | **+1.26 cm** (held +3.13) |
| Official `puppy_demo.py` | x = 5, 3 s | **+8.59 cm** (yaw -7.9°) |
| Earlier: vendor joystick path, autogait | 5 / 10 / 15 cm/s | +9.6 / +22.7 / +25.3 cm |

A first `LieDown` 2.5 s attempt closed its connection mid-case under host load
average ≈ 31. The repeat completed and is the value in the table; the failed
attempt is retained.

**Interpretation.** In the simulator, the pose was not decisive: both stances
fail at 2 cm/s with Fast. The speed and gait operating point was decisive. The
simulator agrees qualitatively with the physical observation of no forward
progress. A 2–4 cm backward shuffle can plausibly look like stepping in place,
but the physical distance was never measured.

This replay does **not** validate the simulator's contact or actuator physics.
It does not prove the physical cause either. Battery, calibration and floor
remain possible contributors.

## Plan for the next hardware session

The robot stands on the floor with at least 1 m clear in front and behind. A
phone films from above with a tape measure in frame. Each step is recorded
with `rosbag record` of the velocity, pose and gait topics.

| Step | Action | Pass | If it fails |
|---|---|---|---|
| 0. Preflight, read-only (about 2 min) | Battery ≥ 7 V; `puppy_control` alive; `rostopic info` on the velocity topics; read servo 1's offset | Healthy | Fix the reported item; charge or restart |
| 1. Vendor baseline (about 3 min) | Press joystick START (`go_home`), then hold forward at the default 15 cm/s for 2 s. Or run the unmodified `rosrun puppy_control puppy_demo.py` | Forward translation of 10 cm or more, measured | **Hardware or calibration problem.** Use the vendor `PuppyPi.py` offset tool. App work stops here |
| 2. Vendor-identical app (about 3 min) | App profile that calls `go_home` once and publishes `/velocity/autogait` at ±5..15 cm/s and ±20 deg/s, with no per-request pose | Same direction as step 1; distance within ±30% of step 1 | Diff the step-1 and step-2 rosbags message by message |
| 3. Simulator validation (optional, about 15 min) | Repeat a fixed command set 3 times on the robot and in Gazebo | Pre-agreed tolerances | Calibrate the simulator only with an approved, held-out procedure |

Step 2 requires an approved physical-relay revision. Required changes:

- add the `/velocity/autogait` topic and a one-time `go_home`;
- raise the caps to the vendor joystick values;
- remove the 1 s burst rule (keep the 0.3 s deadman and an independent Stop);
- drop the per-request pose.

These change the approved commissioning limits, so they are **not implemented**
pending explicit user agreement. A message-level equivalence test against the
original joystick node can be written before the hardware session.
