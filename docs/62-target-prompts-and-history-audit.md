# MiniCPM/VLX-Go: target-prompt support and exact history semantics

Date: **2026-11-07**. Scope: the pinned public task checkpoints and original
inference/evaluation paths inspected here. **Static source inspection plus one
isolated schema diagnostic; no model loading/inference or app integration.**
This resolves the earlier ambiguous wording “box/mask interface not verified.”

## 1. Target-input verdict

**Neither inspected release supports an operator point/box/segmentation mask as
a native target-conditioning input.** Both designate the target using text in
the supported RGB/history pipeline. This is a finding about these releases and
paths, not a theorem that their architectures could never be modified/trained
for other prompts or that no future checkpoint can add them.

| Required target interface | MiniCPM released profile | VLX-Go released profile |
| --- | --- | --- |
| RGB + explicit language instruction | Supported by original code; not executed here | Supported by original code; not executed here |
| Initial point identifying a particular person | Not a native input in inspected path | Not a native input in inspected path |
| Initial box identifying a particular person | Not a native input in inspected path | Not a native input in inspected path |
| Initial SAM/Cutie mask identifying a particular person | Not a native input in inspected path | Not a native input in inspected path |
| Separate target-reference image/crop channel | No supported separate target-reference channel found in these entry points | No supported separate target-reference channel found in these entry points |

The exact selected-instance requirement **“approve mask A, then follow that A”**
therefore remains **FAIL for direct use of these two released interfaces**.
Source inspection establishes the missing interface; an inference experiment is
still required to establish any separately agreed language-follow capability.

## 2. Trace through original code, not an API guess

### MiniCPM-RobotTrack

Original source pin: `f666593066641d2c0cef06bc17bfb1e954547674`.
Task snapshot: `80d32d0b091c3b340a1e4a6c78d441e8af19590e`.

1. Original `/eval_dual` decodes the scene image and forwards the instruction/reset
   through `_run_eval_predecoded` to `agent.step(image_np, instruction)`.
2. `MiniCPMRobotTrackRealworldAgent.step` encodes that image, constructs the
   original feature history, tokenizes text and invokes the trained HF model.
3. The actual snapshot's `MiniCPMRobotTrackModel.forward` accepts text IDs,
   coarse/fine visual tokens and their time indices, optional text attention,
   and training-label/loss arguments. It accepts no `box`, `bbox`, `point`,
   target-reference channel or spatial segmentation prompt.
4. `_build_sequence` builds text/history/current/control-query tokens without a
   target-region-conditioning stage. Its output produces the robot trajectory.
5. The inspected original Habitat policy likewise receives RGB/instruction and
   calls the same HF token interfaces, rather than supplying a hidden target box.

The checkpoint's **`valid_mask` is used only inside `if labels is not None`**
to weight trajectory regression error. With ordinary label-free inference it
does not enter the trajectory computation. It is not a SAM mask, ROI, initial
target designation or instruction telling the robot which person to follow.

