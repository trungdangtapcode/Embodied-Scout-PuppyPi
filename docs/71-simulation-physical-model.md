# Simulation physical model: published-spec corrections (separate module)

Date: 2026-11-15. The user requested that the simulator be changed to match
reality, with the improvements researched, tabulated separately and isolated in
their own module. The module is `robot_runtime/puppypi_sim/physical_model/`:

- `__init__.py` holds the logic;
- `puppypi_published_specs_v1.json` holds the parameters and their sources.

Vendor files are never edited. The scene generator applies the selected profile
to the URDF it generates from the unchanged vendor xacro. The applied record is
written to `physical-model.json` in each session.

Profile selection:

- `--physical-model puppypi_published_specs_v1` is the default.
- `vendor_cad_v1` keeps the vendor model unchanged, for comparison.
- Unknown names fail. Missing meshes fail instead of keeping placeholder masses.

The app Source panel shows the active physical model.

## Finding: the vendor dynamics parameters are CAD placeholders

| Vendor value | Evidence | Real robot (published) |
|---|---|---|
| Link masses = CAD mesh volume × **1000 kg/m³** | Body mesh 65.55 cm³ gives 0.06556 kg; thigh 10.16 cm³ gives 0.01015 kg; camera 2.55 cm³ gives 0.00256 kg. All match the URDF exactly (mesh volumes computed from the vendor STL files) | Material is aluminium alloy, about 2700 kg/m³ |
| Total mass 0.287 kg; four feet at 0.0391 kg each (54% of the total) with ~1e-12 inertia | Generated URDF | Product weight **720 g** |
| Joint velocity limit **2 rad/s** | `motor_vec=2` in `puppy.urdf.xacro` | HPS-0618SG: **0.06 s/60° at 8.4 V**, about 17.5 rad/s |
| Joint effort limit 0.5 N·m | `motor_torque=0.5` | 6 kg·cm at 8.4 V (0.588 N·m), about 0.52 N·m at 7.4 V |
| No joint damping | URDF | Servo motor speed–torque line implies damping |

The official ROS1 simulation course uses Gazebo to display joint states coming
from a physical robot. These inertial values were therefore never used as a
dynamics model by the manufacturer.

## Improvement table (`puppypi_published_specs_v1`)

| # | Parameter | Vendor | Corrected | Source / derivation | Evidence | Confidence |
|---|---|---|---|---|---|---|
| 1 | Total mass | 0.287 kg | **0.720 kg** | PuppyPi spec "Product Weight: 720g" (retailer listings of the Hiwonder spec) | Published | Medium (spec, not weighed) |
| 2 | Thigh link mass (each) | 0.0102 kg | **0.0274 kg** | Vendor mesh volume 10.16 cm³ × 2700 kg/m³ (aluminium) | Published material × vendor CAD | Low–medium (non-aluminium parts not separated) |
| 3 | Shin link mass (each) | 0.0055 kg | **0.0147 kg** | 5.45 cm³ × 2700 kg/m³ | Same | Low–medium |
| 4 | Foot tip mass (each) | 0.0391 kg | **0.002 kg** | Vendor value is a placeholder with ~1e-12 inertia | Assumption | Low |
| 5 | Body mass | 0.0656 kg | **0.541 kg** (remainder) | 720 g minus legs, feet and camera. Plausibility check: 8 × 14.5 g servos + about 105 g 2S battery + Raspberry Pi + board + frame | Derived | Medium |
| 6 | Link inertias | CAD at 1000 kg/m³ | Scaled by each link's mass ratio | Uniform-density assumption; real body mass is concentrated, not uniform | Derived | Low |
| 7 | Joint effort limit | 0.5 N·m | **0.518 N·m** | 6 kg·cm at 8.4 V, scaled linearly to the 7.4 V nominal battery | Published servo spec | Medium |
| 8 | Joint velocity limit | 2 rad/s | **15.38 rad/s** | 0.06 s/60° at 8.4 V, scaled to 7.4 V | Published servo spec | Medium |
| 9 | Joint damping | 0 | **0.0337 N·m·s/rad** | Stall torque ÷ no-load speed (linear DC-motor model) | Derived | Low–medium |
| — | Controller PID (p=3, i=d=0) | unchanged | unchanged | Real servo internal gain is unpublished | — | Open |
| — | Foot friction μ=0.4 | unchanged | unchanged | Floor and foot material unmeasured | — | Open |
| — | Geometry, kinematics, SDK, launch | unchanged | unchanged | Vendor material | — | — |

