# Claude continuation: source-bound simulation and calibration evidence

Date: 2026-11-16. CPU only. No Pi connection, physical actuation, GPU, paid API,
phone retry, tunnel restart or live-app migration in this work.

[PDF with figures](report.pdf) · [machine-readable evidence](evidence.json) ·
[operating contract and commands](../../72-simulation-calibration.md).

Follow-up, 2026-11-17: the [conversion/saturation study](../2026-11-17-sdk-geometry/report.md)
diagnoses this retained geometry failure and proposes a separate experiment.
It does not apply the failed fit, close the full gate or establish physical
locomotion. This November 16 execution record remains historical evidence.

## Result and acceptance dimensions

**Physical locomotion remains unverified/FAIL from the prior stepping-in-place
incident. Geometry correction is FAIL and is not applied.** Source-bound pulse
and camera code executed in isolated genuine SDK/Gazebo trials. Physical
measurement/parameter-fitting tools are prepared, but no physical fit ran.

| Dimension | Result | What it establishes |
|---|---|---|
| Source acquisition / original method | Executed | Same acquired ARM SDK + original callback/conversion; original board setPulse, original KDL/OpenCV/SciPy calls |
| Software SDK → board-policy → Gazebo → RGB | Executed subset | Short trials, seven retained longer-run outcomes, separate final guarded run; not a phone/app control acceptance |
| Geometry delta-fit | **FAIL** | Held-out maximum 4.77 mm > predeclared 2.5 mm; no fitted geometry deployed |
| Timing | Limited evidence | Final guarded run max RPC 47.49 ms vs 50 ms; earlier actual deadline failures retained |
| Physical parameter calibration | **UNRUN / UNVERIFIED** | No real external-camera recording, physical trajectories or held-out physical fit |
| Current phone UX / tunnel latency | **UNRUN** | No inference from local relay measurements to phone performance |

## Continuation and recovery provenance

The actual local Claude transcript was read from session
`6e6b1583-8af0-42ee-ade8-03fe35700f85`. Its user instruction was to do A + B
and commit beforehand for recovery. Claude had already created:

- `3ef8f0b`: original vendor SDK and Pi relay;
- `ab98942`: original joystick autogait profile;
- `477096c`: published-spec physical-model overlay;
- `86d5307`: associated research/audits.

The five unfinished modified files were additionally copied, with a binary Git
patch, to `runs/2026-11-16-claude-continuation/baseline/`. No Claude changes or
ignored root `image*.png` files were discarded. The old November 13 Slow live
containers/app were left intact. Code defaults and already-running processes
are different evidence states.

## Sources actually acquired, inspected and executed

Local receipts: `runs/2026-11-16-claude-continuation/materials/sources.json`.

