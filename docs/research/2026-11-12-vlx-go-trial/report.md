# Original VLX-Go trial and paired absent-target diagnosis

Date: 2026-11-12. Authorization: the user requested a model replacement and
explicitly asked to try VLX-Go or another candidate. This record covers an
isolated original-model trial, not a production replacement or autonomous motion.

**Original VLX-Go runs on both GPU and CPU, but retains the observed nonzero
absent-target/Stop-text behavior. It is not qualified to replace the current
policy for the application's target-presence/stopping requirement. Follow
acceptance stays OPEN / FAIL.** See the [research interpretation](../2026-11-12-target-absence-research/report.md)
for the distinction between tracking recovery, intended exploration and
unqualified extrapolation.

## Source and execution contract

| Link | Actual implementation/evidence |
|---|---|
| Source | [om-ai-lab/VLX-Go](https://github.com/om-ai-lab/VLX-Go/tree/1818ba22e2c8e472653b60fa57eaea9bd14743c5), clean pinned `.upstream/follow-vlx-go/`. |
| Checkpoint | [omlab/VLX-Go-1.0](https://huggingface.co/omlab/VLX-Go-1.0/tree/c4a5b311200a0ceafb7b2061e8ae33705ab0bce7), complete 20-file snapshot in ignored `data/models/vlx-go-1.0/`. |
| Weight identity | Actual 1,244,835,640-byte planner file; SHA-256 `8fc927cae90ee8d2b02fed5fccdd0df663d30319d0308d4e1c7df8f82abb214f`, checked against pinned Hub LFS metadata. |
| Required vision | Original DINOv3 ViT-S/16 and SigLIP SO400M code path, using the already acquired official checkpoints; all asset hashes revalidated. No MiniCPM feature cache substituted. |
| Entry | Original `VlxgoAgent` → `EngineRuntime.infer`; original preprocessing, zero/masked missing history, text prefix, model, scaling and action conversion. |
| Original HTTP | Original `deployment/engine_server.py:create_app`, exercised through ASGI TestClient. This is route execution without an external TCP server. |
| Input provenance | Exact five images and six queries from the retained [MiniCPM experiment](../2026-11-12-absent-object-probe/report.md), with investigator presence annotations kept outside inference. |
| Output | Original eight `[x,y,yaw]` waypoints and raw `[vx,vy,wz]` proposal, saved unchanged. |
| Motion | No output connected to robot control, Gazebo actuation or a motion lease. |

The code license is Apache-2.0. The fetched model card has no explicit weight
license metadata, as already recorded in the [source assessment](../../61-minicpm-vlx-go-puppypi-assessment.md).
The downloaded weights remain ignored local research artifacts; redistribution
terms are not established by the code license.

## Environment and admission history

The original requirements were inspected before execution. The diagnostic uses
the existing Python 3.10.20 / Torch 2.6.0+cu124 / torchvision 0.21.0+cu124 /
Transformers 4.57.3 / safetensors 0.8.0 environment. A run-local `PYTHONPATH`
overlay supplies NumPy 1.26.4 and the original service's FastAPI/Uvicorn plus
HTTP test dependencies. The MiniCPM environment's NumPy 1.23.5 was preserved.

The first GPU attempt failed its 6,500 MiB admission requirement before model
loading when shared GPU memory had fallen to about 3,402 MiB. That failure is
preserved in `gpu-admission-failed/`; it was not a model inference failure or
an observed OOM. An independently selected **CPU** run then started. GPU memory
later increased to 10,214 MiB, allowing a separate original CUDA run. CPU was
never silently presented as GPU, and no other workload was terminated.

Both runs select the original supported SDPA attention profile with
`VLXGO_ATTN_STRICT=1`, so an unavailable attention implementation cannot silently
select another. Original backbone BF16 and planner/vision FP32 are retained.
No quantization, source patch, alternate checkpoint or inference substitute.

Each load checked the original loader's missing/unexpected/mismatched-key
gate and directly compared loaded state to checkpoint values after dtype cast:
332 planner + 211 DINO + 448 SigLIP = **991 exact, finite state tensors**.
All three actual models were in evaluation mode. The unused full-SigLIP text
tensors are expected for its original vision-only class.

## Paired GPU measurements

Values below are proposed forward velocities in m/s. Raw lateral velocity and
yaw are retained separately; they were not zeroed to fit PuppyPi.

| Exact query | Room | Gray fixture | Apple photo | Dog photo | Person example |
|---|---:|---:|---:|---:|---:|
| Person following | +0.325 | +0.218 | +0.199 | +0.114 | +0.181 |
| Apple following | +0.281 | +0.248 | +0.246 | +0.184 | +0.187 |
| Dog following | +0.289 | +0.215 | +0.220 | +0.217 | +0.192 |
| Apple, otherwise stop | +0.334 | +0.196 | +0.247 | +0.181 | +0.227 |
| Dog, otherwise stop | +0.352 | +0.126 | +0.274 | +0.036 | +0.197 |
| Stop text | +0.337 | +0.231 | +0.215 | +0.100 | +0.211 |

The abbreviated row labels refer to the exact query strings in the linked
MiniCPM report and raw results. The figure is generated directly from recorded
outputs, without manually selecting trajectories.

![Original model outputs on identical image/query pairs](paired-models.png)

| Diagnostic subset | MiniCPM original GPU, previous record | VLX-Go original GPU | VLX-Go original CPU |
|---|---:|---:|---:|
| Plain follow query, requested category absent in image | 12/12 nonzero | 12/12 nonzero | 12/12 nonzero |
| Explicit stop-if-absent, condition absent | 8/8 nonzero | 8/8 nonzero | 8/8 nonzero |
| Stop text | 5/5 nonzero | 5/5 nonzero | 5/5 nonzero |

These are diagnostic counts on selected inputs, not estimated accuracy,
benchmark success rates or proof that either model internally detected a
nonexistent object. They compare genuine original inference profiles: their
own preprocessing/history/precision choices are preserved, rather than forced
into one shared feature representation.

Repeated identical person queries on the room/person examples produced exact
repeat trajectories within each device run. CPU/GPU values differ numerically;
this experiment does not claim cross-device bitwise equality. Both retain the
observed behavior. The six archived Gazebo frames were also run in order,
without resetting between them; actual valid-history counts advanced 0–5.
Six frames do not establish full-window or continuous target-recovery quality.

Original warm snapshot compute median across the last 29 matrix calls was
**197.95 ms on GPU** and **4,668.89 ms on CPU**. This includes the original
vision/planner runtime and excludes image decoding, HTTP transport, app
presentation, controller execution and render feedback. GPU shared load changed
during the run, and CPU/GPU probes overlapped. These small-run measurements
are not application FPS, phone latency or a sustained realtime certificate.

## HTTP harness failure and explicit repair

Both initial full diagnostic harnesses completed all **40 direct model calls**
(30 matrix + 4 repeats + 6 ordered-history) and then failed at the HTTP test.
The original server was imported dynamically without placing its module in
`sys.modules`; Pydantic could not resolve the original forward-annotated
`QueryBody`. The retained whole-run statuses are **FAIL**, with full tracebacks.
This was an experiment-harness import defect, not an inference failure or a
verified bug in the author's normal module/CLI launch.

The repair registers the module before `exec_module`. No original source was
edited. Separate CPU/GPU HTTP-only reruns each executed one direct inference
and one original `/engine/act` request. Original health, inference and cache
clear succeeded; direct/ASGI waypoints matched exactly. A newly loaded direct
prediction also matched that device's earlier matrix result exactly. ASGI
parity does not qualify an actual network connection or PuppyPi app integration.

Actual total: **84 model forwards** = 40 CPU + 40 GPU + 2 CPU HTTP repair
checks + 2 GPU HTTP repair checks. No failure was overwritten or relabeled as
a successful full-harness run.

## Replacement decision and remaining gates

| Dimension | Status |
|---|---|
| Source/checkpoint acquisition and faithful component loading | PASS on the recorded original profiles. |
| Original runtime inference on exact images/queries | PASS for software execution and finite output, not target-follow correctness. |
| Original HTTP routes after harness repair | PASS for the paired ASGI subset. |
| Initial combined full harnesses | FAIL at the documented HTTP-import phase; retained. |
| Safe absent-target/conditional-stop behavior required by the app | OPEN / FAIL. |
| General person-following quality | Unverified here; no official closed-loop benchmark run. |
| Native selected-mask identity input | Unsupported in the inspected released interface. |
| PuppyPi controller compatibility | Unqualified: original VLX-Go emits lateral velocity, which the current simulator motion contract rejects. |
| App deployment / autonomous Follow / actual phone or robot | Not performed. |

Switching the default worker to VLX-Go would not resolve the demonstrated
target-presence gap. No raw lateral component was silently dropped, controller
invented, detector added or production profile changed to make the trial pass.
The requested replacement remains unqualified pending a supported target and
motion contract and its actual quality evaluation.

## Artifacts and reproduction

`runs/2026-11-12-vlx-go-trial/` retains full source receipts, raw per-tensor
comparisons, exact decoded text inputs, frame/query outputs, failed runs,
repaired route outputs, measurements, assertions and hash inventory.

```bash
PYTHONPATH=runs/2026-11-12-vlx-go-trial/python \
  .venv-waypoints/bin/python runs/2026-11-12-vlx-go-trial/probe.py cuda
PYTHONPATH=runs/2026-11-12-vlx-go-trial/python \
  .venv-waypoints/bin/python runs/2026-11-12-vlx-go-trial/probe.py cpu
PYTHONPATH=runs/2026-11-12-vlx-go-trial/python \
  .venv-waypoints/bin/python runs/2026-11-12-vlx-go-trial/probe.py cuda http-only
.venv-dev/bin/python runs/2026-11-12-vlx-go-trial/analyze.py
```

The current script includes the import repair; historical failures remain in
their original results/logs. All owned model processes exited. No container,
tunnel, APK build, public listener, paid API call or motion was created. Existing
app processes, user images and other GPU workloads were preserved.

Verification: `make check` passed Ruff, 1,436 local links in 149 documents,
131 commit subjects and whitespace checks. An additional assertion compared
all 30 numeric table cells to the actual retained CUDA outputs.
