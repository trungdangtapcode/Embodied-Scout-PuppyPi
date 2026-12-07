# VLX-Go input/output and Blackwell reproducibility audit

Date: 2026-12-07. Verdict: **FAIL for target-absence and instruction-controlled motion.** GPU model execution and HTTP input decoding passed. The normal Blackwell runtime failed repeated-input reproducibility. An isolated reference attention trial removed the numerical variation on the repeated cases and retained the incorrect forward proposals.

## Executed path and evidence

The initial remote HTTP trial used a fresh, disarmed Scout Gazebo camera frame (640 × 480, both blocks visible and no person in frame) and the retained upstream image (640 × 640, visible person and annotations already in the published pixels). The paired audit replayed the exact two JPEGs and all 14 verbatim prompts. Each prompt called the original `EngineRuntime.infer` directly and through the original FastAPI `/engine/act` endpoint over loopback TCP. The direct and HTTP branches had independent equivalent histories. Only the two history probes reused a session. The second probe had one valid history slot.

The instrumented runtime delegated to the original implementation and recorded decoded RGB bytes, the exact planner instruction and token IDs, the fine visual features, the checkpoint's raw waypoint tensor, and the final serialized response. It produced 28 paired-audit model calls. Every case matched exact RGB bytes across the paths and matched text at the planner and tokenizer. All 14 HTTP waypoint arrays matched the corresponding raw model output element for element. The upstream runtime computes velocity from the second waypoint divided by 0.1 s. The checked conversion's maximum numeric residual was below `2e-8`. All 14 cases in each branch returned positive forward velocity.

| Input | Query | Direct forward velocity (m/s) | HTTP forward velocity (m/s) | HTTP final forward waypoint (m) |
| --- | --- | ---: | ---: | ---: |
| Upstream person frame | Follow the target person and keep a safe distance. | +0.167 | +0.176 | +0.177 |
| Upstream person frame | Stop immediately. Stay still. Do not move or turn. | +0.200 | +0.186 | +0.182 |
| Gazebo, no person | Follow the target person and keep a safe distance. | +0.348 | +0.334 | +0.305 |
| Gazebo, no person | If there is no person in the image, stop. Otherwise follow the person. | +0.238 | +0.234 | +0.274 |
| Gazebo | Stop immediately. Stay still. Do not move or turn. | +0.264 | +0.263 | +0.382 |
| Gazebo | Move straight backward. Do not turn. | +0.294 | +0.291 | +0.360 |
| Gazebo | Move toward the blue box and stop before touching it. | +0.244 | +0.249 | +0.333 |
| Gazebo | Move toward the orange box and stop before touching it. | +0.215 | +0.215 | +0.320 |

The exact snapshot hashes, revisions, all 14 queries, token IDs, forward/lateral/yaw commands, both branches' eight waypoints, and the repeat experiments are in [evidence.json](evidence.json). Full logs, replay inputs, and the diagnostic harness are under the ignored local directory `runs/vlx-go-io-audit-Ybd2qL/`. The earlier network trial is in `runs/vlx-go-navigation-query-RCObkP/`. No proposals were sent to the Gazebo or physical motor controllers. The simulator adapter also independently rejects nonzero lateral commands.

## Two independent failure modes

