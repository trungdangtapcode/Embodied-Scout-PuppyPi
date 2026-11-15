# Original Hiwonder SDK on the x86 host and in Gazebo

Date: 2026-11-13. **User-approved QEMU experiment executed. Native x86 port not
delivered. Physical locomotion remains FAIL / unverified after the correction.**

**Post-export directional correction:** the recorded Forward trial moved backward
3.368 cm relative to the initial camera-forward axis and yawed right 6.397 degrees,
despite a positive forward request and zero requested yaw. Forward control is
**FAIL**. The earlier 3.369 cm result is displacement magnitude only, not correct
forward travel. Original SDK execution/parity does not qualify locomotion.

The [PDF edition](report.pdf) contains this report, a rendered architecture
diagram, actual app figures and reproduction commands.

The request began as a native x64 port. No matching SDK source or native x64 build
was found in the inspected device backup, acquired official repositories or
recorded code searches. The user explicitly approved the alternative of executing
the original ARM binary through QEMU as an experimental Gazebo backend. This
report does not rename emulation as native recompilation.

## Actual implementation

The unchanged ARM64 `HiwonderPuppy.so` came from the actual device backup. Its
SHA-256 is `00d6c7b31d7e9e1dd688f945d0f550b80a71479382afff384fa2f6c5cac4ff12`.
The acquired original `puppy.py` SHA-256 is
`eb706f48115e51be034ada9a29fe77e6b46b506d8dacf0eaed39f5890cd7950d`.
Both are checked before execution and mounted read-only, rather than copied into
the public repository or independently rewritten.

The actual path is:

```text
App Arm / Drive / Stop
  -> existing host and simulation authority
  -> actual admitted command identity
  -> private Unix socket, protocol 3, bounded synchronous request
  -> ARM Python / QEMU
  -> original VelocityFun callback and unchanged HiwonderPuppy SDK
  -> original SDK coordinate / joint-angle conversion from PUPPY.pub
  -> original eight Gazebo joint controllers
  -> Gazebo physics, ModelStates diagnostics and rendered camera
```

The source slices retain the original stance math, velocity decisions and knee
conversion. ROS publishing/debug logging and actual board/serial/IMU I/O are
adapter boundaries. Servo outputs go to an explicitly virtual recorder; they do
not control hardware. The profile selects the original `Stand` / `GaitConfigFast`
constants, `dof='8'` and `imu=None`. The full original ROS node and complete
`puppy_demo.py` program were **not** run as part of this integration.

