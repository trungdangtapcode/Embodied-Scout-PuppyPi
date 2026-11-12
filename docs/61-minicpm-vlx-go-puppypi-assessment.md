# MiniCPM-RobotTrack and VLX-Go: original-source assessment for PuppyPi

Date: **2026-11-07**. Status: **RESEARCH / SOURCE AND RELEASE INSPECTED; NO
INFERENCE OR PUPPYPI INTEGRATION**. The user shortlisted these two methods for
further investigation. This is not approval to replace the selected method,
change target designation or activate autonomous motion.

The [consolidated comparison](60-following-candidate-comparison.md) already
contains parameter/storage/runtime evidence and separately sorted benchmark
tables in Sections 5.1–5.2. This record traces the two actual inference paths
and their application gaps. [Inspection evidence and pins](research/2026-11-07-small-followers/report.md)
are separate from successful execution.

## 1. Practical conclusion

**Investigate MiniCPM first for a deployment-oriented, non-actuating benchmark;
use VLX-Go as the second small-policy comparison.** MiniCPM has an original
Go2 deployment, a smaller planner and an original forward/yaw controller option.
VLX-Go provides a clear simulator-independent HTTP runtime and strict checkpoint
load reporting. This recommendation follows source/interface evidence; it is
not a claim that either is faster, more accurate or already works on PuppyPi.

Both use learned language/vision policies and actual trained checkpoints. Neither
requires an external room world model as an input to the inspected inference
path. Both currently take a **language instruction**, not our operator-approved
box/mask. They predict **robot motion waypoints**, not target XYZ, a target mask,
detector boxes or servo angles. A selected-object Follow implementation cannot
silently replace the selected region with a generated description.

## 2. Side-by-side source findings

