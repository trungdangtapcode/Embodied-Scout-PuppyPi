# Actual Gazebo model, dynamics and app execution

Date: 2026-11-03 JST. **Local browser-to-Gazebo directional subset: PASS. Public
Cloudflare control acceptance: FAIL on stale displayed evidence. Physical phone,
Pi/robot, autonomous navigation and AI on this imagery: unverified.** The broader
capability-integrity incident remains OPEN.

**Image-source clarification:** the original vendor GUI capture below uses an
empty pre-integration world; it is not the world/viewpoint shown in the app capture.
The [same-session source proof](source-proof.md) now shows the actual Gazebo GUI
with the robot and both boxes beside the app camera image, verifies matching-stamp
ROS → app JPEG bytes and the browser-painted frame, and records the native producer.

## What actually ran

The acquired official ROS 1 VM supplied the unchanged `puppy_description` model,
meshes, transmissions and eight effort-controller configurations. Original ROS 2
RViz and original ROS 1 Gazebo launch were exercised before integration.

![Original vendor ROS 2 description in actual RViz](original-vendor-rviz.png)

![Original vendor ROS 1 Gazebo launch, before the project camera/gait integration](original-vendor-gazebo.png)

The separate integrated profile executes Gazebo Classic 11/ROS Noetic in an owned
Docker container, with software RGB rendering. Project Python computes a declared
classical stance/swing policy; a thin C++ wrapper invokes original Orocos KDL
weighted position IK/FK over the actual URDF chains. Joint targets go to the
original effort controllers. The body pose is never assigned to match a command.
An evaluator separately queries simulator pose; it never supplies that pose to
control, localization or perception. The room, objects and virtual camera mount
are authored simulation inputs, not inferred room understanding or physical
calibration. No Hiwonder gait SDK, RL, GPU or paid API ran here.

The [integration guide](../../34-hiwonder-simulation-integration.md) identifies
source revisions, actual entry points, the custom policy and replaceable boundary.
The complete unchanged vendor package and hashes are retained in
`robot_runtime/vendor/`; acquisition checkouts remain under ignored `.upstream/`.

## Component execution and source comparison

- Original KDL 1.4.0 `chainiksolverpos_lma_demo.cpp` ran its full million-trial
  example: 999,989 successes and 11 failures, retained verbatim. This is not a
  perfect-IK claim or PuppyPi gait evaluation. Its legacy named counters do not
  enumerate every actual failure code. The adapter rejects negative solver codes,
  FK residual above 1 µm and actual URDF joint-limit violations.
- Four original PuppyPi two-joint URDF chains, each with four nearby targets,
  executed native IK/FK; all 16 recorded development targets meet the 1 µm gate.
  An unreachable `[10,10,10]` target returns native failure, not alternate IK.
- Original `gazebo_plugins/test/camera/camera.world` executed unchanged. A paired
  copy attaches the original camera plugin and the project timestamp wrapper to
  the same sensor buffer: seven matched RGB frames have identical SHA256 hashes.
  The wrapper calls original `GazeboRosCamera::Load/OnNewFrame`; it preserves
  original simulation header stamps/pixels and adds wall time at the render
  callback. No Python/OpenCV renderer is used in this profile.
- A real isolated-container probe fails explicitly for a missing native library,
  unavailable `hiwonder_sdk` and unknown backend. No substitute is selected.

Component logs, original source hashes, build commands and failures are retained
under `runs/hiwonder-simulation-2026-11-02/`. The original KDL source is pinned at
`eaa92da4bbc2f6156d1f1a895c76ac16fd832a20`; Gazebo ROS source at
`cd9cc952402375be5f274f39b29399c4087aa839`. Installed binary package versions and
source/adapter identity are distinct evidence, not inferred from an import.

The [selected installed versions](runtime-versions.json) are read from the actual
retained image with `dpkg-query`; the full package list remains in run artifacts.

## Executed local app acceptance

