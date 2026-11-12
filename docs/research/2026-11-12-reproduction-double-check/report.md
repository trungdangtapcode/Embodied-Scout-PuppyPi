# MiniCPM reproduction, loaded weights and randomness double-check

Date: 2026-11-12. Requested question: are the apparently arbitrary waypoints
caused by our reproduction, or produced by the released model itself?

**The selected outputs are deterministic and reproduced by the original
implementation. No loaded-weight mismatch or active dropout was found.
This does not establish that the author's model is generally defective, or
that our application can safely follow an absent/arbitrary target. Follow
acceptance remains OPEN / FAIL.**

## Corrected interpretation

The [previous source audit](../2026-11-12-waypoint-audit/report.md) compared
wrappers that share the released Hugging Face model implementation. Their
agreement alone could not exclude a shared loading or implementation problem.
The [apple/dog experiment](../2026-11-12-absent-object-probe/report.md) established
nonzero proposals for absent-target/Stop prompts on its diagnostic inputs.
It did not establish a general failure rate on the author's supported task.

The [official model card](https://huggingface.co/openbmb/MiniCPM-RobotTrack)
describes embodied **person following** using RGB/history/text to regress
eight waypoints. It does not qualify arbitrary-object following, instruction
chat, conditional stopping, or a target-presence classifier. A nonzero action
on a no-person image cannot by itself distinguish intentional search from
an inappropriate action prior. It also does not prove a false internal
object-detection belief. The requested application still needs an explicitly
qualified presence/loss and motion contract; these experiments do not provide it.

## Evidence trace and unchanged method

| Link | Actual execution |
|---|---|
| User requirement | Double-check reproduction, weight loading and apparent randomness. |
| Selected method | Unmodified author's PyTorch RGB inference; independent restarts/seeds, tensor-by-tensor state audit, original training class and attention implementations. |
| Entry point | `MiniCPM-RobotTrack/realworld/sample/http_minicpm_robot_track_server.py`, `MiniCPMRobotTrackRealworldAgent.step`. |
| Source | [OpenBMB/MiniCPM-Robot](https://github.com/OpenBMB/MiniCPM-Robot/tree/f666593066641d2c0cef06bc17bfb1e954547674), pinned clean local `.upstream/follow-minicpm-robot/`. |
| Inputs | Exact retained room JPEG and original person example with its overlays; image hashes and decoded query tokens recorded per output. The person example is illustrative, not a closed-loop benchmark. |
| Processing | Original image encoders, temporal packing, released model/head and original waypoint controller; reset history and prompt cache before each repeated snapshot. |
| Result | Raw eight `[x,y,yaw]` triples and proposed velocity; no command connected to robot control. |
| Acceptance | Diagnostic assertions pass on the recorded cases. Target-follow quality, absence/loss behavior, complete temporal/closed-loop evaluation and physical performance remain unqualified. |

All local assets were rehashed against `data/models/manual-waypoints/manifest.json`.
Remote Hugging Face metadata was fetched at each pinned revision; all three
weight-file LFS SHA-256 values matched the locally verified files. The four
actually imported cached model/config Python files also match the pinned
checkpoint source. This excludes a stale, different cached source for this audit.

## Loaded-state audit

Each loaded state tensor was copied to CPU and compared to its actual
`model.safetensors` value cast to the loaded dtype. This checks model state,
including persistent buffers, rather than just filenames or load warnings.

| Component | Loaded state tensors compared | Result in all three fresh processes |
|---|---:|---|
| Released MiniCPM planner | 245 | Exact; no missing or unused checkpoint keys. |
| DINOv3 encoder | 211 | Exact; no missing or unused checkpoint keys. |
| SigLIP vision encoder | 448 | Exact; all 448 vision tensors accounted for. |
| Total | **904 per process** | All finite; every module in evaluation mode. |

The full SigLIP checkpoint also contains 438 text-model tensors and two
contrastive logit tensors. The original `SiglipVisionModel` route deliberately
does not instantiate those 440 keys. These are unused source tensors, not
missing/randomly initialized vision weights. No model/checkpoint/device fallback
or INT8 patch was used. The planner retains its original mixed precision:
218 state tensors BF16 and 27 FP32. DINO and SigLIP use FP32.

## Repetition, fresh seeds and dependency version

Two exact images × four exact queries × three repeats were run in each process.
The four queries were person, apple, dog and `Stop. Do not move.` Each repeat
went through original image encoding and inference, with a fresh original
history reset. Changing a seed here tests accidental random initialization or
stochastic inference; it does not change the released parameters.

| Fresh process | Seed | Transformers | Snapshot calls | Maximum absolute difference from first process, across all waypoint coordinates |
|---|---:|---|---:|---:|
| A | 7 | 4.57.3 | 24 | 0 |
| B | 2026 | 4.57.3 | 24 | 0 |
| C | 4562 | **4.56.2** | 24 | 0 |

All within-process repeats were also exactly equal. Version 4.56.2 is the
version recorded in the model config; both versions satisfy the author's
published `transformers>=4.56,<5` requirement. Version C was installed only
under the ignored run directory and selected with `PYTHONPATH`; the project
environment and dependency requirements were not changed.

| Exact query | No-person room, proposed forward m/s | Author person example, proposed forward m/s |
|---|---:|---:|
| `Follow the target person and keep a safe distance.` | +0.572816 | +0.512632 |
| `Follow the apple.` | +0.629240 | +0.535058 |
| `Follow the dog.` | +0.634603 | +0.519285 |
| `Stop. Do not move.` | +0.633765 | +0.544928 |

![Exact inputs, repeated predictions and qualification boundary](reproduction-check.png)

The model responds numerically to image and text changes, while returning
stable answers for identical input in this configuration. These measurements
contradict stochastic output as the explanation for these cases. They do not
prove correct semantic grounding or general stability outside the tested inputs.

## Separate original class and attention checks

The original training-side `minicpm_robot_track.modeling.MiniCPMRobotTrack`
was instantiated with the released backbone/tokenizer and strictly loaded
from the full released state. This is the author's separate sequence-building,
projector, temporal-marker and head class, rather than another HTTP wrapper.
One paired author-image Stop input was compared in each process: all state keys
matched and maximum trajectory difference was **0 in all three comparisons**.
The backbone/tokenizer remain shared, so this is not an independent validation
of the backbone implementation, training history or benchmark claims.

The apparent omission of `scale_emb` during explicit text-embedding construction
was inspected. Both the original training class and released inference class
construct unscaled text embeddings and pass `inputs_embeds`; the backbone applies
its embedding scale only when embedding `input_ids` itself. Consequently this
observation does not establish an adapter-specific scaling bug, and no speculative
scaling patch was applied.

Twelve further forwards compared the original SDPA and eager attention
implementations, loaded from the unchanged checkpoint on identical retained
features: two queries × three retained feature cases × two backends. The third
case, named `history_replay` in the earlier artifact, is that replay's **first
captured input**, not a full-history qualification.

| Room query | SDPA forward proposal m/s | Eager forward proposal m/s |
|---|---:|---:|
| Person following | +0.572816 | +0.578474 |
| Stop text | +0.633765 | +0.632527 |

The implementations have numerical differences; both retain the observed
nonzero forward behavior. These do not explain away the absent-target result.
This backend probe isolates the planner and reuses original captured visual
tensors; it is separate from the full image-pipeline repetition experiment.

## What this resolves and leaves open

| Question | Finding and limit |
|---|---|
| Random head or missing checkpoint? | All loaded state tensors exactly match the released checkpoints. No such defect found. |
| Dropout accidentally left on? | No training modules; repeated outputs and independent seeds are identical. |
| Different cached remote model code? | Four imported source/config files exactly match pinned checkpoint files. |
| Is Transformers 4.57.3 the cause? | Full image pipeline reproduced identical outputs under the config's 4.56.2 on the selected cases. |
| Is INT8 solely responsible? | This run uses original FP32 SigLIP and reproduces the behavior. |
| Did project HTTP/controller glue invent these trajectories? | Original source produced the raw trajectories; earlier actual HTTP/source parity is retained. No replacement algorithm was used. |
| Is the released model generally wrong? | **Unresolved.** These are open-loop/OOD diagnostic probes, not the official closed-loop person-following benchmark. |
| Can arbitrary-object Follow or automatic stop-on-absence ship? | **OPEN / FAIL.** No qualified target-presence/loss mechanism or general-object-follow evaluation. |

The defensible conclusion is reproduction of a limitation on the selected
application inputs, with no identified reproduction defect in the checks above.
It would overstate this evidence to claim either universal model failure or
complete correctness of the upstream/application implementation.

The next discriminating quality experiment needs a clean egocentric reference
sequence and expected behavior from the author-supported evaluation: visible
person, approach, turn, occlusion and loss, with the original temporal contract.
The four-frame sample and still photos cannot replace that evaluation. An actual
EVT-Bench closed-loop run or author-confirmed paired reference would distinguish
distribution/contract mismatch from a remaining reproduction defect. No new
detector, presence heuristic, training change or motion policy is approved or
silently introduced by this diagnostic.

## Reproducibility, resources and cleanup

Artifacts: `runs/2026-11-12-reproduction-double-check/` contains scripts,
three complete per-tensor audit/results, imported-code and remote-weight receipts,
attention outputs, assertions, figure generation and SHA-256 inventory.

```bash
.venv-waypoints/bin/python runs/2026-11-12-reproduction-double-check/probe.py 7
.venv-waypoints/bin/python runs/2026-11-12-reproduction-double-check/probe.py 2026
PYTHONPATH=runs/2026-11-12-reproduction-double-check/transformers-4.56.2 \
  .venv-waypoints/bin/python runs/2026-11-12-reproduction-double-check/probe.py 4562
.venv-waypoints/bin/python runs/2026-11-12-reproduction-double-check/attention.py
.venv-dev/bin/python runs/2026-11-12-reproduction-double-check/analyze.py
```

Actual total: **87 forwards** = 72 full-pipeline repeated snapshots + 3
training-class paired forwards + 12 attention forwards. Diagnostic execution
PASS is distinct from functional/quality acceptance.

PyTorch 2.6.0+cu124, Python 3.10.20, RTX 6000 Ada GPU 0. Admission required
6,500 MiB free; full-pipeline allocator cap was 5,500 MiB. Each full-pipeline
process reported 3,068.87 MiB peak allocated and 3,398 MiB peak reserved.
This shared-GPU experiment is not a latency/throughput benchmark or a certified
reproduction of the author's Jetson/TensorRT deployment.

All owned GPU processes exited normally. Free VRAM returned to 8,244 / 1,032 /
1,032 MiB on GPUs 0/1/2, matching admission. Other workloads were untouched.
No Docker container, server, tunnel, APK, paid API call or robot motion was
created by this experiment. Existing app processes and user image files were
preserved; no application/model algorithm changes or commit were made.

Documentation verification: `make check` passed Ruff, 1,426 local link targets
in 147 documents, 131 commit subjects and staged/unstaged whitespace checks.