| Dimension | MiniCPM-RobotTrack | VLX-Go 1.0 |
| --- | --- | --- |
| Original source | [OpenBMB/MiniCPM-Robot](https://github.com/OpenBMB/MiniCPM-Robot), `MiniCPM-RobotTrack/` | [om-ai-lab/VLX-Go](https://github.com/om-ai-lab/VLX-Go) |
| Task checkpoint | [openbmb/MiniCPM-RobotTrack](https://huggingface.co/openbmb/MiniCPM-RobotTrack) | [omlab/VLX-Go-1.0](https://huggingface.co/omlab/VLX-Go-1.0) |
| Model class / backbone | Original `MiniCPMRobotTrackModel`; MiniCPM4-0.5B family | Original `VlxgoForWaypoint`; exported Qwen3 language backbone |
| Mandatory vision | DINOv3 ViT-S/16 + SigLIP SO400M vision tower | Same model families; preserve this implementation's own preprocessing/history |
| Stored element accounting | 449,787,035 planner; ~899,609,179 with active vision | 609,224,734 planner; ~1,059,046,878 with active vision |
| Selected weight-file storage | ~4.53 GB, including full downloadable SigLIP | ~4.84 GB, including full downloadable SigLIP |
| Input | RGB, instruction; reset in original server wrapper | RGB, instruction, session ID; explicit cache-clear endpoint |
| Native point/box/mask target prompt | **Unsupported in inspected released path** | **Unsupported in inspected released path** |
| Representation | 384×384 input; 1536 concatenated visual features; four coarse tokens/frame, 64 fine current tokens; history 31 | Same headline dimensions; **different temporal packing** |
| Output | Eight `(x,y,yaw)` waypoints; original controller also returns `(vx,vy,wz)` | Eight `(x,y,yaw)` waypoints; original runtime returns second waypoint / 0.1 s |
| Motion compatibility | Original controller defaults `disable_lateral=True` | Original action includes lateral velocity; current PuppyPi simulator rejects nonzero lateral commands |
| Resource evidence | Official Go2/Orin NX 16 GB deployment claims 5+ FPS/~180 ms; optimized TensorRT/CUDA path | No complete released-profile FPS/peak-memory measurement verified |
| Source/package compatibility | `>=3.9,<3.12`; NumPy `>=1.23,<1.24`; Transformers `>=4.56,<5` | Deployment Python 3.10+; NumPy `>=1.24,<2`; Torch `>=2.5.1`, Transformers `==4.57.3` |
| Release/terms | Model/code Apache-2.0; dependent models separately licensed | Code Apache-2.0; fetched checkpoint card/metadata still does not establish weight terms |
| Original example / app execution here | **Not run** | **Not run** |

Parameter counts here mean stored tensor-element accounting, not a measured
trainable-parameter count. Storage is not runtime RAM/VRAM. See the
[actual resource/header audit](research/2026-11-06-follow-resources/report.md).

## 3. MiniCPM: what the actual released path does

Original entry point inspected:
`MiniCPM-RobotTrack/realworld/sample/http_minicpm_robot_track_server.py`.
It loads a complete local HF snapshot with `AutoModel.from_pretrained` and
invokes `MiniCPMRobotTrackRealworldAgent.step(rgb_np, instruction)`.

```text
Actual RGB input and explicit language instruction
  -> original DINOv3 + SigLIP preprocessing/feature extraction
  -> original grid pooling and MiniCPM history packing
  -> trained projector + temporal markers + MiniCPM backbone
  -> original learned trajectory head and checkpoint output scale
  -> eight robot-relative waypoints
  -> original WaypointVelocityController
  -> proposed velocity, not automatically authorized robot motion
```

This text diagram is a source interpretation, not an execution trace.

The actual HF export includes its trained backbone configuration and weights,
projector, temporal markers and trajectory head. The fetched original
`modeling_robottrack.py` constructs `MiniCPMModel` from the embedded config and
returns `trajectories`; no second base MiniCPM4 download is needed for this
released self-contained path. Merely constructing a different package class
from an empty training configuration is not the same loading path.

The original HTTP `/eval_dual` wrapper serializes calls through `eval_lock` and
uses one global agent/history, with optional `reset`. This makes motion/session
ownership important: unrelated clients must not interleave histories. Its
package dependencies do not alone enumerate all sample-server imports; the
sample also imports Flask/OpenCV. Dependency closure still needs execution.

**History behavior:** `step` appends current coarse features before prediction;
short history is left-padded by repeating the first feature. The current fine
features remain a separate stream. An inference failure can therefore occur
after history has already advanced. Preserve this original ordering and reset
the experiment after a failure unless a recovery method is explicitly designed.
Do not replace it with VLX-Go's zero/mask packing and call it equivalent.

**Controller behavior:** the original direct mode uses waypoint index 1 divided
by `index * control_dt` (defaults 0.1 s), with configured clipping and a native
no-lateral option. Optional lookahead/coupling profiles are different controller
choices. Original Go2 YAML adds velocity scales and limits outside the server.
Do not double-scale the model output, copy Go2 limits or treat a Go2 profile as
a validated PuppyPi controller. The controller can return zeros for invalid
trajectory shape; the project must reject invalid model output explicitly
before presenting a successful inference or invoking motion.

**Generic versus optimized profile:** original source supports Torch vision
and separate TensorRT/CUDA-graph options. Go2 YAML also selects a camera crop
mode; the generic encoder path enforces 384×384. Pixel transforms, crop, dtype,
backend and original source revision must be recorded separately. The official
5+ FPS/~180 ms deployment claim cannot qualify a generic host Torch run or
phone → tunnel → inference → gait → rendered-response latency.
[Official deployment evidence](https://openbmb.cn/docs/en/guides/minicpm-robot/minicpm-robottrack/deploy).

## 4. VLX-Go: what the actual released path does

Original entry points inspected: `vlxgo/agent.py`, `vlxgo/runtime.py` and
`deployment/engine_server.py`, plus the checkpoint's actual custom Python files.

```text
RGB + explicit language instruction + owned episode ID
  -> original VlxgoAgent DINOv3/SigLIP feature extraction
  -> original EngineRuntime history construction and validity mask
  -> released VlxgoForWaypoint / embedded Qwen3 + learned waypoint head
  -> finite eight-by-three trajectory validation
  -> original conversion of waypoint[1] / 0.1 s
  -> proposed vx, vy, yaw rate, not automatically authorized motion
```

The original HTTP API is `POST /engine/act` with `id`, `image`, `instruction`;
`POST /engine/clear_cache` clears an episode. It supplies `waypoints`, `action`,
history length and timing, but no target identity certificate or presence score.
Original runtime inference does not require Habitat or a Go2 SDK. The model
snapshot is self-contained; both vision encoders remain separate required assets.

`VlxgoAgent` checks `model_type`, dimensions, supported embodiment and nonempty
checkpoint-loading problem lists. It rejects incomplete/mismatched loads. The
fetched export uses `embodiment=wheeled`, `use_indicator=False`,
`use_angle_tvi=False` and eight `(x,y,yaw)` waypoints. This means planar motion
output, not evidence that a trained quadruped gait is inside the checkpoint.

**History behavior:** only earlier frames enter the 31-slot history, right-aligned
with zero-filled/masked missing frames. Current features are appended after a
finite, correctly shaped prediction succeeds. Session dictionaries hold separate
histories behind a shared lock. Neither an unbounded client/session population
nor a backlog of HTTP calls is bounded merely by that lock.

**Controller gap:** `EngineRuntime._waypoints_to_action` directly divides the
second waypoint by 0.1 s and retains lateral output. It supplies no PuppyPi
driver. Silently dropping `vy` or adding MiniCPM's controller would change
execution semantics. Preserve raw outputs during a no-motion comparison; agree
and evaluate a reachable forward/yaw adaptation before any autonomous command.
Keep checkpoint scaling from the original model config; do not apply it twice.

The original runtime timing excludes image decode, and its request does not
carry our camera source ID/capture clock. Project-side provenance is therefore
required. Source support for CPU is not a realtime or memory qualification.
[Original deployment guide](https://github.com/om-ai-lab/VLX-Go/blob/1818ba22e2c8e472653b60fa57eaea9bd14743c5/deployment/README.md).

## 5. What their benchmark evidence supports

| Reported profile | STT SR / TR / CR | DT SR / CR | AT SR / CR | Evidence limit |
| --- | --- | --- | --- | --- |
| MiniCPM official table | 84.1 / 89.8 / 3.0 | 53.2 / 13.6 | 58.0 / 9.0 | Not reproduced here |
| VLX-Go README | 85.42 / 94.08 / 6.55 | Not combined | Not combined | Released-checkpoint mapping to paper stages unverified |
| VLX-Go three-stage paper profile | Not combined | 55.80 / 12.10 | 60.64 / 9.40 | Distinct trained profile; release mapping unverified |
| VLX-Go three-stage + DAgger paper profile | Not combined | 58.22 / 10.11 | 60.93 / 10.39 | Does not establish that public HF weights achieve these values |

Sources: [MiniCPM official table](https://github.com/OpenBMB/MiniCPM-Robot),
[VLX-Go README](https://github.com/om-ai-lab/VLX-Go),
[VLX-Go paper v2](https://arxiv.org/html/2610.19361v2).
VLX-Go has a verified paper source. No separate MiniCPM-RobotTrack paper was
established in this collection; its author source/model/deployment records are
real released-system evidence, not a fabricated peer-reviewed paper citation.

The paper's VLX DT results motivate testing it, but cannot be assigned to an
unmapped release. MiniCPM's smaller planner and original deployment motivate
testing it first, not a claim of best benchmark quality.

## 6. Proposed application boundary, not implemented

| Location | Proposed responsibility | Preservation requirement |
| --- | --- | --- |
| Phone | Explicit text instruction, source view, proposed-motion/telemetry display, Stop | Do not label this as operator-mask Follow or draw fabricated detector boxes |
| Existing Python host | Camera/source provenance, ownership, admission, evidence and status | Keep Torch out of the API; existing manual control and independent Stop stay responsive |
| Separate MiniCPM worker | Original local HF snapshot + original agent/encoder/controller | Proposed Python 3.11 environment; current `.venv-dev` is Python 3.12.13 and must be preserved |
| Separate VLX worker | Original `EngineRuntime` and checkpoint components | Separate environment/source lock; NumPy constraints differ from MiniCPM |
| Robot/Gazebo adapter | Only admitted commands after an approved execution design | Existing native gait/ACK/expiry; no new motion authorization in this research |

Environment names such as `.venv-follow-minicpm` and `.venv-follow-vlx` would be
new proposed environments, not existing supported commands. No `make follow-*`
entry point was created. The existing host import/launch paths have not changed.

Proposed live-work invariants for a later reviewed implementation:

- One active model call plus one replaceable newest frame per owned episode;
  coalesce input, never accumulate an HTTP/inference replay backlog.
- Carry immutable camera/session/source ID, canonical pixel hash, capture time,
  preprocessing revision and authority generation around original model calls.
  Duplicate images must not manufacture temporal progress.
- Keep each upstream's own history behavior. Neither source uses actual capture
  intervals as its time-index contract; validate sampling/jitter/gaps and reset
  transitions rather than inventing a history duration from “31 frames.”
- Stop/restart/prompt or source changes invalidate prior authority and late
  results. An in-flight native inference may finish, but cannot publish commands
  into a revoked generation. Do not restore old motion after worker restart.
- Validate configured device/source/checkpoints before inference. MiniCPM's
  original loader can select CPU if requested CUDA is unavailable; a project
  explicit-CUDA profile must fail instead. Record the selected precision and
  attention backend, with no automatic method/device substitution.
- Record inference service time, source age, output cadence, dropped/replaced
  inputs, history gaps, memory peak and Stop latency. Source/server timing fields
  are not complete phone-to-robot latency or clock synchronization evidence.

These are proposed application lifecycle rules, not evidence of a functioning
scheduler or a selected new temporal/robot-control method.

## 7. Blocking capability gaps

1. **Exact target designation:** the [subsequent original-code audit](62-target-prompts-and-history-audit.md)
   confirms that these released policy/runtime interfaces do not accept native
   point/box/mask target conditioning. A prompt like “follow the person in red” may be ambiguous; substituting
   text for an approved mask changes the task and requires agreement.
2. **Target-loss safety:** inspected response schemas provide no certified
   target-presence/identity confidence. Fresh images and finite waypoints do not
   prove the intended person remains visible. Deadline Stop alone cannot qualify
   stop-on-target-loss or same-person reacquisition. Select and validate an actual
   method for that requirement before enabling autonomous Follow.
3. **Asset access:** both task checkpoints exist, but DINOv3 is gated. Previous
   unauthenticated acquisition returned 401; authorized full encoder acquisition
   and all file hashes remain required. No terms were accepted on the user's behalf.
4. **VLX weight terms/profile:** source Apache-2.0 does not resolve absent model
   weight terms or identify the released checkpoint as DAgger.
5. **Robot transfer:** camera height/FOV, source crop, gait-induced motion,
   forward/yaw dynamics and obstacle interaction differ from the authors' robots.
   No fine-tuning is presumed mandatory; first test released weights with original
   code and preserve actual transfer failures. No predictive room world model
   or learned gait is established by these waypoint outputs.

## 8. Proposed staged verification

| Stage | Concrete work | Required evidence / current state |
| --- | --- | --- |
| A: release closure | Acquire exact policy + both encoders + custom code/config/tokenizer; resolve access/terms | Pins/headers already inspected; full acquisition/load **not passed** |
| B: original example | Run original upstream RGB inference with a fixed sequence and explicit instruction, no robot connection | Full commands/devices/inputs/raw outputs; **not run** |
| C: paired adapter | Same inputs/profile through original entry point and isolated project worker | Paired features/waypoints/controller outputs and load/fault checks; **not implemented** |
| D: app shadow mode | Actual Gazebo frames → original model → evidence/telemetry only | Source age/startup/jitter/duplicates/overload/restart/Stop; **not run** |
| E: method revision | Settle target designation, loss/occlusion behavior, sampling and robot execution | Concrete design/user agreement; **not approved by this research request** |
| F: simulator Follow | Approved controller/authority with measured movement and held-out cases | Multi-person crossing, lost target, distractors, camera motion, collisions and sustained resource bounds; **not run** |
| G: phone / physical | End-to-end latency and subsequent physical transfer | Separate phone/physical acceptance; **not run** |

The next useful work is release closure and an original non-actuating example,
with MiniCPM first and VLX as a comparison if the user selects that concrete
experiment. No fallback, independent model recreation, retraining, GPU allocation,
worker start, phone restart or autonomous motion occurred in this investigation.