Actual session: `runs/gazebo/20261103-012655-8ce380d4/`; browser artifacts:
`browser-1793636908113/`. Runtime image:
`sha256:134ce533eeda0a1f969959cf6d37f642f1b1ff78b7d196affb9956a83d97531b`.
The source/profile manifest is frozen before the probe. Numeric directional,
posture, timing and disarm gates were recorded before the final run; these are
**development acceptance thresholds**, not held-out physical quality.

The real supported path was:

`Chromium UI → WebSocket → host ControlGate/Gazebo adapter → separate TCP command
socket → ROS bridge authority → classical gait → original KDL → eight Gazebo
effort controllers → actual contact dynamics → original RGB camera → separate
image socket → HTTP JPEG → decoded browser image`.

![Actual landscape console before movement; genuine Gazebo RGB](phone-before.png)

![Actual landscape console after the four directional inputs and Stop](phone-after.png)

![Actual desktop console in the final-source smoke run, framed from the top](desktop.png)

The [earlier scrolled desktop capture](desktop-scroll-capture.png) is preserved;
its sticky chrome appeared at the capture scroll offset. The correctly framed
replacement is a new browser capture, not a retouched/reassembled screenshot.

| Input phase | Measured response | Meaning |
| --- | --- | --- |
| Forward, about 8 s | +0.156 m along initial body forward | Actual joint-driven translation; command was +0.0216 m/s |
| Reverse, about 8 s | −0.207 m along initial body forward | Direction correct; response is not exact commanded speed |
| Turn left, about 8 s | +0.714 rad yaw | Actual dynamics, with about 6 cm backward translation |
| Turn right, about 8 s | −0.797 rad yaw | Actual dynamics, with about 7 cm backward translation |
| Released, 2 s | About 0.8 mm net body-forward displacement | Posture settles; zero intent is not instantaneous physical stopping |
| Stop, 2 s | Disarmed; about 1.2 mm net body-forward displacement | Measured simulation result only |
| Pause/resume and reload | Remain disarmed; explicit Arm works again | No automatic authority resurrection |

![Actual evaluator-only trajectory and heading](measured-motion.png)

The probe records 986 status samples over 66.282 seconds. Maximum observed control
step is 30 ms, below the unchanged 80 ms gate. Maximum absolute roll/pitch in the
observer is 0.0955 rad. Source age P95 **at host status** is 0.366 s. This age is
not painted-frame FPS, command-to-image latency or a physical-phone network
measurement. Pending camera work stays bounded; unpaired replacements are counted.
A separate 20-second monitoring phase preserves readiness without backend faults.

All 11 recorded development gates pass; see [machine-readable evaluation](evaluation.json).
Turning drift and forward/reverse asymmetry remain. This does not qualify exact
velocity tracking, arbitrary terrain, obstacle avoidance or physical walking.

## Preserved failures and repairs

1. Original ROS 2 RViz launch required undeclared `nav2_common`; the genuine
   dependency was installed. No fake display replaced the vendor launch.
2. Rootless Xvfb wrapper startup and ROS paused-time initialization initially
   hung. Explicit Xvfb ownership and `disable_rostime=True` avoid those startup
   paths; gait dt still comes from measured simulation stamps. Watchdogs use wall
   time and do not stop when the simulator clock pauses.
3. First app integration with a 4-CPU quota hit
   `LOCOMOTION_FAILED: INVALID_OR_MISSED_CONTROL_PERIOD`. The 80 ms safety gate was
   retained. Subsequent 8-CPU development runs pass it; this is not a hardware
   minimum or a guarantee under arbitrary load.
4. Pre-ACK camera status could revoke a just-started Arm epoch. An explicit pending
   state now prevents that race; post-ACK mismatching epochs still revoke.
5. The first browser helper used off-viewport coordinates and produced zero
   commands/zero pose change. That run is not motion evidence. The corrected probe
   requires a nonzero accepted command before each hold; the landscape layout and
   synthetic browser regression keep every direction button and Stop in view.