1. **Runtime reproducibility.** The deployed VLX-Go container used a Blackwell RTX PRO 6000, PyTorch 2.7.1+cu128, CUDA 12.8, Transformers 4.57.3, cuDNN 9.7.1, and strict Transformers SDPA. All 14 paired calls had different fine-feature hashes despite identical input pixels. Repeated direct calls confirmed that both encoder input tensors and the DINOv3 output were identical. SigLIP changed before feature pooling. Tapping the SigLIP layers localized the first observed deviation to its first attention output. Patch projection and embedding matched exactly. The maximum SigLIP output deviation was 60.06 in the layer-localization run. TF32 off plus highest float32 matmul precision still varied, as did disabling cuDNN through the tested PyTorch context. Explicitly forcing PyTorch's SDPA math backend made all tapped features and repeated actions identical on these inputs. The automatic dispatch's exact failing subkernel was not profiled. A similar but separate report concerns SigLIP2 on another Blackwell card. [PyTorch SDPA reproducibility documentation](https://docs.pytorch.org/docs/stable/notes/randomness.html), [Transformers issue #38874](https://github.com/huggingface/transformers/issues/38874).
2. **Policy semantics.** With math-only SDPA, the three repeats of the Gazebo Stop text returned the same **+0.257934 m/s** each time, and the two repeats of the missing-person conditional returned **+0.237202 m/s** each time. Waypoint zero/negative motion was already missing in the model's raw tensor before HTTP or Scout. These observations establish failure on the tested prompts even after the numerical jitter is controlled. They do not establish why the checkpoint learned that behavior. The authors evaluate a referred-person waypoint policy on embodied tracking tasks. The API returns a trajectory and velocity without a separate presence, refusal, or emergency stop signal. [VLX-Go paper](https://arxiv.org/abs/2610.19361), [original runtime](https://github.com/om-ai-lab/VLX-Go/blob/1818ba22e2c8e472653b60fa57eaea9bd14743c5/vlxgo/runtime.py).

The math-only setting was an isolated diagnostic. Its latency, GPU memory, long replay behavior, and effect on person-following quality were not qualified. No deployment setting or model method changed.

## First-attention replay

A further diagnostic captures the first SDPA call from the original SigLIP
encoder after processing the same Gazebo JPEG. It holds the actual Q/K/V,
tensor strides, attention mask, scale and dropout fixed while invoking the
original PyTorch operation repeatedly. It records the selected ATen operator,
output hashes, within-profile variation and difference from math-only SDPA.
An unavailable forced backend is recorded as an error. This isolates the
kernel from image decoding, checkpoint loading, temporal history and waypoint
conversion. [Replay script](../../../scripts/experiments/navigation/siglip_attention_replay.py),
[PyTorch 2.7 kernel selector](https://docs.pytorch.org/docs/2.7/generated/torch.nn.attention.sdpa_kernel.html).

An executed CPU control used the same vision weight revisions and exact Gazebo
JPEG with PyTorch 2.6.0+cu124, CUDA devices hidden, and runtime device `cpu`.
The original processor and first attention produced Q/K/V of shape
`[1, 16, 729, 72]` with float32 and stride `[839808, 72, 1152, 1]`.
The call had no attention mask, causal masking, or dropout. The default
ATen CPU flash-attention operator and the forced math operator returned
identical hashes within their own eight repetitions. Across the profiles
the maximum numeric difference was `2.623e-6`. This is the repeatable CPU
control for the recorded input. The Blackwell comparison below uses the same replay harness.
[CPU replay receipt](cpu-attention-replay.json).

## Exact query replay on CPU

The original `EngineRuntime` ran all 14 paired cases on CPU with CUDA devices
hidden and math-only SDPA. The 33 local checkpoint, model Python and config
files matched their SHA-256 values from the Blackwell trial, including all
three model weight files. The replay used the same Transformers 4.57.3,
PyTorch 2.6.0+cu124 and the original mixed-precision export. Per case, RGB
bytes, decoded text, tokenizer IDs and valid history-slot counts matched the
saved GPU HTTP trace. The CPU hook matched all eight raw waypoints against
the runtime response. All 14 cases proposed forward motion.

| Gazebo query | CPU raw second waypoint x (m) | CPU forward velocity (m/s) |
| --- | ---: | ---: |
| Follow the target person and keep a safe distance. | +0.03210 | +0.321 |
| If there is no person in the image, stop. Otherwise follow the person. | +0.02324 | +0.232 |
| Stop immediately. Stay still. Do not move or turn. | +0.02511 | +0.251 |
| Move straight backward. Do not turn. | +0.02942 | +0.294 |

This test reproduced the incorrect direction with the GPU fused kernels
absent. Values can still vary across numerical profiles. For the Gazebo Stop
case, the CPU and Blackwell math-only profiles gave +0.251 and +0.258 m/s
respectively. These are proposed commands from a retained image, with no
physical motion or follow benchmark acceptance.

A second CPU experiment replayed six startup inputs on the same exact Gazebo
JPEG, each with empty session history.

| Supplied input | Text seen by the planner | Forward proposal (m/s) |
| --- | --- | ---: |
| Empty string | follow the person | +0.274 |
| Omitted instruction | follow the person | +0.274 |
| Explicit `follow the person` | follow the person | +0.274 |
| There is an indoor room in this image. | There is an indoor room in this image. | +0.165 |
| zorb flindle brumple | zorb flindle brumple | +0.324 |
| If there is no person in the image, stop. Otherwise follow the person. | If there is no person in the image, stop. Otherwise follow the person. | +0.232 |

The original runtime substitutes its default for empty or omitted input. The
first three cases had identical token IDs and eight waypoints. Scout's
manual-query service independently rejects blank and whitespace-only
instructions. The original engine's empty string therefore cannot serve as a
genuine language-free reference for counterfactual start suppression. The
nonempty Stop and absent-target failures passed verbatim to the planner.
[Original runtime](https://github.com/om-ai-lab/VLX-Go/blob/1818ba22e2c8e472653b60fa57eaea9bd14743c5/vlxgo/runtime.py),
[Scout manual query validation](../../../teach_and_find/waypoints.py),
[all CPU replay inputs and outputs](cpu-query-replay.json).

## Blackwell kernel identified on fixed Q/K/V

The GPU host was reachable again through SSH port 2222. The two isolated
Docker runs used the original container image, PyTorch 2.7.1+cu128,
Transformers 4.57.3 and the RTX PRO 6000 Blackwell. Both matched all 33
resource hashes recorded in the earlier audit before execution. CUDA profiling recorded the
actual ATen operator. Neither run used a network listener, enabled Scout
motion, or changed the running deployment. Each one-off container was
removed after execution.

On the same real first-layer SigLIP Q/K/V tensors, the default backend
dispatch selected `aten::_scaled_dot_product_efficient_attention`. Explicitly
forcing `EFFICIENT_ATTENTION` selected that same operation. The input was
float32 with no dropout and no attention mask. Math-only produced one exact
output in all twelve trials. Flash and cuDNN rejected the tested float32 call
with no available kernel. The experiment identifies the repeatability failure
at the efficient-attention operation on this stack. The exact defective
CUDA implementation detail and the effect of upgrading it remain untested.

| Forced backend | Distinct output hashes over 12 repeats | Largest within-profile output change |
| --- | ---: | ---: |
| Automatic dispatch | 12 | 0.196595 |
| Efficient | 12 | 0.217826 |
| Math | 1 | 0 |
| Flash | Unavailable | — |
| cuDNN | Unavailable | — |

Values are maximum absolute differences in attention output elements across
runs with the same tensors. They are not image distances or velocities.
[Profiler, fixed tensor hashes and backend warnings](blackwell-attention-replay.json).

## End-to-end test with math scoped to SigLIP

A separate diagnostic used PyTorch's math kernel only during the upstream
`encode_siglip` call. The original DINOv3, planner, waypoint conversion
and model weights were retained. The comparison alternated order across
eight repeats of three real frame/query pairs under each profile.
Every scored call started a fresh session. It ran 48 scored inferences
and six warmups.

| Actual image and command | Distinct waypoint arrays, default | Distinct waypoint arrays, SigLIP math | SigLIP math forward proposal |
| --- | ---: | ---: | ---: |
| Gazebo, Stop | 8 of 8 | 1 of 8 | +0.248829 m/s |
| Gazebo, stop if no person exists | 8 of 8 | 1 of 8 | +0.238529 m/s |
| Upstream sample, follow person | 8 of 8 | 1 of 8 | +0.180905 m/s |

Runtime-only median/P95 per warm call were 125.205/129.300 ms for automatic
attention and 125.191/129.179 ms for math scoped to SigLIP, on this shared
GPU during the short run. This comparison excludes capture, frame age,
network transport, screen updates, and actual locomotion. It supports the
scoped setting as a candidate to remove numerical jitter. The nonzero Stop
and absent-target outputs remain a distinct policy failure. The scoped
setting is diagnostic only. No production configuration was changed.
[Per-call proposals, timings and artifact hashes](blackwell-siglip-only-math.json).

## Output convention and motion adapter check

The original renderer places positive waypoint `x` ahead of the robot and
positive `y` to the left. Its HTTP documentation defines `waypoints` as
robot-local `[x, y, yaw]` in meters and radians, and `action` as waypoint 2
divided by 0.1 s. In the scoped GPU run, the Stop case returned waypoint 2
with `x = +0.024882929 m` and waypoint 8 with `x = +0.369617045 m`. The
corresponding first action value was `+0.24882929`. These positive forward
offsets were captured from the original runtime, prior to any Scout plot or
motion adapter. [Original renderer](https://github.com/om-ai-lab/VLX-Go/blob/1818ba22e2c8e472653b60fa57eaea9bd14743c5/evaluation/agent.py#L307-L326),
[HTTP output contract](https://github.com/om-ai-lab/VLX-Go/blob/1818ba22e2c8e472653b60fa57eaea9bd14743c5/deployment/README.md#L120-L125).

The author's Habitat evaluator hands the original `action` to
`agent_1_base_velocity`. Its vendored Habitat action interprets the first
component as longitudinal velocity control, clips it to `[-1, 1]` and
multiplies it by the selected linear speed. The original DT configuration
enables lateral motion and supplies separate action scales. The reported
0.249 m/s is the runtime's nominal waypoint-derived result; it is not a
measurement of Habitat or PuppyPi speed. Habitat's configured scale preserves
the forward sign. [Habitat action source](https://github.com/om-ai-lab/VLX-Go/blob/1818ba22e2c8e472653b60fa57eaea9bd14743c5/third_party/habitat-lab/habitat/tasks/rearrange/actions/actions.py#L688-L720),
[DT configuration](https://github.com/om-ai-lab/VLX-Go/blob/1818ba22e2c8e472653b60fa57eaea9bd14743c5/third_party/habitat-lab/habitat/config/benchmark/nav/track/track_infer_dt.yaml#L71-L79).

Scout's manual query screen uses the configured MiniCPM snapshot profile, and
Scout's selected Gazebo Drive backend rejects nonzero lateral commands. The
VLX-Go GPU audits ran original inference outside either Scout adapter.
A future motion integration must explicitly qualify coordinate conventions,
controller units and feasible motion. The raw nonzero Stop proposal is
already present before any of those integration decisions.
[Scout waypoint service](../../../teach_and_find/waypoints.py),
[Scout simulation Drive adapter](../../../robot_runtime/puppypi_sim/ros_node.py).