| Component | Source / revision | Actual reuse |
|---|---|---|
| ARM SDK | Pi backup; SHA-256 `00d6c7b31d7e9e1dd688f945d0f550b80a71479382afff384fa2f6c5cac4ff12` | Unchanged `.so` under pinned QEMU/Python 3.8, NumPy 1.23.5; virtual servo callback |
| Original driver | Pi backup `puppy.py`; `eb706f48115e51be034ada9a29fe77e6b46b506d8dacf0eaed39f5890cd7950d` | Original stance, callback, constants and polynomial; source AST extraction replaces I/O only |
| Board policy | `pwm_servo_control.py`; `c810be865a1e18793f0f0ec5189b6992ce28d59d373341a135f6995b2fd3e74a` | Execute exact original `setPulse`; no rewritten clamp substitute |
| Threshold configuration | `servo_controller.py`; `88fed926be902d6716017984bbf8028f0fa5a05fa6b889038c5ca76e352714c9` | Read actual default/per-servo thresholds after hash verification |
| Camera calibration | Backed-up `head_camera.yaml`; `15a235ddf27dadc5f740597c7f55a28cf52d1097cbc6ad90bcad05ad2d283412` | Raw K/D, exact source bundled and checked; physical validity unknown |
| [Orocos KDL](https://github.com/orocos/orocos_kinematics_dynamics) | `.upstream/orocos-kinematics-dynamics`, v1.4.0 `eaa92da4bbc2f6156d1f1a895c76ac16fd832a20`; LGPL | Original native `ChainFkSolverPos_recursive`; installed 1.4.0-7ubuntu1 |
| [SciPy](https://github.com/scipy/scipy/tree/v1.15.3) | `.upstream/scipy-calibration-1.15.3`, `e29dcb65a2040f04819b426a04b60d44a8f69c04`; BSD | Original least_squares; installed Python source hash equals checkout; original Rosenbrock docstring example ran successfully |
| [OpenCV 5](https://github.com/opencv/opencv/tree/5.0.0) | `.upstream/opencv-calibration-5.0.0`, `40738fb16ceddb5fb3fea747585f7ce6abb0605b`; Apache-2.0 | Host remapping tests and tag36h11/IPPE video software pipeline |
| [OpenCV 4.2](https://github.com/opencv/opencv/tree/4.2.0) | `.upstream/opencv-calibration-4.2.0`, `bda89a6469aa79ecd8713967916bd754bff1d931`; BSD | Original inverse distortion + remap in the actual ROS/Gazebo container, installed 4.2.0+dfsg-5 |
| [Gazebo Classic](https://github.com/gazebosim/gazebo-classic/tree/gazebo11_11.15.1) | `.upstream/gazebo-calibration-11.15.1`, `b22c6e15e52299865b31093b8feebc9ca19e26e8`; Apache-2.0 | Original ODE/renderer and native lens intrinsics; installed 11.15.1-1~focal |

The SDK backup's redistribution license is not established; its binary is not
committed. Framework license files remain in the source checkouts. Primary
[Gazebo distortion documentation](https://classic.gazebosim.org/tutorials?tut=camera_distortion)
and [SciPy method documentation](https://docs.scipy.org/doc/scipy-1.15.3/reference/generated/scipy.optimize.least_squares.html)
were fetched locally. Fetching the OpenCV documentation page returned HTTP 403;
actual version-matched source, local API documentation and execution were used.
No claim is made that the blocked HTML fetch succeeded.

## Pulse-policy investigation and corrected path

Claude's unfinished code inferred a linear map from asynchronous samples. The
SDK inspection instead exposed its own `PWMServoParams`: 1500 µs neutral,
636.619772 µs/rad, original ID/sign arrays. Direct original SDK calls confirmed
that pulse writes can be suppressed when unchanged. The original board rejects
out-of-global-range pulses before threshold clipping.

An initial diagnostic design incorrectly required a complete ordered batch of
eight writes. Actual movement disproved it: the SDK can update only changed
servos. That experiment failed explicitly and was retained. The supported code
now models the board's latched per-servo targets, preserves individual update
times, and does not invent an atomic gait-frame identity.

Actual path:

1. The unchanged SDK's virtual actuator callback receives the original raw pulse.
2. The acquired `PWMServoControl.setPulse` executes against a virtual board sink.
3. Accepted pulses persist; original rejection retains the prior accepted target.
4. Actual SDK parameters decode accepted pulses into servo-space angles.
5. The original `puppy.py` knee conversion executes on those angles.
6. The original Gazebo controllers drive the vendor geometry through physics.

The older unfiltered diagnostic remains separate. A source-compatible polynomial
is not a validated linkage model. Removing an unused repeated IK computation
from the pulse-derived snapshot path reduced work, but the trials do not isolate
it as the sole cause of any latency improvement.

`board-smoke*`, `board-qualification*` and their logs retain startup failures,
the incorrect batching counterexample and actual 50 ms timeouts. Their failed
status is not overwritten by subsequent successful subsets. After the final
revision, an active SDK output-age guard is enforced at 80 ms and the separate
two-case run exited 0. Stopped targets can legitimately remain latched; their
old source times are preserved rather than represented as new servo measurements.

## Geometry: measured improvement, failed gate

The diagnostic uses 323 actual SDK static IK/conversion samples: X from −4 to
+4 cm, Z from −5 to −14 cm, Y zero. The checkerboard-parity fit/validation split
was fixed before optimization. Original KDL evaluates foot collision-center
displacements in the body frame relative to neutral; absolute frame/mount parity
is not assumed.

Four shared parameters were allowed: upper/lower link-origin Y/Z scale within
0.9–1.1, and two joint-origin roll offsets within ±0.15 rad. This is a disclosed
project calibration experiment using original solvers, not manufacturer source
or a new research-paper reproduction. Predeclared diagnostic gates: RMS ≤1 mm,
maximum ≤2.5 mm. PID, contact, SDK and gait were not tuned in this experiment.

| Held-out metric | Vendor geometry | Diagnostic fitted geometry | Gate |
|---|---:|---:|---:|
| RMS displacement error | 1.398 mm | 0.856 mm | ≤1 mm |
| Maximum displacement error | 5.994 mm | **4.774 mm** | **≤2.5 mm: FAIL** |

The fit is **not applied** to the supported scene. A method decision is pending;
no threshold was weakened. Physical geometry remains unknown.

The earlier November 15 headline of 28–53% more horizontal travel was based on
small-X gait envelopes with X/Z coupling. The present wider-grid displacement
experiment does not justify turning that headline into a general link-length
error or a correction factor. Likewise, 834–862 µs/rad referred to a regression
against converted knee angles, not the SDK's raw servo-space coefficient.
Earlier assertions of actual servo stiffness/deadband were not measurements.

![Geometry gates and actual idle age](geometry-and-idle.png)

## Camera execution

Actual native ideal rendering is 912×684, with K shifted for overscan. Original
OpenCV inverse Brown mapping produces 640×480 output using the exact backed-up
raw K/D. Independent forward `projectPoints` checks inverse-map direction at
held-out pixels; a white-image coverage test detects artificial border holes.
Unknown profiles and checksum changes fail rather than choosing an ideal camera.

The actual Gazebo RGB sequence below was decoded and inspected. This is an
authored diagnostic room rendered by Gazebo, followed by the explicitly disclosed
OpenCV sensor transform; it is not a physical photograph or an app screenshot.
The camera mount, exposure/noise and current physical calibration remain unverified.

![Actual rendered and remapped sequence](camera-sequence.png)

## Actual motion and timing observations

The first successful short case requested 5 cm/s for 2 s. Measured held progress
was +7.94 cm; after Stop and settling it was +7.69 cm. Largest recorded SDK RPC
was 23.20 ms. This is a simulation observation, not confirmation of 10 cm travel
or physical locomotion.

A later run retained 30 s idle observations followed by seven cases:

| Case | Net forward after Stop | Net left | Net yaw |
|---|---:|---:|---:|
| Forward 5 cm/s, 2 s | +7.98 cm | +0.10 cm | +0.30° |
| Backward 5 cm/s, 2 s | −12.38 cm | −0.22 cm | −1.61° |
| Forward 15 cm/s, 2 s | +26.01 cm | +1.16 cm | +2.77° |
| Forward 25 cm/s, 2 s | +48.81 cm | +0.62 cm | +1.19° |
| Backward 25 cm/s, 2 s | −48.64 cm | −0.32 cm | +0.81° |
| Left 20°/s, 1.5 s | −3.20 cm | +1.29 cm | +28.06° |
| Right 20°/s, 1.5 s | −3.41 cm | −2.24 cm | −33.16° |

That run's largest recorded RPC was 46.32 ms. Threshold clipping was actually
counted (final per-servo counts: 2→21, 4→27, 6→27, 8→21). Turning drift remains
unresolved. These are observations of the selected simulator, not accuracy
against a physical target. Nominal velocity × duration is only a reference.

The outer tool returned **143** despite a complete `response.json`, all seven
outcomes and `owned_containers_absent: true`. Its cause is unknown; this is not
reported as a clean process-exit pass.

A **separate final guarded run** subsequently exited **0** after 5 s idle and two
cases. Forward 5 cm/s settled at +6.57 cm; 25 cm/s at +42.70 cm. Largest recorded
RPC was **47.49 ms**, with unchanged 50 ms deadline and no backend fault in those
records. The variation is retained; no cherry-picked nominal-distance claim is
made. This is limited timing margin and not a sustained-load certificate.

Idle monitoring: 145 relay observations, paired native-image sequence rate about
7.61 Hz; metadata source-age P50 73.3 ms, P95 180.2 ms, maximum 199.8 ms. The
observer fetched at roughly 5 Hz. **Neither quantity is phone streaming FPS or
phone end-to-end latency**: JPEG delivery, network/tunnel, browser decode and
paint were not measured in this run.

![Actual Gazebo motion compared with nominal reference](gazebo-motion.png)

## Measurement/fitting preparation and remaining limits

Implemented: external-video original OpenCV tag detection, candidate IPPE pose
filtering, source hashes, explicit mounting transform/provenance, phase anchors,
held/settled relative motion and failure records. An actual rendered-video
software fixture exercised detection and pose through the project adapter.
Its result retains `synthetic_software_fixture` provenance; the fitter refuses
that provenance as physical data.

Implemented: disjoint fit/validation orchestration with original SciPy,
bounded candidate/time budgets, genuine isolated SDK/Gazebo runner, per-candidate
source/request/output receipts, numerical Jacobian diagnostics, explicit
experimental parameter overlay and cleanup. No fitted candidate updates live
defaults. The original SciPy example ran, with installed source hash equal to
the acquired checkout; the separate SDK/KDL diagnostic exercised its actual fit.

**Not established:** physical video measurement, actual physical command-stream/
SDK-execution equivalence, clock alignment, parameter identifiability, a completed
physical optimizer run or held-out physical quality. Current video tools compare
the provided schedule and do not collect physical ROS logs/ACK themselves. The
measurement filters and search ranges are custom experimental configuration.
A final `fit.json` would still not establish those missing links by itself.

## Verification, artifacts and cleanup

Default tests exercise the original source policy, rejection without hidden
clamping, checksum failure, contact blocks with duplicate Gazebo references,
inverse camera mapping/coverage, original OpenCV rendered-video measurement,
missing anchors/splits and prediction identity mismatch. They are software
fixtures, not physical evidence.

`make check`, `make test`, `make build`: executed successfully (318 tests at the
recorded full run); final verification receipts are under the run directory.
The warning is an existing Starlette/httpx deprecation, not a motion result.
The Source panel now discloses the pulse policy and camera transform from actual
metadata, with unknown/legacy metadata shown as unavailable. Browser checks use
a disposable synthetic fixture and do not qualify phone hardware or motion.
The isolated frontend build passed. The latest bundle was selected explicitly
with `PUPPYPI_BROWSER_STATIC_DIR` for `make app-test`: **79 browser tests passed**,
including known/unknown simulation-source metadata. Desktop and landscape-phone
Source-panel screenshots were inspected; they carry an explicit synthetic-UI
fixture label and are not physical screenshots. Existing preview PNGs were
backed up before this latest-bundle regression run. No APK was rebuilt or old
live app migrated.

Commands, cloned-source receipts, exact inputs/outputs, failed probes, generated
URDF/launch patches, profile/image identities and cleanup records remain under:
`runs/2026-11-16-claude-continuation/`. Only summaries/figures are committed.
Every trial container was removed. The two original November 13 live containers,
backups, recordings, ignored root screenshots and buildable runtime image remain.
No global Docker prune was used.