6. An idle command socket caused Arm to fail after Stop. Each explicit Arm now
   opens a fresh connection. The relay tracks the latest accepted command owner;
   late close of an older connection cannot halt a newer session. Invalid/expired
   epochs remain rejected. Client count, idle I/O and thread retention are bounded.
7. Adding a browser case exhausted the disposable test server's shared loopback
   pairing budget. Only successful fixture pairing is reset between independent
   cases; production rate limits and invalid-attempt limiting remain intact.

Historical development gait runs and tuned yaw gains are retained. The chosen
stride gain 4 is explicitly development tuning, not a learned controller or an
unchanged Stanford method. No failed run is overwritten or relabeled as passing.

## Public tunnel result: not qualified

`make phone-gazebo` starts the same runtime plus an owned temporary Cloudflare
HTTPS/WSS tunnel. A real public URL and remote browser connection were exercised
in `runs/gazebo/20261103-013215-36217e86/`, browser
`browser-1793637191657/`. Initial input produced real motion, but during the
subsequent sequence the host rejected **“A fresh, timestamped displayed frame is
required.”** and disarmed. The next Reverse input was unavailable. This full
public control experiment is **FAIL**, even though container startup, TLS access,
RGB delivery and safe rejection ran.

The host's current camera remained fresh while the browser-supplied displayed
frame had become too old. This is a delivery-age/freshness failure, not proof of
identity-model error or an unbounded inference queue; no AI was enabled. Do not
inherit the old kinematic tunnel's FPS/latency or the successful local result.
The 1 s displayed-evidence gate was not relaxed. Follow-up work must instrument
capture→HTTP transfer→decode/paint→returning command age, preserve late samples,
and evaluate a researched transport/deadline revision before claiming stable
Internet teleoperation. Browser emulation still does not establish a physical
phone measurement.

## Reproduce and verify

```bash
make app-setup
make app-build
make gazebo-setup
make gazebo
# In another terminal, use the printed session directory:
node scripts/experiments/gazebo/browser.mjs runs/gazebo/SESSION
# Optional real public tunnel run is experimental; its acceptance currently FAILS:
make phone-gazebo
```

The browser helper's optional third argument selects the actual public URL.
It saves independent timestamped outputs, actual page errors, phases and
simulator truth exclusively for evaluation. To regenerate the motion figure:

```bash
.venv-dev/bin/python scripts/experiments/gazebo/report.py \
  runs/gazebo/20261103-012655-8ce380d4/browser-1793636908113 \
  docs/research/2026-11-03-gazebo-app
```

Default verification passes 162 Python tests and 11 Chromium tests on the
disposable synthetic server. Frontend/typecheck build and Python package build
pass; native Docker targets actually compile. `make check` validates source,
document links, commit convention and whitespace. No optional GPU or physical
robot test was run.

A final host-adapter guard also rejects unsupported height commands rather than
silently ignoring them; its halt/error behavior is regression-tested. It was
added after the main dynamic runs, whose manifests retain their actual hashes.
A separate final-source smoke in `runs/gazebo/20261103-015257-d8d1fb6b/` then
executes Arm, a neutral-height forward UI command, actual +0.0250 m world-x
displacement and Stop without backend fault. Its source/command/pose records and
new desktop capture are independent evidence; it does not repeat or extend the
earlier quality evaluation or repair the public-tunnel failure.

## Cleanup scope

All task-owned simulation containers, host simulation apps and the temporary
Gazebo tunnel are stopped after probes. Source/materials, selected figures,
original failure logs, hashes and small extracted source are retained. Downloaded
multi-gigabyte VM/archive caches and named probe images are disposable after
source verification. The single prepared runtime image is retained for fast
subsequent starts. See the cleanup record in the handoff; no global Docker,
volume or unrelated-service prune is authorized or used.
