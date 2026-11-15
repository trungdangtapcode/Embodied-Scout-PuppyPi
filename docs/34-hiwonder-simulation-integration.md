# Hiwonder simulation integration and replaceable locomotion backend

Updated: 2026-11-03 JST. Status: original components and a separate mixed-source
Gazebo app profile execute. The recorded development directional/stop/reconnect
acceptance passes; physical control, exact velocity tracking and AI on these new
images remain unqualified. See the [execution report](research/2026-11-03-gazebo-app/report.md).

Later explicit comparison backend: the user approved the
[original SDK / QEMU experiment](69-vendor-sdk-gazebo-experiment.md) on 2026-11-13.
Its [actual execution](research/2026-11-13-original-sdk/report.md) is separate from
the KDL controller described in this historical integration report. The current
selected phone session uses the SDK; the older KDL result cannot qualify it or
physical locomotion.
The existing kinematic backend remains a separate, explicitly labeled profile.

The default scene is now [furnished_room_v1](research/2026-11-03-furnished-gazebo/report.md),
using original AWS residential meshes/textures and an OSRF bookshelf with recorded
licenses/hashes. The project authors their placement, room shell and lighting;
Gazebo renders the actual 960×720 body camera. The unchanged ground plane supplies
floor contacts; furniture is static. Missing/corrupt required assets fail before
launch. The old sparse scene is available explicitly with
`.venv-dev/bin/python scripts/gazebo_session.py run --scene diagnostic_room_v1`;
it is never selected as a fallback. Prior scene-specific results remain historical.

## Explicit user revision and component ownership

During this integration session the user confirmed they have no additional vendor system image/SDK.
They authorized research and adaptation of available implementations for missing
modules, or a correct project-owned implementation if no suitable implementation
is available. They require replaceable interfaces and explicit notes identifying
the non-vendor parts. This revises the missing gait-module contract; it does not
authorize fabricated performance, a renderer substitute, implicit fallback or
claiming that a project controller is Hiwonder's implementation.

| Component | Selected source / intended role | Evidence and current limit |
| --- | --- | --- |
| Robot description and meshes | Actual `puppy_description` extracted from the official ROS 1 VM | Acquired and original Gazebo launch exercised; package declares BSD; archive/VM hashes recorded |
| Physics and rendering | Installed Gazebo Classic 11 and ROS Noetic in Docker | Actual model spawn, advancing physics time and joint messages observed; no custom pixel renderer in this path |
| RGB sensor | Original `gazebo_ros_camera` via project timestamp wrapper | Actual body-mounted RGB reaches the app; seven paired upstream/wrapped example frames match byte-for-byte |
| Native IK | Original Orocos KDL 1.4.0 weighted `ChainIkSolverPos_LMA` and FK | Original million-trial example executed; all four actual URDF two-joint chains exercised, FK residual below 1 µm in the recorded 16 target probes |
| Locomotion policy | Project-owned classical stance/swing controller over the actual URDF chains | Explicitly custom; no learned policy, paper reproduction or Hiwonder gait SDK claim; recorded directional dynamics subset passes; speed/yaw response is not exact |
| Backend boundary | Command + measured joint state → joint targets / explicit failure | Keep independent from ROS, renderer, UI and transport; future vendor SDK must implement the same contract |
| App bridge | Existing frame/command separation and bounded control gateway, with a dedicated simulation adapter | Actual browser → host → ROS/joints → Gazebo RGB executes; mode is `simulation`, never physical |

Only the missing gait module has permission for a custom replacement. The supported
simulation path must still execute actual Gazebo dynamics and its camera renderer.
The project controller must send joint targets to real simulated actuators;
never translate the body/camera directly, assign body pose to match a command,
or use an authored trajectory as measured motion.

## Sources actually acquired

