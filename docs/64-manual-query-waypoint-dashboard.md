# Manual-query waypoint dashboard

Date: 2026-11-11. The user explicitly requested disabling DAM temporarily and
using the waypoint pipeline with a manually entered query. This is an explicit
input mode, not a caption-model failure fallback. It does not resolve selected
mask identity, target-loss safety or autonomous Follow acceptance.

## Execution contract

Profile: `minicpm_manual_query_snapshot_v1`.

Operator instruction + exact displayed JPEG → original OpenBMB real-world HTTP
`/eval_dual` route → original DINOv3/SigLIP preprocessing → original MiniCPM
`step` → original eight robot-local `(x,y,yaw)` waypoints and proposed velocity.
DAM is absent from setup, dependencies, input admission and execution.

This first dashboard mode is an explicit **single-frame probe**. Each request
passes upstream `reset=true`, so upstream pads its 31-slot history from that
frame. It does not claim continuous temporal following. Continuous history,
sampling/target binding and autonomous motion remain required separate work.
No predicted velocity enters the robot control channel. Manual movement uses the
existing Drive controls, authority, source-age checks and Stop behavior.

Source pins: OpenBMB `f666593066641d2c0cef06bc17bfb1e954547674`, task checkpoint
`80d32d0b091c3b340a1e4a6c78d441e8af19590e`, DINOv3
`114c1379950215c8b35dfcd4e90a5c251dde0d32`, SigLIP
`9fdffc58afc957d1a03a25b10dba0329ab15c2a3`. See
[source assessment](61-minicpm-vlx-go-puppypi-assessment.md). Reuse the original
server class/route/controller; no custom model or waypoint algorithm.

## Ownership and bounds

- Optional isolated model server; Torch stays outside API/control processes.
  CUDA is explicit. No implicit CPU, dtype, checkpoint or backend switch.
- Dashboard API uses authenticated same-origin sessions and loopback-only model
  transport. Verify a versioned worker provenance response before inference.
- One inference in flight, no pending queue. Extra requests get explicit busy.
  One accepted input stays immutable; new camera frames never replace its pixels.
- Keep at most eight in-memory job records, each exact JPEG bounded to 2 MiB.
  Results are volatile across host restart and are not Memory sightings.
- Absolute publication deadline defaults to 30 seconds, with bounded response
  size and per-I/O transport timeout. A transport timeout
  latches a fault: upstream native work may still be running, so do not admit
  another inference until worker/host restart. Cancel suppresses late results;
  it does not claim to interrupt native GPU inference. Busy remains until return.
- Stop/context changes invalidate publication by runtime motion generation.
  Changing task pane/Back/unmount cancels the current probe. No result may rearm.
- Query is operator text, bounded to 2,000 characters and checked against the
  original tokenizer's 128-token budget before inference. Do not silently
  truncate a distinguishing attribute or invent a description.
- Display result with the **frozen source image**, source ID and increasing age.
  Live camera is explicitly separate. Plot in robot-local meters; do not project
  an uncalibrated path onto camera pixels or label it a reconstructed room map.
- Measure software transport, genuine model execution, quality and physical
  control separately. Test fixtures do not qualify upstream inference.

## Interface direction

The [camera-first revision](design/2026-11-11-waypoint-camera/report.md) supersedes
the original frozen-by-default presentation below. The live view remains mounted
and the snapshot becomes an explicit inspection pane.

Extend the existing SCOUT instrument: Manrope/Barlow, graphite enclosure, optical
black viewport, amber explicit action, red Stop. Domain: source frame, robot-local
trajectory, command authority, query, worker health, evidence age. Color world:
graphite chassis, black lens, amber indicator, red stop switch, pale display text.
Signature: exact input alongside eight numbered robot-local waypoints and a
visible manual-input/DAM-disabled chain.

Keep the existing five-item rail. Add Waypoints under Missions. Camera dominates
the left pane; the right pane switches Query / Path and opens the existing Drive
workspace for manual authority. Reuse WorkspaceShell,
DrivePad, tokens and Lucide icons. Reject generic KPI card grids, decorative neon
and document-wide scrolling in favor of one camera/task workspace and panel-owned
scrolling. Missing worker, running, cancelled, rejected and no-output states are
first-class, with no example trajectory in normal product operation.

## Acceptance

1. Genuine original example plus paired project inference required before claiming
   model integration works; GPU/model failure remains explicit if blocked.
