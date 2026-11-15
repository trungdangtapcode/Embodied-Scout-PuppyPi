# Vendor joystick speed envelope: diagnosis of the low-cap and turn failures

Date: 2026-11-13. **Diagnostic only; nothing deployed or changed in supported code.**
It investigates the FAIL cases in the
[vendor-alignment report](../2026-11-13-vendor-alignment/report.md): the 20% gesture
ends behind its start, and pure-yaw requests drift backward. The live phone session
was not commanded, restarted or modified.

**Specific reasons, in brief:**

1. **Speed below the vendor envelope.** The app's 20% cap requests 0.72 cm/s.
   The official joystick never goes below **5 cm/s**. At 0.72 cm/s, every
   original callback tested failed to move forward usefully. A likely explanation
   is that the stride is too short compared with foot slip, but slip was not
   measured.
2. **Vendor stance shift on Stop.** Original `VelocityFun` shifts all feet
   -0.8 cm while moving forward and restores them on Stop. In the app runs, the
   post-release loss was 0.1..0.9 cm, which is consistent with this shift. With
   only +0.31 cm of progress, the net result is -0.57 cm.
3. **Turn drift.** For pure yaw, the vendor code applies the "backward" +0.8 cm
   stance. The remaining 1..7 cm of backward drift is **not yet explained**.

<!-- pagebreak -->

## Source finding: the app commands far below the vendor's manual envelope

The original manual-control node backed up from the robot
(`.upstream/puppypi-kit-ros1-20261112/src/puppy_control/scripts/remote_control_joystick.py`)
publishes to `/puppy_control/velocity/autogait` (`VelocityAutogaitFun`). It
starts at `VelocityX = 15` cm/s and clamps adjustment to **5..25 cm/s**. Turns
use **±20 deg/s** (`np.radians(20)`). The vendor demos in
`hiwonder-puppypi-ros1` mostly use x = 5, 8 or 10 cm/s and yaw = 5..20 deg/s.
`Cmd_velFun` maps any `/cmd_vel` motion to 16 cm/s or 25 deg/s.

The project manual profile is `manual_speed_cm_s = 3.6` (100%), so the app's
20..60% caps request 0.72..2.16 cm/s. Turning at 60% requests 0.126 rad/s
(7.2 deg/s). The physical commissioning limit was 2 cm/s / 0.1 rad/s, and
phone actions published ±1.2 cm/s
([document 65](../../65-physical-pi-control.md)). Every failed forward case,
in simulation and on the physical robot, used speeds **below the vendor
joystick minimum of 5 cm/s**. This source comparison is evidence. It does not
prove that the physical stepping-in-place failure has the same cause.

Original `VelocityFun` also shifts stance X by -0.8 cm for x > 0 and by +0.8 cm
otherwise, including pure yaw with x = 0. On zero, it restores nominal stance
after `move_stop`. This is unchanged vendor behavior on both the robot and this
simulation.

## Executed diagnostic

`runs/2026-11-13-vendor-joystick-diagnostic/joystick_envelope_diagnostic.py`
starts an isolated original ARM SDK (QEMU) and adapted vendor-launch Gazebo pair.
These run on separate ports from the live session. The SDK binary, vendor source,
model, PID and contact parameters are unchanged. Private adapter copies patch only:

- the selected original callback name;
- the guest envelope check, raised from 6 to 25 cm/s for this diagnostic.

The exact diff is in each run's `diagnostic.patch`. For `VelocityAutogaitFun`,
the module-level `GaitConfig` dict is seeded from the original constants. This
matches the vendor default `GaitConfig = GaitConfigFast.copy()`.

Each case uses a fresh arm, holds the 25 Hz drive command for the stated time,
then halts. "Net" is measured 1.5 s after the halt, in the start body frame,
from read-only Gazebo `ModelStates` diagnostics. Each value is a single run
unless two runs are listed. These results are not quality-qualified.

<!-- pagebreak -->

![Net forward travel after Stop, both original callbacks](forward-envelope.png)

### Forward / backward, net after Stop (cm; nominal = speed × hold)

