# Physical PuppyPi: ROS 1 manual-control commissioning

Date: 2026-11-12. Status: **RELAY DEPLOYED; PHYSICAL TRANSLATION FAIL**.
The user authorized deployment and manual-control work, supplied SSH access and
reported about 15 cm clearance front/back with restricted side clearance. The
user explicitly prohibited GPU use on the development host for this task.

Latest correction: the user's subsequent phone screenshots show timeout
recurrence after splitting SSH. The [recovery revision and actual execution](68-physical-transport-recovery.md)
add explicit zero-only connection recovery and retain camera presentation during
network gaps. No movement deadline is relaxed; no full phone pass is claimed.

## Observed hardware and source

### Later physical posture correction and remaining failure

The user supplied `image12.png` showing a tilted stance. Inspection established
that generic `PuppyActionCommand.clamped` defaults to body pitch -10 degrees,
and manual Drive had forwarded it to the physical driver. The actual vendor
`Stand` preset instead uses pitch zero, height -10 cm and x_shift -0.5 cm.
The vendor zero callback retains the current pose, so Stop did not restore Stand.

The owned host was stopped, zero velocities were published, and the original
`/puppy_control/go_home` Empty service completed. No forward/yaw command was
sent during this restoration. The user confirmed the body became more level,
then confirmed it still stepped in place without forward travel: translation
remains FAIL. The manual profile now explicitly selects `--manual-pitch-deg 0`;
ControlGate propagates that configuration through neutral, Drive and Stop records,
without globally changing perception/inspection pitch defaults. The physical
Make entry point persists this setting. Source/service evidence is in
`runs/2026-11-12-pi-deploy/vendor-stand-restoration.json` and
`phone-no-motion-pose-state.json`.

Actual Pi logs contained nonzero x=+/-1.2 cm/s publications from phone actions,
followed by zeros and host ACK timeouts. This is neither proof of body travel nor
proof of a faulty vendor gait. Other native nodes advertise pose/velocity/gait
publishers; advertisement alone does not prove they sent interfering commands.
Further ownership, cadence, gait and contact investigation remains required.

The user subsequently powered the robot off and requested simulation. The owned
physical host and reachable local SSH masters were stopped; no new hardware
motion is authorized by the simulator run. The same phone tunnel is being reused
for the explicit Gazebo backend. Do not claim physical control is resolved.

SSH initially succeeded at `pi@127.0.0.1:2222`. The actual kit is Raspberry Pi 4
Model B Rev 1.5, Debian 12 aarch64, 7.6 GiB RAM, 9.3 GiB free disk. Its existing
`puppypi` container uses ROS 1 Noetic and Python 3.8.10. A separate `test`
container uses Humble; it was not selected or modified.

The active vendor node is `/home/ubuntu/puppypi/src/puppy_control/scripts/puppy.py`.
It imports the installed `HiwonderPuppy` extension; this project does not replace
the gait, inverse kinematics, servo SDK or firmware. Actual source/message files
were copied to ignored `.upstream/puppypi-kit-ros1-20261112/`, with hashes in
`runs/2026-11-12-pi-deploy/vendor-source-receipts.json`. Its package metadata has
an unresolved `TODO` license; copied vendor files are not vendored into Git.

Read-only ROS inspection confirmed `puppy_control/Velocity`, `Pose`, `Gait` and
`/usb_cam/image_raw`. Twenty actual 640×480 RGB frames arrived over approximately
0.84 seconds, with source age about 5–9 ms **inside the Pi**. This is not host or
phone latency. Board and host wall clocks differ; relay-local ROS age plus host
round-trip time remains the conservative freshness basis, not clock synchronization.

SSH initially failed with connection refusal/reset before deployment, then was
restored. Source-hash verification and Python 3.8/Noetic startup subsequently
passed on the real kit. The first deployment's occupied local port triggered
owned-relay cleanup; a later deployment uses free local port 18769. Preserve
the failures separately from that successful transfer/startup.

Actual host camera reads through SSH had 0.15–1.16 s round trips and conservative
age up to 1.20 s in twenty samples. These differ from the raw camera's 23 Hz
inside the Pi. The real app reached Arm, but a later attempt failed on camera
transport timeouts before any Forward gesture. Its host process was stopped.
No phone-control or sustained transport pass is claimed.

The user then required immediate real movement. Direct original ROS 1 control
called the verified `/puppy_control/set_running` service, which returned success,
and published a bounded 2 cm/s straight command followed by zero. A 0.6-second
attempt and a later 2.51-second attempt both produced leg motion according to
the user, without clear body translation. The second was only a nominal 5 cm
command-time estimate; the user explicitly reported no meaningful displacement.
The physical translation requirement remains FAIL. These calls used the actual
vendor driver/SDK, not the project gait or a simulation. Do not attribute the
failure to a particular controller/model, calibration or contact issue without
further evidence. No more movement is being attempted during the requested
[onboard source/SDK backup](66-onboard-backup.md).

After backup completed, the project relay was restarted with one OpenCV worker
thread and an owned-process stack-dump signal. A real Chromium app gesture
produced two nonzero publications through the actual vendor driver and was
followed by zeros. This establishes a bounded command-path subset, not measured
body translation, sustained service or physical-phone acceptance. Single-threaded
OpenCV is recorded as a runtime mitigation; earlier timeout causality is unproven.

The first physical-phone tunnel attempt was reported as Host disconnected.
Desktop public-URL probes subsequently received 198 status messages. The ad hoc
tunnel had omitted the repository's HTTP/2/IPv4 profile; the replacement uses
`scripts/pi_tunnel.py`. Its initial DNS-readiness failure was retained, followed
by registered HTTP/2, HTTP 200 and 185 real public status messages. These browser
results do not override the user's phone failure.

