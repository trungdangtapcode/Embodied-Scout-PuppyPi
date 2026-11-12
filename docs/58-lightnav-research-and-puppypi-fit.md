# LightNav-0: method, inputs, outputs and PuppyPi integration assessment

As of **2026-11-06**. Status: **RESEARCH / SOURCE INSPECTED; NOT EXECUTED OR
INTEGRATED ON PUPPYPI**. This document describes the acquired original method
and a proposed evaluation path, not an implemented application feature.

For the expanded comparison against USS, MiniCPM-RobotTrack, VLX-Go,
OmTrackVLA, ReferTrack, Offline EVT, FAn and OA-VAT, read
[the consolidated candidate survey](60-following-candidate-comparison.md).

The later [resource/checkpoint audit](research/2026-11-06-follow-resources/report.md)
records 4,847,825,408 stored BF16 elements for the integrated released model,
9,695,744,034 main-tensor bytes, actual limited tensor/codebook access and
the distinction between upstream ~15 GB VRAM guidance and measured runtime.
No original inference or PuppyPi integration was added by that inspection.

## 1. Identity, dates and primary sources

**LightNav-0: Eliciting VLM Spatial Intelligence for Generalist Embodied Navigation**.
First arXiv submission: **2026-08-31**; inspected paper: **v2, 2026-09-09**.