- Official repository: [Hiwonder/PuppyPi-ROS](https://github.com/Hiwonder/PuppyPi-ROS).
  ROS 1 revision `210708b5f89c1efa176a707599830d6c1970d52e`; ROS 2 revision
  `dfff97c42331f97497050a5558e650bde41bf54d`. Local ignored checkouts are
  `.upstream/hiwonder-puppypi-ros1/` and `.upstream/hiwonder-puppypi-ros2/`.
- The [official resource appendix](https://docs.hiwonder.com/projects/PuppyPi/en/latest/docs/resources_download.html)
  links the ROS 1 VM. Downloaded archive: `PuppyPi_VM.rar`, 8,374,807,843 bytes,
  locally computed SHA256
  `2b00ea90e427920ff8a4a4850f949fed08ddcab4ced6fef12e12db62a0124e1c`.
  Extracted disk and OVF hashes match the manufacturer's accompanying manifest.
  The VM contains Ubuntu 20.04.4; its `puppy_sim/src` is extracted unchanged to
  ignored `.upstream/hiwonder-puppypi-vm-sim/`. Complete materials, manifests,
  source hashes, Dockerfiles, commands/helpers, logs and failures are under
  `runs/hiwonder-simulation-2026-11-02/`; the directory began on the previous day.
- [Gazebo ROS packages](https://github.com/ros-simulation/gazebo_ros_pkgs),
  `noetic-devel`, are acquired in `.upstream/gazebo-ros-pkgs/`. Inspect original
  camera plugin source and its camera-world examples before attaching the sensor.
- [Orocos KDL](https://github.com/orocos/orocos_kinematics_dynamics), tag `v1.4.0`,
  revision `eaa92da4bbc2f6156d1f1a895c76ac16fd832a20`, LGPL 2.1 or later for
  the inspected solver. Native KDL provides kinematics; a wrapper must call its
  original solver rather than independently reimplementing IK. The installed
  Python binding lacks the weighted-LMA constructor, so any necessary native
  wrapper must expose the existing C++ operation without changing its semantics.

The ROS 2 description package launches state publishers/RViz and still contains
a ROS 1 `libgazebo_ros_control.so` reference; no physics launcher or camera sensor
is provided there. The official ROS 1 VM supplies the actual Gazebo launch and
eight effort position-controller configurations. No gait implementation is present
in that extracted source tree. The public driver imports external
`HiwonderPuppy`/`puppy_kinematics`; a direct dependency probe fails with
`ModuleNotFoundError`. This is a scoped finding about acquired materials, not a
claim that every vendor component is unpublished.

Research candidates are kept separate from selected implementations. The
[Stanford Quadruped source](https://github.com/stanfordroboticsclub/StanfordQuadruped)
was cloned and inspected; its full controller targets different leg geometry and
cannot be advertised as an unchanged PuppyPi controller. The
[PuppyPi CPG paper data repository](https://github.com/likaiwu439-prog/plos-data)
was also cloned: its acquired supplementary ZIP contains six CSV tables and no
controller source/checkpoint. It is not an implemented gait dependency. Any later
reuse must name the precise original component and measured adaptation.

## Contract before implementation

The backend interface receives a bounded desired longitudinal velocity/yaw,
fresh measured joint positions and elapsed time. It returns named joint-angle
targets with source/method identity, or an explicit error. SI units and the exact
eight URDF joint names are mandatory. Unknown backends and unavailable vendor SDK
must fail; never switch automatically to the custom controller.

The custom policy is deterministic classical control, not model inference:
stance/swing timing and sagittal foot trajectories derived from bounded command
velocities; native KDL solves the actual URDF chains with position-only task weights.
Turning requires an explicitly documented differential stride adaptation for the
two-DOF legs. Joint limits, FK residual and solver status are hard acceptance gates.
Configuration/tuning is development work; do not present it as held-out quality.

Keep the policy, native IK adapter, ROS/Gazebo actuation, RGB capture/relay,
launcher/process ownership and UI disclosure separate. A future vendor backend
replaces the policy/IK implementation through the explicit backend interface;
it must pass the same units, failure, timing and execution tests before promotion.

Lease expiration uses wall/monotonic time independently of paused/slow simulation
time. Missing/stale feedback, invalid targets, native solver failure or an expired
command must stop gait generation and expose the failure. Stop/reconnection must
not auto-rearm. Simulator truth is evaluator-only; the control path consumes
measured joint/sensor topics. No physical robot devices or discovered robot network
are used by development probes.

## Acceptance and promotion

1. Preserve and execute the upstream model launch and camera example, with actual
   process/model/sensor evidence and required-dependency failures retained.
2. Exercise native upstream IK/FK examples and compare the adapter on paired
   chains/targets. Reject out-of-workspace targets and FK residuals above the
   declared tolerance; no alternate solver or silent target clipping.
3. Verify stable standing and actual body displacement from joint actuation under
   Gazebo contact dynamics. Evaluate forward/reverse and both turn directions;
   count falls, solver faults, missing commands and interventions. Pose truth may
   score results but must never drive the controller or renderer.
4. Trace a real UI input through the host, bridge, selected controller, simulated
   joints and RGB camera to a painted app frame. Record selected implementations
   and clock/source provenance at every boundary.
5. Exercise Stop, release, command/camera staleness, paused simulation, worker
   failure, disconnect/reconnect and sustained load without a motion/image backlog.
6. Disclose the exact mixed implementation in app, API, exports and docs. Example:
   Hiwonder VM robot model; Gazebo physics/RGB; project classical gait; native KDL
   IK. Never label all of it "official Hiwonder controller" or "RL".
7. Keep prior OpenCV-renderer FPS, tracking and search/identity qualification scoped
   to their original inputs and methods. New simulation imagery/calibration must
   not inherit the old synthetic gallery certificate or physical evidence.

The actual app run now establishes the bounded remote-control simulation subset
with recorded model pose used only by its evaluator. The report preserves the
first timing failure, Arm races and unsuccessful test instrumentation. The broad
critical incident remains OPEN; these results do not qualify autonomous search,
new object galleries or physical operation.


## Runtime architecture

```mermaid
flowchart LR
    Phone["Phone browser / Preact PWA
English default · landscape control"]
    Tunnel["Optional Cloudflare HTTPS/WSS
transport only"]
    Host["Host .venv-dev · Python / FastAPI
existing browser leases + Gazebo adapter"]
    Bridge["Docker · Ubuntu 20.04 / ROS Noetic
Python 3.8 bridge · wall-clock authority"]
    Gait["Project classical gait
replaceable LocomotionBackend"]
    KDL["Thin C++ adapter → original KDL
actual URDF IK / FK / limits"]
    Gazebo["Gazebo Classic 11
Hiwonder VM model / effort controllers
actual dynamics and RGB renderer"]
    Camera["Original ROS camera + C++ clock wrapper
bounded stamp pairing → JPEG"]
    Phone <-->|"real network"| Tunnel
    Tunnel <-->|"HTTP images / WebSocket status+input"| Host
    Host <-->|"separate camera and command TCP sockets"| Bridge
    Bridge --> Gait --> KDL -->|"eight joint targets"| Gazebo
    Gazebo -->|"measured joint states"| Bridge
    Gazebo --> Camera --> Bridge
```

No ROS, Python venv, C++ binary, model weights or Docker installation runs on the
phone. This simulation does not use a Pi. The host does not import ROS; the
Noetic container does not import the modern host Python core. `robot_runtime/`
is deliberately an optional full-checkout deployment, outside the Python wheel.

The original vendor package is retained byte-for-byte in
`robot_runtime/vendor/puppy_description/`, with its source/file manifest. No vendor
inertias, contacts, transmissions, PID gains or joint limits were modified. The
wrapper adds an authored room, a virtual camera mount/optical frame, and headless
launch arguments. These are simulation inputs, not physical calibration.

## Start and stop

Prerequisites: working Docker access, host app environment and built frontend.
No GPU or paid API is required for this profile.

```bash
make app-setup
make app-build
make gazebo-setup
make gazebo
```

For a phone-accessible temporary HTTPS URL, prepare the existing Cloudflare tool
with `make phone-setup`, then run `make phone-gazebo` instead of `make gazebo`.
The command prints the pairing code, artifact directory and public URL. Keep the
terminal running; use Ctrl-C to stop its tunnel, app and exact owned container.
The old `make phone`/`make phone-ai` commands still select the older kinematic
profile; they do not silently switch renderer or inherit this evidence.

`make gazebo-setup` records actual source hashes and image identity. Running with
changed runtime source or a replaced image fails until explicitly rebuilt. A
session records its image ID, source hashes, profile and logs under ignored
`runs/gazebo/`. App data is session-local, not the user's existing phone store.
The loopback relay is on 18767 and app on 18081 by default; CLI arguments may
select different unused ports. The launcher does not contact a discovered robot.

Normal exit/SIGINT/SIGTERM removes the `--rm` container and its temporary processes.
SIGKILL/host failure cannot execute Python cleanup: inspect containers with
`docker ps --filter label=io.puppypi.owner=embodied-scout`, verify the recorded
session name, and stop only that container. Never use a global Docker prune as
session cleanup. The built runtime image is retained for subsequent starts.

## Bounded asynchronous boundaries

| Boundary | Capacity / overload | Time and failure contract |
| --- | --- | --- |
| Joint subscription | latest message, queue 1 | 200 ms wall feedback deadline; 80 ms maximum simulation step; fault/revoke, no catch-up |
| Commands | one current epoch, increasing sequence, latest velocity | 300 ms wall lease; explicit Arm; replay/range errors revoke; expiry/disconnect never rearms |
| Camera pairing | 2 images + 2 clock records + one matched latest | exact original simulation-stamp match; count unpaired replacements; clock reset fails |
| Relay clients | maximum 8; excess connections closed | 2 s I/O timeout; one accepted command owner; late closure of an older connection cannot halt a newer owner |
| ROS joint publishers | queue 1 per actual effort controller | no body teleport; publish targets only while authority generation is valid |
| Host / browser | existing bounded frame cache and latest pending transfer | independent command sender; displayed frame must decode and remain fresh before Arm |

Default CPU allocation is 8 CPUs and 4 GiB memory, with software rendering. These
are measured development settings, not a universal minimum. The first 4-CPU
integration faulted its unchanged 80 ms step gate. A different or overloaded host
must pass the same gates; no implicit GPU/CPU/backend fallback is provided.

The accepted custom policy uses overlap/swing timing, sagittal foot paths,
URDF-derived leg planes, position-only KDL IK, bounded joint target rates and a
**development-tuned differential yaw stride gain of 4**. This is classical custom
control, not a Stanford controller reproduction, learned policy or Hiwonder SDK.
The backend interface permits replacing it later, but no vendor adapter is claimed
implemented while its required library is unavailable.

The new `simulation` evidence mode has an appended SQLite migration preserving
existing observations, indexes and scene-confirmation foreign keys. Historical
synthetic/physical records are not relabeled. Optional AI workers are disabled in
this profile; its imagery does not inherit the old search/gallery certificate.