2. API: authentication, busy/no queue, source binding, provenance, malformed and
   nonfinite outputs, timeout latch, cancel/Stop races and owner isolation.
3. Browser: query → pending/error/result, original pixels/plot pairing, Back,
   reconnect and manual authority; landscape 900×420/667×375, portrait 390×844
   and desktop. Screenshot fixtures are visibly labeled synthetic test evidence.
4. Required project checks/build/tests. No change to the running phone bundle
   or backend without a deliberate deployment; build/test into isolated assets.

Implementation/execution evidence must be recorded separately from this contract.

## Commands and current resource gate

```bash
make waypoint-doctor
make waypoint-setup       # isolated Python 3.10 + actual pinned source/weights
make waypoint-worker     # dedicated original CUDA inference server
# In another terminal, after deliberately ending any old conflicting session:
make phone-waypoint-dashboard
```

`make waypoint-dashboard` starts the local-only native Gazebo variant. Both
dashboard targets build into ignored `runs/waypoint-dashboard/static/`, enable
the manual-query API and use `data/gazebo-registration/`. Explicit
`GAZEBO_ARGS='--data-dir ...'` overrides that data path. No target kills an old
host, replaces its served bundle, transfers authority or starts DAM. The model
worker is a separate terminal/process. The phone APK can load this served UI;
this change does not package or verify a new APK.

The initial worker gate uses a source-derived **2,730,688,876-byte** estimate for
the original mixed-precision planner plus FP32 active vision, with an explicit
**512 MiB** experiment reserve. This is a conservative admission policy, not a
measured peak or proof that the model cannot fit under another qualified profile.
The available 2,833 MiB is below that combined budget. Earlier blanket-FP32
arithmetic would overstate this model's nominal weights; preserve the original
backbone's BF16 configuration. VLX's corresponding FP32-vision estimate is
3,044,087,672 bytes; another attention/precision profile needs its own execution.

Current implementation/actual failed admission and software-only evidence:
[execution report](research/2026-11-11-query-dashboard/report.md). Full original
example, paired inference, model peak memory and latency/quality remain unverified.
Subsequent setup acquired all three original asset sets and a real CUDA load
attempt got through the mixed-precision planner, then failed moving SigLIP to
CUDA. That tighter-budget diagnostic is documented separately; it did not produce
an inference output or change the supported worker's reserve.

A [separate INT8 SigLIP diagnostic](research/2026-11-11-siglip-int8/report.md)
subsequently ran the same model checkpoints and original agent step locally.
Its loader patch and evidence belong to the experimental run. The supported
dashboard acceptance gate still requires genuine inference through its API.
The [subsequent experimental app run](research/2026-11-11-siglip-int8-app/report.md)
exercised that API and the browser with the run-local INT8 worker. The original
worker configuration retains its separate GPU capacity gate.

## Remote GPU without moving the operator/Codex workspace

Proposal only; no remote host or connection has been configured or tested.
Keep the repository/Codex session, phone host, camera and Gazebo on the current
machine. Run only the same pinned MiniCPM worker/environment/assets on a host
with available GPU memory. Its existing loopback-only transport can be preserved
through an SSH local forward, rather than publishing the model port:

```bash
# Run on the current operator machine; substitute an actual authorized SSH host.
ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 \
  -o ServerAliveCountMax=3 \
  -L 127.0.0.1:18881:127.0.0.1:18881 USER@GPU_HOST
```

The app still calls `http://127.0.0.1:18881`; the encrypted connection carries
JPEG/query requests to the remote original worker. Manual motion/Stop stay on
the current host. Do not expose the worker on `0.0.0.0`, move credentials,
restore old authority or substitute a different policy. This adds network latency
that must be measured; it does not qualify live following.

Sync the prepared worker code explicitly: the current implementation is not yet
committed/pushed. Transfer original checkpoint assets with their verified
manifest, or prepare them on the GPU host. Build its Python/CUDA environment
there; do not copy a local venv or assume driver compatibility. Codex continues
working against the current local repository. Remote commands/log retrieval
require SSH access and permitted port forwarding; none has been assumed granted.

For a forwarded worker, select a separate `PUPPYPI_WAYPOINT_STARTUP` path rather
than displaying this machine's old local GPU failure as a remote startup fault.
The actual worker health/provenance handshake remains mandatory. Source-age
bounds use the operator host and client monotonic clocks; upstream model-step
times and operator-host round-trip times remain separate. Never compare
unsynchronized remote wall timestamps as end-to-end latency.