- [Paper and version history](https://arxiv.org/abs/2608.30935).
- [Full paper v2](https://arxiv.org/html/2608.30935v2).
- [Author source repository](https://github.com/lightorigins/LightNav-0).
- [Official checkpoint](https://huggingface.co/LightOriginsHQ/LightNav-0).
- [Original inference/deployment guide](https://github.com/lightorigins/LightNav-0/blob/3015508b70fb6e30bbd66701e94c9b916dcb8df8/docs/DEPLOYMENT.md).
- [Original robot/MPC stack](https://github.com/lightorigins/LightNav-0/blob/3015508b70fb6e30bbd66701e94c9b916dcb8df8/robot_deploy/README.md).

Local source: `.upstream/follow-lightnav0/`, pinned at
`3015508b70fb6e30bbd66701e94c9b916dcb8df8`. Source and model card declare
Apache-2.0; dependent packages/assets retain their own licensing obligations.

This is the newer initial publication compared with [USS](59-uss-research-and-puppypi-fit.md),
whose inspected paper revision is later. Dates do not establish which works
better on PuppyPi. No direct LightNav/USS evaluation was verified; see the
[cross-method comparison](56-following-sota-snapshot.md).

## 2. Is it a VLA, and what does it control?

It is a learned **vision-language-to-action navigation policy**: RGB observations
and a language goal condition action tokens that decode into trajectories.
The backbone is **Qwen3-VL-4B-Instruct**, with navigation-specific vocabulary and
training. It is not a generic chatbot prompt, image-matching script or a gait
policy that produces joint angles.

The output is high-level proposed robot motion. A trajectory follower and the
robot's existing low-level controller still execute it. This distinction matters:
transferring a navigation checkpoint does not replace the PuppyPi locomotion
implementation or establish a trained RL gait.

![Original LightNav architecture interpreted from pinned source; not a PuppyPi run](design/2026-11-06-following-methods/lightnav.png)

## 3. Actual input contract

| Input / state | Required where | What it means for the current app |
| --- | --- | --- |
| RGB frame sequence | Model server | Existing camera modality fits; preserve exact source order, identity, capture time and uncertainty |
| Language instruction | Model server | A user describes the goal; no arbitrary operator-mask field was verified in this interface |
| Per-connection history/reset | Original inference session | Temporal context belongs to one episode; reconnect/reset cannot silently retain old target/authority |
| Trained checkpoint + processor/tokenizer + eval configuration | Original model loader | Generic Qwen weights alone do not contain the released LightNav navigation policy |
| Original RVQ bundle | Original action decoder | Required codebooks, weights and representation semantics; not an optional postprocessing substitute |
| Timestamped odometry | Original ROS2 MPC deployment | The trajectory follower needs robot pose history; the image-only model interface does not provide it |
| Velocity interface, ownership and watchdog | Robot execution adapter | Need a verified PuppyPi adapter rather than direct Go2/TRON1 command reuse |

The inspected WebSocket sequence is login → reset → repeated `next`. A `next`
request includes an increasing `seq`, JPEG image bytes encoded for transport,
and an `instruction`. The server decodes RGB and manages the history. An empty
instruction buffers a frame without requesting a prediction; it is not proof
that a new navigation action has been generated.

Small official `eval_config.json` was actually downloaded. It records a
10-waypoint horizon, nominal `video_fps = 4`, a 64-history-frame configuration
and `video_size = [256, 448]`. Upstream history compression uses different
tiers; these settings are not permission to invent another temporal sampling
method. Four input frames per second is not a measured four predictions/s on
our host or four fresh phone paints/s.

**Not required as an external model input:** a prebuilt room map, target XYZ or
separately supplied predictive world model. That does not eliminate the original
execution stack's odometry dependency. Pixel position, target-relative metric
position and robot odometry are different quantities; see
[the input/position explanation](57-selected-object-following-proposal.md#34-what-position-means-when-the-only-sensor-is-rgb).

## 4. Learned processing and action decoding

The original model processes compressed RGB history and language, predicts
image-plane pointing tokens and RVQ action tokens, then calls its original
trajectory decoder. The actual source paths inspected include:

| Original source | Responsibility |
| --- | --- |
| `src/lightnav/inference/model.py` | HF model/processor loading and configuration |
| `src/lightnav/inference/engine.py` | Original HF/vLLM inference backend |
| `src/lightnav/traj_vocab.py` | RVQ bundle validation, codeword reconstruction and SE(2) composition |
| `src/lightnav/serving/protocol.py` | Parsed action/status/pointing transport fields |
| `src/lightnav/serving/ws_server.py` | Stateful request/response orchestration |
| `robot_deploy/src/vln_mpc/vln_mpc/geometry.py` | Capture-time odom matching and coordinate transforms |
| `robot_deploy/src/vln_mpc/vln_mpc/mpc_node.py` | Original ROS2 trajectory/controller lifecycle |

The acquired decoder manifest selects `method = rvq`, `representation = se2_diff`,
10-waypoint horizon, feature dimension 30 and three codebook levels of 256 entries.
The original decoder reconstructs differential poses and **composes them into
absolute ego waypoints**. Reimplementing this as independent XYZ values or adding
all rows as though they were unrotated displacements changes the method.

## 5. Output: ten robot-relative poses, not servo commands

The inspected decoder returns a `(10, 3)` sequence:

```text
W = [(x1, y1, yaw1), ..., (x10, y10, yaw10)]
```

The original conventions are forward X, left/lateral Y and yaw in radians; the
trajectory is expressed in the **chunk-start ego frame**. These are planned poses
relative to the robot at the observation/trajectory origin, not global room
coordinates or measured target coordinates. They are already composed poses,
not ten raw independent delta transforms. Translation and frame conventions
must be retained through the adapter.

The response may also carry `stop`, nullable `visible`, source-correlated `seq`,
timing fields and pointing output supported by the checkpoint. Those are model/
server signals; they are not measured obstacle clearance, independently verified
target identity or proof that a motor command executed.

The waypoint rows do not themselves encode a universal execution timestamp.
Original clients use different execution policies. Preserve the selected
upstream policy's timing and units; do not arbitrarily divide every pose by a
new `dt` and call the result the original MPC behavior.

## 6. How the original robot stack executes the trajectory

The inspected original ROS2 path is:

```text
RGB camera → original LightNav server → robot-relative trajectory
                                      ↓
timestamped odometry → capture-time alignment → original CasADi MPC
                                                ↓
                                      velocity command → robot adapter
                                                ↓
                                      existing low-level locomotion
```

`vln_client` supplies the response/capture identity. `vln_mpc` looks up odometry
at capture time, transforms the trajectory into odom and follows a local
reference using a unicycle model. The inspected MPC interface specifies a
10 Hz controller, five-step MPC horizon and 0.1 s waypoint/controller time step.
These are the original stack's settings, not measured PuppyPi rates or limits.

Go2 and TRON1 adapters are included. They own arbitration, stop/watchdog and
platform command translation. The inspected MPC emits no velocity when disabled,
waiting on input, on stale odometry or after a solve failure. **Silence alone
does not stop a previously moving robot**: the receiving adapter/watchdog is
part of the original execution requirement.

Mode-specific stop behavior also needs review: the original MPC distinguishes
tracking from object navigation and does not treat every model stop flag the
same way. This cannot silently replace the app's explicit Stop/authority policy.
Never copy the upstream platform speed defaults into PuppyPi.

## 7. Does PuppyPi need model retraining?

**Retraining is not established as necessary. Start by evaluating the released
checkpoint unchanged.** The paper describes the same checkpoint deployed across
four physical embodiments without robot-specific model adaptation. Those
cross-embodiment rollouts are qualitative transfer evidence, not a controlled
PuppyPi benchmark or a guarantee that its low camera/gait distribution will work.

| Work item | Changes learned weights? | Required assessment |
| --- | --- | --- |
| PuppyPi velocity adapter and watchdog | No | Units, signs, feasible movement, Stop and authority |
| Camera calibration, capture/odom clock mapping | No | Real source and uncertainty, no invented state |
| MPC/platform limits and interface adaptation | No | Explicit configuration/method review and control tests |
| Fine-tuning the navigation policy | Yes | Only after genuine inference/integration and held-out failures justify it |
| Training a gait | Different learning problem | Not supplied by LightNav; not a default consequence of its waypoint output |

A future fine-tuning proposal must identify the actual upstream training code,
starting checkpoint, licensed dataset and split, objectives, compute and
evaluation. The training paper alone does not establish that a suitable public
training entry point has been acquired/executed. Do not train to hide an adapter,
timestamp or odometry defect. Adding mask-conditioned target designation is
another method change, not automatically solved by robot-specific fine-tuning.

## 8. Model release, resources and reproducibility

Public HF revision inspected:
`826dc5fbfa37afa8293d2e336d329b6ffc0bfb64`.
Its manifest lists a **9,695,744,034-byte** main BF16 tensor, plus the processor,
tokenizer, evaluation settings and RVQ assets. Only small JSON configurations
and public blob metadata were fetched. Large tensors/codebooks were not
downloaded or loaded; upstream-reported hashes are not local weight verification.

The pinned configuration guide estimates about **15 GB runtime VRAM** for the
released vLLM setup and recommends a **24 GB GPU**. This is upstream guidance,
not a measurement on this machine. It includes overhead beyond checkpoint bytes;
the utilization fraction alone is not a hard allocation cap in that setup.
No quantization, CPU backend qualification or smaller checkpoint has been
selected as an equivalent replacement.

Original inference setup uses a separate Python/CUDA environment; robot deployment
is a ROS2 workspace. For this project, keep model dependencies out of `.venv-dev`
and the camera/control process. No LightNav environment, server, Docker job or
GPU allocation was created by this documentation work. The previous short
SAM/Cutie GPU allowance is not a LightNav resource authorization.

Source/material/model metadata and hashes are in
[the acquisition record](research/2026-11-06-follow-sota/report.md) and
[source inventory](research/2026-11-06-follow-sota/source-inventory.json).
The [additional source inspection record](design/2026-11-06-following-methods/source-inspection.json)
hashes the decoder/protocol/MPC files read for this standalone document. Its
[schematic renderer](design/2026-11-06-following-methods/render_schematics.py)
creates authored PNG/SVG diagrams only; it does not run the model or controller.

## 9. Published results and their limits

LightNav v2 Table VIII reports monocular EVT-Bench success rates of **91.7% STT**
and **82.6% DT**. These are author-reported episode results, not object recognition
accuracy or project measurements. They do not qualify exact user-mask target
designation, arbitrary-object range, phone latency or physical PuppyPi operation.

USS is absent from that table. The shared benchmark name does not provide a
paired comparison; USS has different prompt/view configurations. Do not turn
the qualitative transfer videos or upstream rates into an expected PuppyPi FPS.

### 9.1 Real-time and out-of-view behavior are separate gates

The original [Jetson Thor deployment notes](https://github.com/lightorigins/LightNav-0/blob/3015508b70fb6e30bbd66701e94c9b916dcb8df8/docs/JETSON_THOR.md)
report BF16 server-step median 268 ms (3.7 Hz) in a short replay, and a separate
LLM-only FP8 closed-loop rate of 4.5–4.8 Hz on LimX/Thor. These are upstream
measurements on that hardware/configuration, not our host or phone latency.
The quantized profile is not selected for PuppyPi. Do not compare this full-loop
rate directly against USS's RTX 4090 model-only FPS or substitute it for the
unchanged required profile's performance gate.

The protocol can expose nullable target visibility and keeps visual history.
Those mechanisms do not prove measured target location outside the field of
view, correct loss detection, long-gap same-person recognition or a qualified
search/recovery behavior. A dedicated paired re-entry evaluation was not verified.

In the pinned original `vln_mpc/mpc_node.py`, `parse_vln_response` validates the
`visible` field's type but does not return it to the MPC path; the inspected
`_block_reason` does not gate on target visibility. `stop` handling is also task-
mode-specific. This is a scoped source observation, not proof of a vendor bug
or a complete audit of all upstream safety behavior. A visibility signal alone
cannot be advertised as automatic stop-on-loss. New PuppyPi recovery authority
and its evaluation require explicit design approval.

Separate tests must cover short edge-of-image exits, temporary occlusion,
re-entry among similar people, long absence and clock/frame failure. Score false
visibility, target switches, loss-to-zero time and reacquisition time separately.
The existing app does not provide autonomous Follow/reacquisition merely because
the original model has temporal context.

## 10. Fit to the existing app: explicit missing links

| Existing requirement | Current fit | Unresolved gap |
| --- | --- | --- |
| One RGB camera | Matches model observation modality | Timing, camera/gait domain transfer and source-age qualification |
| Select the exact object by mask | Does not match inspected request interface | Need an approved genuine target-binding method; no text guess or forced target slot |
| Follow controller | Original stack exists | ROS2 integration, capture-aligned odometry and tested motion adapter |
| Current ROS1/Gazebo app | Not a drop-in deployment | Explicit bridge/migration decision; no renderer/controller substitute |
| Phone monitoring/Stop | Existing app concepts can be reused | New exclusive Follow owner, background/takeover policy and real-phone acceptance |
| No external room world model | Compatible with model input | Does not remove odometry or task/execution dependencies |

The current Gazebo ModelStates observer is diagnostic/evaluator evidence. It
must not supply a hidden perfect odometry/control input. Commanded velocity
integrated over time is not automatically measured robot motion. An actual
pose/odometry implementation must be selected and validated if this stack is used.

## 11. Proposed execution and acceptance sequence

1. Freeze original source/checkpoint/config/environment identities and an explicit
   GPU budget. Inspect the original supported example and its dependencies.
2. Run the original offline video prediction with author and disclosed Gazebo
   inputs, without motion. Save raw predictions, timings and failures.
3. Compare the original example and project adapter on paired inputs. Verify
   decoder poses, units, source ordering, null visibility, restart and missing assets.
4. Run the original supported simulator benchmark before presenting model
   quality. A video with drawn waypoints is not closed-loop following.
5. Select target designation, odometry and robot execution method. Review any
   algorithm/policy change before changing stationary tracking/motion exclusion.
6. Dry-run the actual app path, then isolated native Gazebo trials with measured
   source-to-plan/admission/ACK/motion chains, overload, Stop and takeover faults.
7. Qualify the real phone and physical PuppyPi separately. Keep the full feature
   OPEN until its required method, identity, timing and motion gates pass.

Original CLI names `lightnav-predict`, `lightnav-serve` and `lightnav-ws-client`
were read in upstream documentation; **they were not executed here**. There is
no supported PuppyPi `make lightnav-*` command or completed integration to claim.

## 12. Current evidence verdict

| Evidence dimension | State |
| --- | --- |
| Paper/material acquisition | Done; local receipts preserved |
| Original source acquisition/inspection | Done at recorded pin |
| Public model release metadata | Verified; small configs fetched |
| Large weight contents / real loading | Unverified / not run |
| Original inference / benchmark | Not run |
| PuppyPi adapter / exact-mask Follow | Not implemented |
| Application, phone or physical quality | Unverified |

This document does not change the [Follow proposal](57-selected-object-following-proposal.md)
or authorize motion, deployment, fine-tuning or a new GPU job. The user's current
documentation changes remain uncommitted for a later coherent batch.