A real public STOP then failed its ACK deadline on the shared SSH transport,
despite zero publications on the Pi. Command and camera now use independent
SSH TCP masters: camera port 18769, command port 18771, both reaching the same
installed-driver relay. A subsequent actual public STOP had an ACK and
`stop_acknowledged=true`, with fresh camera and no control fault. This is a
measured repair subset, not a proof of the single cause of every prior failure.
The new profile latches command faults, blocks Arm and displays timestamp/remedy
before another attempt. Physical-phone retry remains pending; no further Stop
injection, restart or motion probe should interrupt the user's live trial.

## Explicit runtime and control contract

Phone → authenticated host console → separate command/camera TCP connections →
SSH local forward → project ROS 1 relay → installed vendor ROS controller/SDK.
The relay is project-owned transport glue using actual `rospy` and generated
vendor messages, not a new locomotion algorithm.

- Host app: `.venv-dev`, loopback `18082`, separate `data/physical-pi` store.
- Relay: existing Noetic container, loopback `18765`; no new container/image.
- Host forward: loopback `18769` to the robot's loopback `18765` over SSH.
- Command forward: loopback `18771` on a distinct SSH TCP master to that same
  robot relay. Separate application sockets alone do not isolate shared SSH
  congestion. The explicit command port is selected by the host CLI.
- Model workers are disabled; no GPU, Torch inference or paid API is required.
- Commissioning maximum: 2 cm/s forward/back, 0.1 rad/s yaw, no lateral motion.
  Agent probes must remain straight and short under the reported small clearance.
- One continuous nonzero burst is limited to one second; an overlong hold is
  rejected and the connection stops. Release and explicitly rearm afterward.
  These are command bounds, not measured travel or certified stopping distance.
- Existing 300 ms relay watchdog, disconnect stop, host command lease, decoded
  frame/source-age gates and explicit Arm remain. No stale-frame relaxation.
- Image transfer has the existing relay I/O budget; command ACKs keep the
  shorter host deadline. Explicit `--prepare-relay` performs only a startup
  zero/ACK before applying that command deadline. The new ROS 1 profile keeps
  fully idle connections open within the client-count bound; incomplete requests
  still time out and idle sockets never renew the movement watchdog.
- New relay startup alone publishes no movement and does not call `set_running`,
  `go_home`, action groups or servo APIs. It preserves the existing vendor gait.
- Other factory nodes advertise control topics. Read-only inspection does not
  establish exclusive ownership against an unrelated external controller.

### Verified source integration issue

Actual ROS 1 `PoseFun` calls `move_stop` whenever `run_time != 0`. The older
transport payload includes `run_time=250` on every command. Forwarding that pose
unchanged during continuous control would repeatedly request stopping.

The explicit `ros1_commissioning_v1` adapter uses the vendor's existing
`run_time=0` continuous pose mode. It forwards validated finite velocity/pose
fields through actual `puppy_control` messages. Zero commands bypass pose and
publish zero independently on both vendor velocity topics. Adapter ACK means
publication accepted locally, not measured robot displacement or physical Stop.

## Prepared commands

SSH must work first. The scripts use normal SSH password/key authentication;
no password is stored in source, logs or deployment configuration.

```bash
make pi-deploy  # explicit physical commissioning; prompts for SSH if needed
make pi-control-forward  # separate command TCP master; may authenticate once
make pi-status
make pi-console
# A separate terminal, for phone HTTPS access:
make pi-tunnel
```

Open `http://127.0.0.1:18082` on the development host and use the pairing code
printed by that console. A phone needs its own reachable host address or an
explicit HTTPS tunnel to this port; the SSH endpoint is not a phone app URL.
No phone URL or APK deployment is established by these commands alone.
The tunnel command uses the existing reviewed HTTP/2 + IPv4 settings and an
explicit empty config rather than inheriting a named tunnel/token environment.
Wait for registered transport and verify public health/WebSocket readiness;
the printed quick-tunnel hostname can precede DNS propagation.

To restore forwarding without replacing a running relay:

```bash
make pi-forward
```

To stop only the owned relay and its local forward:

```bash
make pi-stop
```

`PI_ARGS` supports `--ssh-target`, `--ssh-port`, `--container` and `--local-port`.
The prepared console selects local relay port 18769; keep that selection aligned
if overriding it. Source hashes are checked after transfer. Running owned code
must be stopped before replacement. PID birth time and exact script argument
are verified before signaling. A failed forward after successful startup requests
owned-relay cleanup, never a factory-container stop or global Docker cleanup.

## Acceptance ledger

| Gate | Evidence |
|---|---|
| SSH / source inspection | Passed after restoring the interrupted endpoint. |
| Genuine camera on Pi | Short read-only ROS sample passed. |
| ROS 1 publication contract | CPU tests with explicit fake publishers; no physical motion claim. |
| Copied-source / original callback comparison | Exact `PoseFun` source-slice executed with stubbed hardware: `250` calls `move_stop`, `0` does not. This is not a full driver/SDK run. |
| Deployed source hashes / Python 3.8 startup | Passed for the real Noetic relay. |
| Host live camera, freshness and Arm | Genuine images and Arm observed; later timeout failure retained. New public browser received 185 status messages; actual phone retry pending. |
| Host command → actual ROS publication / ACK | Real app Forward produced two nonzero vendor publications. Shared-SSH public Stop failed; subsequent split-SSH public Stop had ACK. Neither is measured body travel. |
| Short straight movement and release/Stop | User observed stepping legs, no clear body translation: FAIL. Zeros published; no measured stopping distance. |
| Phone interaction / latency / sustained stability | Unverified. |

The end-to-end manual-control requirement remains OPEN until its actual hardware
and phone gates pass. No simulation, canned image, inferred battery value or
model output substitutes for those measurements.
