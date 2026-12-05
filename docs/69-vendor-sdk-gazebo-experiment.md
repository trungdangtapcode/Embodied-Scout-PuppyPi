# Original vendor SDK on x86 host: approved QEMU experiment

**Later selected-profile revision:** the user approved
[original Slow / original launch alignment](70-vendor-simulation-alignment.md).
Its [actual deployment](research/2026-11-13-vendor-alignment/report.md) supersedes
the initial Fast selection documented here, while preserving the failed Fast
evidence. Bounded higher-cap direction improves; the 20% full gesture and general
control quality remain FAIL. No native x64 or physical equivalence is claimed.

Date: 2026-11-13. Native x86 recompilation: **NOT DELIVERED**; source or an
authenticated compatible native build has not been found in inspected materials.
The user explicitly approved trying the unchanged ARM SDK through QEMU as an
experimental Gazebo backend. This updates the requested execution environment;
it does not authorize a replacement gait or establish physical locomotion.

**Directional correction:** the recorded public Forward trial is **FAIL**:
3.368 cm backward and 6.397 degrees right yaw under a positive Forward request
with zero yaw. The previous magnitude-only movement assertion does not qualify
correct direction. Read the [audit](research/2026-11-13-original-sdk/report.md#directional-audit-forward-is-fail).
The SDK execution/parity/fault subsets below do not establish locomotion quality.

**Executed subset:** the [actual report](research/2026-11-13-original-sdk/report.md)
records original SDK/QEMU -> vendor joint conversion -> actual Gazebo -> app.
The final protocol 3 public browser run measured 3.369 cm displacement, zero ACK
and an unarmed end state without a backend fault. Conversion parity and expired-
command rejection passed. An isolated protocol 3 worker-exit run kept camera
monitoring alive while locking motion, without KDL substitution. Explicit idle
Stop called the actual SDK again, and four rapid arm/move/release/Stop cycles passed.
Earlier protocol 2 pause/unpause evidence remains historical. Actual phone/physical quality
and native x86 recompilation remain unqualified.

## Reproducible entry points

The real device's private SDK/source backup must exist at the paths configured in
`VendorSdkSettings` in `teach_and_find/config.py`. Setup downloads the pinned CPU
runtime and wheels, not the proprietary SDK. Missing or mismatching SDK/source
fails explicitly.

The hosted Compose, Fleet and native Gazebo acceptance launchers run a shared
SDK preflight before building the UI or runtime. It checks the pinned SDK,
driver, both board files and QEMU executable, and checks that the installed
Python dependency directory exists. The failure includes the path and the
recovery action. Guest startup still validates the runtime and imported
implementation.

```bash
make vendor-sdk-setup
uv run --locked --extra dev --extra app python scripts/vendor_sdk_runtime.py preflight
make gazebo-setup
make vendor-sdk-probe
make phone-gazebo-vendor-sdk
```

For local access without a new tunnel use `make gazebo-vendor-sdk`. Optional
`GAZEBO_ARGS` can select explicit ports/data directory. Stop the foreground
session with Ctrl+C; the manager removes only its own Gazebo/SDK containers.
Do not start a duplicate while the managed phone session is already using its
ports/store. The old `make gazebo` profile remains an explicitly different KDL
comparison path; it does not select this experimental SDK backend automatically.

## Reuse and initial evidence

The actual backed-up `HiwonderPuppy.so` has SHA-256
`00d6c7b31d7e9e1dd688f945d0f550b80a71479382afff384fa2f6c5cac4ff12`.
Original `puppy.py` supplies stance and joint conversion. Its eight controller
topics/order match the existing vendor Gazebo configuration. Original constant
selection and joint math are loaded from the acquired source; no KDL gait or
independently rewritten kinematics may execute in this backend.

Actual QEMU probes loaded this binary and generated finite foot/joint trajectories
for 0, 1.2, 2 and 5 cm/s. The Stand/Fast source profile produced horizontal foot
excursions at 1.2 and 2 cm/s; this does not support an unconditional software
deadband explanation for the prior physical failure. The separate original demo
profile emitted servo-bound warnings. Those outputs remain unqualified; they
must not be hidden or treated as a safe physical configuration.

The binary reports compilation for Python 3.7 while this experiment runs Python
3.8.20, matching the Pi's interpreter family but not its exact patch/dependency
versions. NumPy is 1.23.5 here, versus previously inspected 1.17.4 on the Pi.
Compatibility, controller output execution, Gazebo dynamics and physical results
are separate gates. Raw initial probes are in
`runs/2026-11-13-vendor-sdk-port/` and `runs/vendor-sdk/`.

## Selected experimental architecture

An isolated ARM Python/QEMU process executes the unchanged SDK with a virtual
servo-output recorder, the original Stand/Fast constants and original joint
conversion. It does not initialize a real board, serial device or IMU; the
captured physical profile also selected SDK `imu=None`. Gazebo retains its
original model, joint controllers, physics, contacts and camera renderer.

The two processes communicate through one private Unix socket in the owned
session directory. Protocol 3 requires the explicit halt-generation field and
rejects older workers. There is one synchronous request in flight; no replay FIFO.
Admitted command identity is retained and coalesced only before SDK consumption.
The original velocity callback must receive actual admitted commands, rather
than inventing extra velocity updates at the physics-loop rate. Stop invalidates
pending intent; SDK socket loss or independent 300 ms heartbeat expiry halts
the virtual controller. No held motion is resumed after failure/reconnect.

SDK target snapshots carry identity, actual source hashes and monotonic read
time. They are target snapshots, not measured joints. Gazebo joint feedback and
ModelStates remain separate. Old targets cannot be stamped as new measurements.
Explicit Stop schedules another original zero callback even while already idle.
Command/authority capture is atomic; stale completion cleanup must not erase a
newer explicit Arm's pending intent. SDK failure locks motion while retaining
actual camera monitoring and the original fault; no automatic worker recovery.
The original SDK uses wall-clock execution; sim/wall progress and request service
time must be measured and bounded. Unsupported timing fails explicitly.

Only the explicit `hiwonder_sdk_qemu_v1` selection may start this backend. Required
source/hash/runtime/socket failures fail that selection; KDL remains an independent
comparison choice. The new backend must not create KDL solvers. Initial joint
positions may use the actual original SDK's stationary target to avoid a different
startup posture; no runtime body teleporting or contact/model alteration is allowed.

## Acceptance

Before promotion: compare original/adapted conversion on identical coordinate
records; run original SDK standalone and through the bridge; verify commanded
joint targets, real Gazebo feedback, Arm/movement/Stop and camera/app evidence.
Remove/fail the SDK worker and confirm no replacement backend runs. Preserve
timeouts, ABI warnings, limit violations and failed runs. No host GPU, paid API
or physical robot is needed or authorized by this experiment. Physical stepping
in place remains FAIL until later measured on the real kit.

## 2026-11-16 original board-policy target path

Fresh worker startup now requires the acquired board source in addition to the
SDK and driver. Actual SDK virtual servo writes execute the original
`PWMServoControl.setPulse`; SDK PWMServoParams decode the accepted latched
setpoints before the original Gazebo knee conversion. Out-of-global-range
rejection retains the previous setpoint, while per-servo threshold clipping
changes it. Neither is approximated by a guessed joint-angle clamp.

Unchanged writes may be omitted by the SDK. Preserve individual source times;
this stream is not an atomic eight-servo gait frame or measured physical joint
feedback. Startup requires all targets and active output has an 80 ms age bound;
RPC deadlines remain 50 ms. Source/policy mismatches fail explicitly. The older
unfiltered original conversion remains a labeled diagnostic, not the selected
board-policy output. Physical offsets/dynamics and locomotion remain unverified.
The already-running older app is not updated by these source changes.