| Request | Nominal | Deployed `VelocityFun` + Slow | Vendor joystick path: `VelocityAutogaitFun` + Fast default |
|---|---:|---:|---:|
| +0.72 cm/s, 5 s (app 20%) | +3.6 | **-0.34** (held +1.09) | **-3.21 / -2.79** (two runs) |
| +5 cm/s, 3 s | +15 | +12.78 | +9.59 |
| -5 cm/s, 3 s | -15 | -15.68 | -18.20 |
| +10 cm/s, 3 s | +30 | +19.39 | +22.68 (yaw -11.5°) |
| -10 cm/s, 3 s | -30 | -26.98 (repeat; first attempt had an SDK timeout) | -33.59 |
| +15 cm/s, 2 s | +30 | +10.81 (yaw +11.8°) | +25.26 |
| -15 cm/s, 2 s | -30 | -12.76 (yaw +29.2°) | -31.66 |

<!-- pagebreak -->

![Pure-yaw turns: achieved yaw and unintended body drift](turn-envelope.png)

### Pure yaw, net after Stop

| Request (3 s) | Nominal yaw | `VelocityFun` + Slow: yaw / forward drift | Autogait: yaw / forward drift |
|---|---:|---:|---:|
| +20 deg/s | +60° | +33.8° / -4.56 cm | +84.9° / -4.72 cm |
| -20 deg/s | -60° | -84.0° / -1.06 cm | -74.8° / -5.13 cm |
| +7.2 deg/s (app 60%) | +21.6° | +8.6° / -3.17 cm | +21.2° / -7.08 cm |
| -7.2 deg/s (app 60%) | -21.6° | -15.0° / -3.95 cm | -23.2° / -7.54 cm |

<!-- pagebreak -->

## Interpretation and limits

1. **Low-cap failure.** At 0.72 cm/s, all three original callbacks fail to make
   useful forward progress. Two of them end behind their start:
   - `VelocityFun` Slow: -0.57 cm in the app run and -0.34 cm here;
   - `VelocityAutogaitFun`: -3.2 and -2.8 cm;
   - `VelocityMoveFun`: only +0.27 cm in its earlier run.

   This speed is below the vendor's own manual minimum. The repeated evidence
   identifies the app speed range as the dominant factor, not a single stance-code
   defect.
2. **Within the vendor minimum.** At 5..10 cm/s, both callbacks moved in the
   requested direction, and Stop did not reverse the motion. Distance scale error
   is roughly -35..+21%.
3. **Slow at 15 cm/s.** The Slow gait fails at 15 cm/s, with short travel and
   large yaw. Slow is therefore not suitable for the full joystick range.
4. **Turn drift.** Both callbacks still translate 1..7.5 cm backward during pure
   yaw. Yaw magnitude errors are large and asymmetric. The vendor +0.8 cm stance
   shift explains at most about 0.8 cm of this drift. The rest is unexplained,
   and turning remains **FAIL**. No physical comparison exists yet.
5. **Infrastructure fault.** One `ORIGINAL_SDK_FAILED: timed out` occurred under
   host load (load average ≈ 25). An earlier autogait connection also closed.
   Fail-closed handling worked, and repeats succeeded. This is a separate
   robustness issue, not a motion result.

Sample sizes are one or two runs per case. No speed/distance accuracy gate,
actual-phone gate or physical gate is established. Original vendor-alignment
FAIL entries stay open until an approved revision passes its own evidence.

## Proposed method revisions (require explicit user agreement)

- **A. Keep deployed `VelocityFun` + Slow and move the app speed range into the
  vendor envelope.** Use, for example, 5..10 cm/s instead of 0.72..3.6. This
  changes slider minimum/maximum semantics and physical-trial risk.
- **B. Mirror the official joystick.** Use `VelocityAutogaitFun`, the vendor
  default Fast config, 5..25 cm/s with a default of 15, and ±20 deg/s. This is
  the closest manufacturer manual-control path. It shows more yaw drift at
  10 cm/s and larger turn drift.

Either option needs its own acceptance runs, including repeats, the app path and
the 30-gesture lifecycle, before any status change. Physical use additionally
needs adequate clearance: the reported desk had about 15 cm front/back.
