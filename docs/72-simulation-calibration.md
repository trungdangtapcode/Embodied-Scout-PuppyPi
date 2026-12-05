# Source-bound simulation alignment and offline calibration

Date: 2026-11-16. Continuation of Claude session
`6e6b1583-8af0-42ee-ade8-03fe35700f85` and the user's approved A + B:
SDK-based geometry, original servo limits, backed-up camera calibration, and
preparation for physical measurement with disjoint fitting/validation data.

**This does not establish physical locomotion or a calibrated digital twin.**
Geometry fitting failed its diagnostic gate and is not applied. Physical footage,
measurements and physical parameter fitting are unavailable/unrun. See the
[execution report](research/2026-11-16-claude-continuation/report.md).

## Requirements, implementation and gates

| Requirement | Executed mechanism | Entry point | Evidence / remaining gate |
|---|---|---|---|
| Preserve manufacturer controller | Same acquired ARM SDK, original `VelocityAutogaitFun`, original boot Fast constants, QEMU | `start_guest` / `make gazebo-vendor-sdk` | Actual CPU/Gazebo trials; no native x64 port or full hardware ROS workflow |
| Apply original board pulse handling | Actual SDK pulse output → acquired `PWMServoControl.setPulse` → virtual board state → decode with SDK PWMServoParams → acquired `puppy.py` polynomial | `vendor_servo_policy.py`, `vendor_sdk_guest.py` | Original threshold clipping exercised; hardware firmware/offsets/servo dynamics unverified |
| Match geometry to SDK | Bounded four-parameter SciPy fit, original KDL FK, 323 SDK poses split before fitting | `probe_sdk_geometry.py`; retained diagnostic scripts in the run | **FAIL** max held-out delta error 4.77 mm > 2.5 mm; unchanged vendor geometry retained pending method decision |
| Use backed-up camera K/D | Gazebo native ideal intrinsics with overscan → original OpenCV inverse Brown remap | `camera_model.py`, `scene.py`, `ros_node.py` | Actual 912×684 render → 640×480 RGB; physical calibration validity/mount unknown |
| Measure external video | Original OpenCV tag36h11 detector + IPPE square candidates, explicit ambiguity/reprojection filters | `calibrate_simulation.py measure` | Rendered video software test only; physical video unrun |
| Fit/validate physical model | Original SciPy bounded least_squares calling genuine isolated SDK/Gazebo trials | `calibrate_simulation.py fit`, `run_calibration_gazebo.py` | Runner exercised; physical fit and parameter identifiability **UNVERIFIED** |

The source-level fresh-start default was changed to joystick autogait in the
approved Claude work. The old live app is a separate November 13 Slow session
and was not restarted, controlled or migrated during this continuation. Building
an image does not update an already running container.

## Pulse path and disclosure

The unfinished Claude implementation inferred a pulse map from asynchronous
samples and only clipped values. This revision instead consumes the actual
SDK's virtual `setServoPulse` outputs and executes the acquired board method.
Its exact source hash is required. Thresholds are parsed from the two pinned
board files rather than copied into another algorithm.

- The original board rejects pulses outside 500–2500 µs, retaining the prior
  accepted setpoint. Within that range it clips to the configured servo threshold.
- SDK `PWMServoParams` supplies IDs, signs, center and µs/radian. Nonzero neutral
  angles are not supported by this profile and fail explicitly.
- The SDK can omit unchanged servo writes. Per-servo values are latched with
  their original update times; they are not an atomic eight-servo gait frame.
- The virtual board stamps the target and advances its pulse sequence at the
  actual accepted-write callback. Rejections advance the rejection counter.
- Startup requires all eight targets. Active output has an 80 ms deadline,
  including a bounded initial grace period. A new repeated command cannot
  indefinitely extend that grace. RPC/target/lease deadlines are not relaxed.
- The original knee polynomial runs on the accepted pulse-derived angles. The
  unfiltered original IK/conversion remains a separately labeled diagnostic,
  including `verify_conversion`; its parity is not parity of board-clipped targets.
- Deviation offsets compensate physical assembly and are not blindly applied to
  ideal Gazebo joints. Servo internal response, backlash and firmware remain absent.

Worker metadata binds the board hash and policy identity. A guest without the
required policy cannot qualify the new backend or spawn targets. API snapshots
separate read time from original per-servo source times. No physical joint
feedback is claimed.

### Observe the original servo packet boundary

Run the acquired joystick SDK with its existing virtual actuation sink.
Read actual accepted eight-servo pulses and durations during Forward
and after Stop. Pass the accepted values through the original Pi
`Board.pwm_servo_set_position` and `buf_write` methods using an isolated
pseudo-terminal for serial I/O. Archive the input records, wire bytes,
source hashes and decoded durations. Check header, payload, checksum,
servo and pulse correspond to the vendor encoder output.