Original sources:
[agent/server](https://github.com/OpenBMB/MiniCPM-Robot/blob/f666593066641d2c0cef06bc17bfb1e954547674/MiniCPM-RobotTrack/realworld/sample/http_minicpm_robot_track_server.py),
[actual checkpoint model code](https://huggingface.co/openbmb/MiniCPM-RobotTrack/blob/80d32d0b091c3b340a1e4a6c78d441e8af19590e/modeling_robottrack.py),
[original evaluation policy](https://github.com/OpenBMB/MiniCPM-Robot/blob/f666593066641d2c0cef06bc17bfb1e954547674/MiniCPM-RobotTrack/minicpm_robot_track/evaluation/policy.py).

### VLX-Go

Original source pin: `1818ba22e2c8e472653b60fa57eaea9bd14743c5`.
Task snapshot: `c4a5b311200a0ceafb7b2061e8ae33705ab0bce7`.

1. `QueryBody` in the original HTTP service declares `id`, `image`, `instruction`.
2. The service decodes RGB and calls `EngineRuntime.infer(id, rgb, instruction)`.
3. Runtime calls the original encoder/history builder and invokes the released
   `VlxgoForWaypoint.forward` with visual tokens, text and history validity.
4. `build_visual_prefix` combines text and scene features; it has no initial
   point, target box/mask or separate reference-image condition.
5. Original evaluation `WaypointAgent.act` also calls the same runtime from RGB
   and instruction. Although its method has a legacy `detector` argument, the
   inspected act path does not feed it into `runtime.infer`.

**Actual limited diagnostic:** the exact original `QueryBody` class was extracted
with Python AST and evaluated with host Pydantic **2.14.2**, without importing
the server/model. Submitting extra `box` and `mask` fields retained only
`id/image/instruction`; both extra fields were discarded. This is a schema-only
diagnostic, not a running-service or inference result. An accepted JSON request
does not consequently establish spatial target conditioning.

`history_valid_mask` has shape `[batch, history_slots]`; it tells attention
which historical slots contain real features. It is not a pixel mask.
`attention_mask` marks tokens. The config's `use_indicator` changes output
dimensionality, not the input into a point prompt. The released config sets it
false, and the inspected deployment agent rejects indicator mode. Changing a
flag is not a released spatial-prompt policy/checkpoint.

Original sources:
[HTTP schema/service](https://github.com/om-ai-lab/VLX-Go/blob/1818ba22e2c8e472653b60fa57eaea9bd14743c5/deployment/engine_server.py),
[runtime](https://github.com/om-ai-lab/VLX-Go/blob/1818ba22e2c8e472653b60fa57eaea9bd14743c5/vlxgo/runtime.py),
[actual checkpoint model](https://huggingface.co/omlab/VLX-Go-1.0/blob/c4a5b311200a0ceafb7b2061e8ae33705ab0bce7/modeling_vlxgo.py),
[prefix builder](https://huggingface.co/omlab/VLX-Go-1.0/blob/c4a5b311200a0ceafb7b2061e8ae33705ab0bce7/multimodal_inputs.py).

### What does not establish native box/mask support

Drawing a rectangle onto RGB, blacking out background, cropping the whole scene,
converting a selected mask into text or inserting saved target embeddings would
change the input/task or add a custom target-binding method. Matching tensor
dimensions does not establish matching meaning. Such a new method needs source,
design agreement and quality evaluation; it is not unchanged original inference.
In particular, removing background can also remove obstacle information.

This investigation did not implement any such modification. There is no new
paper/repository integration, retraining, target-selection fallback or UI feature.

## 3. What history contains

Let `Ii` be source image i admitted to the model, in chronological order.
The original DINOv3/SigLIP encoders create visual feature vectors from that image:

- `ci`: four pooled/coarse visual vectors, conceptually a 2×2 spatial grid.
- `fi`: 64 finer visual vectors, conceptually an 8×8 grid.
- Each concatenated visual feature has 1536 components in these profiles.

At a prediction, the model receives **31 coarse slots × 4 = 124 coarse vectors**
and **64 current fine vectors**: 188 visual vectors, before text, temporal-marker
and control-query tokens. The 31-slot window stores features, not 31 full videos
or a separate neural model per frame. Past/current context lets the learned
policy use appearance and motion changes across observations; no guaranteed
identity persistence or occlusion recovery follows from the window size.

Previously admitted coarse features are retained. Original runtime need not
rerun the image encoders on all 31 old images for every decision; however, the
transformer still processes the assembled context, and both inspected policy
forwards use `use_cache=False`. This is not a claim of a persistent chat-style
LLM KV cache or a measured latency reduction.

![Authored source interpretation of both history contracts; not inference](design/2026-11-07-target-history/history-windows.png)

Reproducible [renderer](design/2026-11-07-target-history/render_history_windows.py)
and [SVG](design/2026-11-07-target-history/history-windows.svg). This figure uses
mathematical source labels, not any user screenshot or generated model output.

## 4. Startup and sliding windows, step by step

Notation `c0 × 30` means repeat the **feature** from image 0 thirty times.
`empty × 30` means zero-valued slots marked invalid, not black camera images.

| Current source | MiniCPM coarse input | VLX-Go coarse input | Current fine input for both |
| --- | --- | --- | --- |
| `I0` | `[c0 × 31]` | `[empty × 31]`, validity false | `f0` |
| `I1` | `[c0 × 30, c1]` | `[empty × 30, c0]` | `f1` |
| `I2` | `[c0 × 29, c1, c2]` | `[empty × 29, c0, c1]` | `f2` |
| `I31` | `[c1, c2, ..., c31]` | `[c0, c1, ..., c30]` | `f31` |

**MiniCPM:** append current coarse features before inference; pad missing slots
with repeats of the first feature. Current source contributes both its coarse
and fine representations. At `I31`, `c0` has fallen out of the deque. Padding
does not mean that 31 distinct observations have already arrived. After an
inference exception, history may already have changed.

**VLX-Go:** infer using past-only coarse history and current fine features.
Zero-fill/right-align missing slots and mask them. Append current coarse
features after a finite, correctly shaped prediction succeeds. At `I31`, the
coarse window still contains `c0`; after success it becomes `[c1,...,c31]` for
the next request. Do not describe that append as preceding the current prediction.

**Both can form a prediction from `I0`; there is no source-code requirement to
wait for 31 distinct images.** Actual loading/warmup/service time was not measured
here. Whether either startup strategy is better requires paired quality tests;
one cannot be replaced with the other and called the same original method.

## 5. Frame count, clocks, overload and memory are different concerns

The temporal indices are **relative slots**, not capture timestamps in seconds.
They do not by themselves tell the policy the camera/network's actual frame rate.
If admitted observations were uniformly sampled at 5 Hz and the window were
full, MiniCPM's oldest coarse-to-current span would be 30/5 = **6.0 s**; VLX-Go's
oldest past coarse-to-current span would be 31/5 = **6.2 s**. This is conditional
arithmetic, not an achieved FPS, required rate or validated sampling contract.
Actual irregular sampling and dropped frames change those durations.

A 30 FPS camera does not establish a 30 FPS history when model admission uses
fewer observations. Preserve actual source IDs/timestamps, distinguish admission
from processing and validate the temporal sampling method. Never fabricate new
evidence IDs for repeated reads of one source or use initialization padding as
additional camera observations.

**History is not an inference backlog.** Cached coarse features are context for
the current decision; they are not older frames waiting for 31 separate model
calls. Both original deques have finite length. That does not bound external
HTTP request queues: a shared model lock can still accumulate callers. A future
live app needs separately bounded admission/backpressure, source age and expiry.
Neither model's 31-slot history solves that application scheduling problem.
Freshness of the current image/action is distinct from the deliberately older
context window; historical features must not be presented as current measurements.

Episode/session reset clears local feature history. Reusing it across a changed
target, instruction, camera/session or restarted authority requires an explicit
reviewed contract; it is not automatic same-instance tracking. This local window
is not the app's durable Room Memory or a room map. Long-term out-of-view recovery
and stop-on-target-loss remain unqualified.

## 6. Evidence and application disposition

[Inspection report and inventory](research/2026-11-07-target-interface-history/report.md)
preserve exact original signatures, source pins/hashes and the limited schema
diagnostic. No image/model input was decoded for inference. Existing worker,
phone app, APK, Library, motion guard and API behavior were not modified.

For implementation selection, use the precise disclosure **“language-conditioned
following; native box/mask target designation unsupported in the inspected
release.”** The old “not verified” wording is superseded for these two profiles.
Any newly released spatial-prompt checkpoint requires its own source/example and
quality evidence. Do not retrofit paper claims or silently route mask selection
to one of these text-only inputs.
A future project adapter should reject an unsupported prompt kind explicitly,
rather than accepting a region field that the original model never consumes.

The user's subsequent [region-description bridge proposal](63-region-description-to-waypoints-proposal.md)
is a separately investigated way to produce text for these native language
interfaces. It can be composed at the interface level; it does not turn the
original waypoint checkpoints into native mask-input models or establish that
a generated description preserves the exact selected instance.
