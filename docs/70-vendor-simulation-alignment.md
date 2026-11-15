# Vendor simulation alignment: original launch and explicit SDK Slow profile

Date: 2026-11-13. The user approved implementing the original Slow-profile
revision and requested the closest available manufacturer implementation.
This is the execution contract before implementation; run evidence is separate.

**Execution update:** the [actual report](research/2026-11-13-vendor-alignment/report.md)
records deployed original Slow / adapted vendor-launch execution. Selected-source,
bounded app and failure subsets pass, including a +2.227 cm signed public-browser
60% gesture. Complete control quality remains **FAIL**: the 20% gesture ends
backward after Stop, and turning drifts. This update does not weaken those gates.

## Official workflow and remaining environment boundary

Hiwonder provides a Gazebo ROS 1 workflow, an original `puppy_description` package
and an original eight-controller publication path in `puppy.py`. The acquired
[official guide](https://docs.hiwonder.com/projects/PuppyPi/en/latest/docs/6.ROS1_Simulation_Course.html)
uses the physical Pi to execute `puppy_control`, enables
`/puppy_control/joint_state_controller_pub_topic`, launches the VM Gazebo package
and runs `puppy_demo.py` on the robot. That is not a released native x64 SDK.

The user already approved the original ARM SDK through QEMU while the robot is
powered off. Preserve that explicit environment substitution. Execute original
stance, `VelocityFun`, `go_home` and joint conversion components from the pinned
source, with virtual servo I/O. Do not claim the entire hardware ROS node, board,
IMU, complete manufacturer demo or physical actuation is running.

## Approved implementation

- Select the original `Stand` / `GaitConfigSlow` constants as the supported
  low-speed manual simulation profile. Keep the original Fast profile available
  only by explicit selection for comparison. Preserve both historical failures
  and their artifacts; no automatic gait/backend fallback.
- Make ordinary Gazebo startup select the SDK backend. KDL remains an explicitly
  selected project-controller comparison, never implicit missing-SDK recovery.
- Pass the selected profile from Settings/CLI through the supervisor and ARM
  guest, expose its original name/configuration and validate worker profile
  identity before accepting targets or initial spawn angles. Old Fast workers
  must not silently satisfy a Slow request.
- Load the actual preserved vendor `gazebo.launch` XML and retain its node graph,
  original controller loading and publisher settings. Adapt only world/GUI,
  generated camera-bearing robot description and original-SDK initial joints.
  Store source/output hashes and a reviewable generated patch; do not independently
  recreate the launch graph or modify vendor model/contact/PID/actuator constants.
- Preserve the currently measured 50 Hz bridge and bounded protocol 3 authority/
  deadline behavior. The original 100 Hz source publisher remains an explicit
  difference; the [diagnosis](research/2026-11-13-sdk-direction/report.md) did not
  identify changing cadence alone as a repair. QEMU and virtual I/O are still
  project adapters; the furnished room and camera mount are authored assets.
- Display original SDK profile identity at point of use. Do not call this an
  unmodified complete manufacturer simulator or a physical validation.

## Acceptance and traceability

User Forward/Backward/Turn -> explicitly selected original SDK Slow profile ->
existing host/simulation authority -> exact admitted source IDs -> original
ARM SDK/callback/conversion -> original configured effort controllers -> actual
Gazebo joints/body/camera -> app result and recorded signed measurements.

Before deployment, verify original launch-node fidelity and source/profile
rejection in software, then exercise genuine SDK -> original launch -> Gazebo ->
app Forward/release/Stop, Backward and both yaw signs on a separate instance.
Measure signed initial-body-forward displacement, yaw, transverse drift and
post-release movement. A displacement magnitude alone cannot pass Forward.
Preserve requested versus measured speed; direction success does not establish
velocity accuracy or in-place turning quality.

Exercise required-source/profile failure and SDK loss without KDL selection,
while retaining independent Stop/error visibility. Observe sustained monitoring
and repeated later Arm. No GPU, paid API or physical robot is used. The physical
stepping-in-place failure, complete original-node equivalence and broad control
quality remain OPEN / FAIL until their own evidence passes.

After checks pass, deploy the reviewed host build to the existing simulation
app/tunnel, preserve Library data and credentials, and clean only exact owned
superseded/diagnostic containers. No APK update is expected for host-side changes.