The [runtime lock](../../../configs/vendor-sdk-runtime.lock.json) pins QEMU,
the ARM Python image and dependency wheels. [QEMU Linux user emulation](https://www.qemu.org/docs/master/user/main.html)
provides CPU/syscall compatibility; it does not produce a native x86 extension.
Project guest/helper source snapshots and hashes are retained per run. The
required SDK cannot silently select the separate KDL controller.

## Execution architecture

![Executed SDK/QEMU simulation path and the separate physical validation gate](architecture.svg)

This is an authored architecture diagram of the executed integration, not a
measurement or a photograph. The original ARM SDK runs inside an isolated CPU
container; the host app stays in its Python environment, and ROS/Gazebo runs in
the separate simulation container. The browser/APK displays the host-served
console. Model workers, paid APIs and the powered-off physical robot are outside
this experiment. A shared SDK does not establish complete simulation-to-hardware
equivalence: the virtual actuator, feedback and environment differ.

## Results and their limits

| Gate | Actual result |
|---|---|
| Native x86 recompilation | Not delivered; matching source/build unavailable in inspected materials. |
| Original SDK load/execution on x86 host | ARM binary loaded through QEMU and generated finite foot/joint outputs. |
| Direct standalone source profiles | Original demo and Stand/Fast constants exercised at 0, 1.2, 2 and 5 cm/s; virtual I/O only. |
| Repeated original velocity callback | 0.04 s and 0.232 s command periods produced horizontal foot trajectories on tested nonzero inputs. No unconditional low-speed deadband explanation established. |
| Original/adapted conversion parity | 74 identical coordinate records, 592 joint values: exact equality, maximum absolute error 0. Protocol 3 rerun passed. |
| Expired command before SDK execution | Rejected; actual callback count remained zero in the dedicated negative probe. |
| Private app / actual Gazebo movement | Prepared subsets measured 2.43 / 2.13 cm; protocol 3 measured 3.157 cm. |
| Final public-tunnel browser run | Protocol 3 measured 3.369 cm planar displacement; zero ACK, unarmed end state, no backend fault. Actual phone untested. |
| SDK worker paused during motion | Protocol 2 isolated run latched `ORIGINAL_SDK_FAILED: timed out`; target count stayed 2431 before/after unpause, no rearm or KDL substitution. |
| SDK process exits during motion | Protocol 3 latched Broken pipe; target count stayed 8772. Camera frame IDs continued advancing; monitoring remained alive, Arm disabled. |
| Repeated idle Stop and quick lifecycle | Two idle Stops advanced real SDK zero count 0 -> 1 -> 2. Four rapid arm/move/release/Stop cycles ended unarmed, no backend fault. |
| KDL execution in selected SDK bridge | Process-map inspection found no loaded `libpuppypi_kdl.so`; SDK selection does not create its solvers. |
| Real robot translation | Not tested here. The last user-observed hardware result remains stepping in place. |

The final public run included a 15-second monitoring interval before Arm and
received 261 status messages. Its recorded maximum SDK RPC service interval was
44.01 ms, target-**read** age P95 27.03 ms, and sim/wall progress ratio 0.9947.
Those target snapshots are neither physical joint feedback nor SDK generation
timestamps. They must not be reported as phone latency or a model inference rate.

![Actual public app with SDK/QEMU disclosure](app-900.png)

![Raw requested velocity, Gazebo displacement and SDK callback count](execution-signals.png)

[Actual app recording, trimmed from the public browser run](app-demo.mp4).
The video is simulated camera/control evidence; its motion does not establish
physical traction or successful travel on the real robot.

## Fidelity and quality gates still open

- The binary warns that it was compiled for Python 3.7. This runtime uses Python
  3.8.20 and NumPy 1.23.5; the captured Pi used Python 3.8.10 and NumPy 1.17.4.
  The warning is retained. Tested execution is not general ABI/numeric qualification.
- The original demo's 8 cm foot-lift profile emitted servo-bound warnings in the
  virtual-output experiment. The Stand/Fast profile used by Gazebo is separate;
  no physical safety or stability certificate follows from either sample.
- The existing Gazebo consumer runs at a configured 50 Hz; the original driver's
  joint-publication loop is configured at 100 Hz. SDK internal execution remains
  unchanged, but this is not a qualification of identical complete-loop timing.
  Wall/sim progress is experimentally gated to 0.75–1.25, with explicit failures.
- The earlier physical project relay published pose on each nonzero request;
  this experiment selects Stand/Fast once and uses the original velocity callback.
  It establishes shared SDK execution, not complete physical-adapter input parity.
- Calibration/deviation and real servo, power and contact behavior are not
  reproduced by virtual joint actuation. The URDF and contacts were not retuned
  to make the SDK appear successful. Only startup joint positions use the actual
  original stationary SDK target; no runtime body pose is assigned to commands.
- Five-minute continuous movement, broad direction/speed evaluation, long phone
  operation, full original ROS example parity and measured physical travel are
  not established by these short subsets. The original critical incident stays open.

## Resources, provenance and preserved failures

Configured limits: SDK container 2 CPUs / 768 MiB, Gazebo container 8 CPUs / 4 GiB,
software rendering and no GPU device requests. One resource snapshot observed
SDK 67.21 MiB and 92.17% CPU, Gazebo 602.4 MiB and 400.55% CPU. These are single
observations, not peak requirements or proof about earlier failures.

Raw source acquisition, pinned packages, failed imports, ABI warnings and first
demo warnings are under ignored `runs/2026-11-13-vendor-sdk-port/`. Original code
search/source comparison records remain there and in
`runs/2026-11-13-physical-audit/`. A third-party repository was inspected but its
candidate binary was incomplete and was **not** used. The actual kit SDK is the
only selected locomotion library.

The first packaged guest run failed to save output because a host UID was
incorrectly applied inside rootless Docker. Its run/log is preserved at
`runs/vendor-sdk/20261112-173901-2095b3a2/`. Container identity handling was
corrected and actual standalone probes rerun. Repeated setup now verifies
installed wheel bytes rather than truncating libraries that active workers may
have mapped. A fresh dependency tree is prepared before atomic installation.

Relevant raw results: `controller-output.json`, `paired-worker-result.json`,
`sdk-gazebo-result.json`, `sdk-public-result.json`, `sdk-fault-result-protocol2.json`,
`sdk-bridge-process-maps.json`, `public-summary.json`, resource snapshots and videos
under that ignored run directory. Final negative/lifecycle results also include
`sdk-process-exit-result-protocol3.json` and `sdk-stop-lifecycle-result.json`.
The current actual SDK/Gazebo run is
`runs/gazebo/20261113-031645-ca539fc1/`; its source snapshots and immutable image
identity are separate from earlier experimental runs.

Protocol 3 added explicit zero delivery for idle Stop, accurate zero-callback
counting and atomic staging of authority/intent. Expired output cleanup discards
the old result without deleting a newer explicit Arm's intent. The earlier
protocol 2 public run remains in `sdk-public-result-protocol2.json`. Required SDK
process failure now retains actual camera monitoring and fault visibility rather
than shutting down the whole app; the SDK is still mandatory for motion.

Software checks passed: 294 Python tests, eight scheduler tests, 77 browser tests,
frontend/package builds, lint and documentation checks. These software checks do
not execute the proprietary SDK; the separately recorded actual QEMU/Gazebo runs
provide that bounded execution evidence. No paid API or real robot was used.

## Reproduction and evidence index

The private SDK/device source backup is required. Setup verifies the configured
SDK and driver hashes; it does not download or publicly redistribute the
proprietary binary. See the [approved profile](../../69-vendor-sdk-gazebo-experiment.md)
and [runtime lock](../../../configs/vendor-sdk-runtime.lock.json).

```bash
make vendor-sdk-setup
make gazebo-setup
make vendor-sdk-probe
make phone-gazebo-vendor-sdk GAZEBO_ARGS='--data-dir data/gazebo-registration'
```

Run the last command only after stopping an existing managed session that owns
the same ports/store. For local access, use `make gazebo-vendor-sdk` with the
same data-directory argument. Ctrl+C stops the managed session and removes its
owned containers. The older `make gazebo` selects a different KDL profile and
cannot reproduce this SDK result. No APK update was required for this host-side
experimental backend.

| Evidence | Retained artifact under `runs/2026-11-13-vendor-sdk-port/` |
|---|---|
| Original/adapted joint conversion and expired-command rejection | `paired-worker-result.json` |
| Final public-browser motion and timing summary | `public-summary-protocol3.json`, `sdk-public-result.json` |
| Idle Stop and rapid authority lifecycle | `sdk-stop-lifecycle-result.json` |
| Required SDK exit, frozen targets and continuing camera | `sdk-process-exit-result-protocol3.json` |
| Paused SDK timeout, historical protocol 2 | `sdk-fault-result-protocol2.json` |
| Software verification | `release-checks.log`, `browser-regressions.log`, `final-review-check.log` |

These are retained local workspace artifacts, not publicly bundled source or
fresh measurements from the PDF export. The export uses recorded evidence and
does not send movement commands, restart the app or access the physical robot.

## Directional audit: Forward is FAIL

The user noticed apparent rightward stepping in the video. A read-only audit of
the preserved public-run poses and the actual expanded URDF establishes:

| Quantity | Recorded result |
|---|---|
| Requested command while held | Forward +2.16 cm/s; yaw 0 rad/s |
| World displacement, before to after | X -3.36857 cm; Y -0.07173 cm |
| Projection on initial camera-forward axis | -3.36812 cm: backward |
| Projection on initial camera-right axis | +0.09028 cm |
| Model yaw change | -6.39691 degrees: clockwise / right |
| Correct Forward acceptance | FAIL |

The virtual camera faces approximately positive model X. This follows the actual
`base_joint -> dummy_joint -> camera_joint -> sensor pose` chain: dummy yaw 1.57
rad, camera roll 0.034254 rad, sensor yaw -pi/2. The projections above include
the initial model yaw. They describe net displacement over the recorded interval,
not an instantaneous velocity or a clean commanded-travel distance.

The previous browser harness used `hypot(dx, dy) > 0.3 cm` as its movement gate.
That proves displacement only and incorrectly permits backward travel to pass a
Forward workflow. Its historical `pass: true` is preserved, but cannot qualify
directional control. The PDF before this correction is retained locally as
`before-direction-audit-report.pdf`; raw outputs and video are unchanged.

This audit does not establish whether the direction error originates in the
SDK-to-model joint conventions, actuator/controller behavior, or another
integration discrepancy. Exact agreement of converted joint numbers proves that
limited conversion comparison, not correct physical or simulated travel. No
velocity sign, model geometry or controller algorithm was changed during this
read-only audit. The app was not restarted and no movement command was sent.

The calculation and actual URDF are retained as `direction-audit.json` and
`direction-audit-robot.urdf` under the same ignored experiment directory.