Sources:

- [probots PuppyPi listing](https://probots.co.in/hiwonder-puppypi-ros-ai-quadruped-robot-dog-with-raspberry-pi-4-4gb-standard-kit.html):
  720 g, 8× HPS-0618SG, 7.4 V 2200 mAh.
- [Hiwonder HPS-0618SG](https://www.hiwonder.com/products/hps-0618sg) and
  [ServoDatabase](https://servodatabase.com/servos/hiwonder): 6 kg·cm and
  0.06 s/60° at 8.4 V, 14.5 g. Retail descriptions also state 8 kg·cm; the
  6 kg·cm table value is used. These servo values come from web-search excerpts
  of the listed pages; direct page fetches were rate-limited (HTTP 429) on
  2026-11-15 and should be re-confirmed.
- [OpenELAB Hiwonder 2S 2200 mAh pack](https://openelab.io/products/hiwonder-7-4v-2200mah-10c):
  about 105 g (web-search excerpt; used only as a plausibility check).

## Executed comparison (supported code path, joystick-autogait, 2 runs each)

Raw data: `runs/2026-11-15-physical-model-eval/`. The path is the original ARM
SDK `VelocityAutogaitFun` → vendor launch → Gazebo, with no adapter patches. Net
travel is read 1.5 s after Stop from `ModelStates`.

| Case (nominal) | `vendor_cad_v1` | `puppypi_published_specs_v1` | Closer to nominal |
|---|---|---|---|
| Forward 15 cm/s, 2 s (+30 cm) | +30.6, +27.3; yaw up to -5.2° | +25.7, +26.4; yaw 1.8° | Mixed: vendor closer on distance, v1 on heading |
| Back 15 cm/s, 2 s (-30) | -35.9, -30.6 | -30.8, -28.8 | v1 |
| Forward 5 cm/s, 3 s (+15) | +9.3, +9.2; yaw up to -5° | +12.1, +12.7; yaw ≤ 1.1° | v1 |
| Back 5 cm/s, 3 s (-15) | -18.5, -20.7 | -17.6, -17.5 | v1 |
| In-place left 20 deg/s, 3 s (+60°) | +84.3°, +80.8° | +72.8°, +72.6° | v1 |
| In-place right (-60°) | -89.5°, -84.4° | -76.2°, -73.8° | v1 |
| Backward drift during in-place turns (0) | -3.8..-6.2 cm | -5.0..-7.8 cm | Neither; unresolved |
| Arc forward 15 + left 20 (≈ +37 fwd / +21 left / +60°) | +27 / +23..25 / +75..78° | +29 / +8..9 / +42..44° | Mixed: vendor closer on lateral, v1 under-turns |
| Arc forward 15 + right 20 | +26 / -23..-25 / -73..-76° | +27..28 / -10..-11 / -42..-46° | Mixed |
| Arc forward 5 + left 20 (≈ +12 / +7 / +60°) | +5..6 / +7..8 / +77..78° | +6..8 / -1..+2 / +58..67° | Mixed: v1 on yaw, vendor on lateral |

Interpretation:

- **Straight motion and in-place yaw.** The published-spec model removes most of
  the vendor model's forward/backward asymmetry and straight-line heading drift.
  It also reduces in-place yaw overshoot from 35–49% to 21–27%.
- **Arcs.** Under-turn and lateral error get worse in fast arcs.
- **Turn drift.** The backward drift during in-place turns persists. Its cause is
  still unidentified; contact and friction are untested.
- **Overall.** Neither model is validated. These are simulator-to-nominal
  comparisons, not simulator-to-robot comparisons. Nominal values are kinematic
  expectations; the vendor gait itself may not achieve them on the real robot.

## Remaining work for a reality-matched model (needs the robot)

1. Weigh the robot and, if possible, one leg; replace rows 1–5.
2. Measure foot friction: tilt a board until the standing robot slides
   (μ = tan θ); replace the μ assumption.
3. Run the fixed command set from the physical first-walk plan on the robot and
   in both models. Accept a model only within pre-agreed tolerances, and keep
   held-out runs separate from any parameter fitting.
4. Estimate the servo P gain from a step response on video if the arcs remain
   mismatched.