Compare the wire record with the Gazebo bridge's ROS command topic and
the original effort controller. The byte capture can establish which
requested duration reaches the serial boundary. It cannot establish
the STM32 firmware's interpolation, PWM response or motor movement.
Do not copy a timing law from another board or use a fitted profile
as the manufacturer implementation.
[Hiwonder PuppyPi materials](https://docs.hiwonder.com/projects/PuppyPi/en/latest/docs/resources_download.html)

The isolated run `runs/servo-wire-boundary-Yr10TVux/` exercised the
acquired ARM SDK at the hosted 16 cm/s setting, its acquired pulse
policy, and the backed-up Pi board encoder. PySerial wrote 24 intact
packets to an isolated pseudo-terminal. All eight latched Forward
requests carried 0 ms. The snapshots immediately after zero and
120 ms later each contained both 0 and 100 ms requests. These are
retained write values, with no measurement of servo progress. The
actual packet bytes, decoded values, execution script and exact
source hashes are in the run artifacts. The Gazebo bridge publishes
only position angles to the eight ROS `Float64` command topics.
The acquired ROS 1/ROS 2 model configurations select an effort
position controller for each joint. The missing mapping is how
the physical actuator chain honors the timed command. Changing
Gazebo gains or interpolating those requests would require a
separate validated simulation profile.

## Camera profile

`pi_backup_brown_v1` bundles the exact backed-up `head_camera.yaml` and its SHA-256.
It uses raw K/D, not the rectified projection matrix P. Raw output is 640×480.
The ideal Gazebo canvas is 912×684 so inverse barrel mapping can sample every
output ray without artificial black borders. Native Gazebo lens intrinsics
set its projection; OpenCV performs the Brown mapping with a fixed iteration
budget. Version 4 and 5 API spellings call the same original operation.

`authored_ideal_v1` is an explicitly named diagnostic profile; it is never chosen
when calibration loading fails. Unknown profiles or changed calibration fail.
The original authored mount is retained and labeled. Calibration from a backup
is configuration evidence, not proof that this camera remains calibrated today.

## Prepare an external observation session

```bash
make calibration-setup
make gazebo-setup
cp configs/calibration/observer-plan-template.json runs/my-observer-plan.json
```

Use a fixed external camera on a tripod, with electronic stabilization disabled,
a ruler in view and a measured printed tag on the robot. The **observer camera
needs its own calibration at the recorded resolution**. Do not use the robot's
`head_camera.yaml` for a different phone camera. Check scale against a ruler.

Replace the template's unverified `body_from_tag_provenance` and transform with
a recorded measurement. The transform maps tag coordinates into the robot body
frame (+X forward, +Y left, +Z up). An identity matrix is not inferred from a tag.
The untouched template is rejected. Record floor, battery, mounting, source
SDK/driver/profile hashes and controller ownership separately.

Before recording, declare trial IDs, fit/validation splits and start/release/
settled video timestamps. Keep repeated runs of every condition in both sets,
with no shared frames. Suggested conditions for a sufficiently large clear floor:
original official demo/joystick first, then signed straight motion, turns and
arcs. Retain the old 2 cm/s stepping-in-place case as a counterexample; do not
use simulator success to skip the physical manufacturer baseline. The old desk
clearance of 15 cm does not authorize this larger physical trial matrix.

```bash
make calibration-measure CALIBRATION_ARGS='--video runs/observer.mp4 --camera runs/observer-camera.yaml --plan runs/my-observer-plan.json --output runs/measurements.json'
```

The tool uses decoder-reported video times, not a hardware-synchronized clock.
Missing tags, ambiguous planar solutions, excessive reprojection error and missing
phase anchors are recorded/rejected; no extrapolated positions are substituted.
The full held and settled motion is kept in the initial body frame. Measurement
filters are authored engineering gates, not a certified uncertainty model.

**Command-evidence limitation:** the current tool checks video geometry and the
provided trial schedule. It does not record/validate the physical ROS command
stream, callback execution, camera/ROS clock alignment or actuator ACK. Preserve
those logs independently. Matching a schedule in a JSON plan cannot establish
that the physical SDK executed it. This remains an acceptance gap before a
physical-fidelity or calibrated-controller claim.

## Experimental fit and independent comparison

```bash
make calibration-fit CALIBRATION_ARGS='--measurements runs/measurements.json --spec configs/calibration/fit-spec-v1.json --output-dir runs/fit-01 --max-runs 30'
```

The simulator runner starts invocation-owned containers and an isolated loopback
port, requires current source/image hashes, and runs actual original SDK/Gazebo.
It never connects to the Pi or the existing app. The candidate changes only
foot friction, joint P gain and joint damping. Its search ranges and normalized
residual scales are authored experimental configuration, not measured values or
an approved physical acceptance threshold. Neither vendor files nor live defaults
are rewritten. A parameter candidate is not a published calibration.

The optimizer uses only fit trials. Validation runs happen after selection and
are never included in the fit residuals. Retain raw predictions, source manifests,
runner hash, request/response hashes, numerical Jacobian diagnostics and failures.
A numerical rank is not evidence that physical parameters are identifiable.
There are strict candidate/run/time bounds; exhaustion or simulator failure aborts.
Termination requests cleanup before hard kill. No movement command is retried.

For an already paired prediction record, specify tolerances **before evaluation**:

```bash
UV_PROJECT_ENVIRONMENT=.venv-dev uv run --locked --extra dev --extra calibration python scripts/calibrate_simulation.py compare --measurements runs/measurements.json --predictions runs/predictions.json --output runs/comparison.json --distance-tolerance-m 0.02 --yaw-tolerance-rad 0.174533
```

Those example tolerances are user-selectable diagnostic scales, not silently
approved physical pass criteria. Body-video fitting cannot independently identify
servo stiffness, contact, mass and mounting errors. No physical fit has run.

## Resource and environment boundaries

One simulator evaluation runs at a time: SDK 2 CPUs/768 MiB, Gazebo 8 CPUs/4 GiB,
software rendering, no GPU. At most eight bounded trials per request, a bounded
idle experiment, explicit optimizer run cap and per-run deadline. Native source
and camera metadata are retained on failure. Owned trial containers are removed;
shared containers, vendor backups, recordings and evidence are preserved.

`calibration` is an optional SciPy 1.15.3 extra. Its lock constrains NumPy to
2.4.6 in the host development environment; the emulated SDK retains its independent
NumPy 1.23.5 environment. An existing `.venv/` is not used or modified.
