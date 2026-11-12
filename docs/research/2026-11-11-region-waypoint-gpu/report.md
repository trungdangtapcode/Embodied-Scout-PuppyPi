# DAM to MiniCPM: requested GPU trial and admission failure

Date: **2026-11-11, Asia/Tokyo**. Actual acquisition/probe timestamps are
2026-11-10 20:36 UTC. The user authorized trying the proposed
[region-description-to-waypoint composition](../../63-region-description-to-waypoints-proposal.md)
on this machine's GPU. Scope: non-actuating experiment, no application deployment.

**Result: FAIL at model admission. No DAM caption or MiniCPM waypoint inference
ran.** A bounded CUDA hardware smoke passed. Those are separate evidence states;
the smoke is not a model benchmark or a functioning Follow feature.

## Measured capacity and concrete blocker

The fresh `nvidia-smi` snapshots report the following actual `memory.free` values:

| GPU | Device | Reported total | Free before and after smoke |
| --- | --- | --- | --- |
| 0 | RTX 6000 Ada Generation | 49,140 MiB | 2,833 MiB / **2.77 GiB** |
| 1 | RTX 6000 Ada Generation | 49,140 MiB | 1,032 MiB / 1.01 GiB |
| 2 | RTX 6000 Ada Generation | 49,140 MiB | 1,032 MiB / 1.01 GiB |

An initial chat estimate subtracted `memory.used` from `memory.total`, obtaining
about 3.4 GiB on GPU 0. That overestimates allocatable free memory on this device;
the actual `memory.free` field is used for admission and this report.

Two HTTP 206 range requests read bounded 1 MiB prefixes of the **pinned original
DAM language shards**, then parsed their actual safetensors headers. Only the
headers and receipts are retained; prefixes include a small tensor-data fragment
but are not usable complete checkpoints. No full weight file was downloaded.

| Original language shard | Stored elements | Stored dtype | FP16 element bytes |
| --- | --- | --- | --- |
| `llm/model-00001-of-00002.safetensors` | 2,487,244,800 | BF16 | 4,974,489,600 |
| `llm/model-00002-of-00002.safetensors` | 214,315,520 | BF16 | 428,631,040 |
| **Language tensors only** | **2,701,560,320** | BF16; upstream loader selects FP16 | **5,403,120,640 / 5.03 GiB** |

This is tensor-element arithmetic, **not measured model peak VRAM**. The language
weights alone exceed the largest free device before including vision, context
provider, projector, activations, generation KV cache or CUDA/allocator overhead.
The original loader's `prepare_config_for_eval` also forces `device_map="cuda"`
for its SigLIP profile. It does not establish transparent CPU or multi-GPU use.

No knowingly oversized model allocation was attempted. The failed gate is
`FAIL_ADMISSION_INSUFFICIENT_FREE_VRAM`, not an observed model OOM, accuracy
failure, inference crash or measured FPS failure. Quantization, CPU offload and
another caption backend were not selected as substitutes.

## Actual bounded CUDA execution

An isolated existing `.venv-tracking/bin/python` subprocess used physical GPU 0
by UUID, PyTorch **2.6.0+cu124**, and CUDA build **12.4**. It ran a 512 × 512 FP16
matrix multiply, synchronized and asserted finite, correct output.

- Result: **PASS**, hardware/math smoke only; no learned model was imported.
- Torch allocator cap: 128 MiB. Peak allocated: **10,878,976 bytes**; peak reserved:
  **25,165,824 bytes**. This cap does not include driver/context allocations.
- One computation/setup duration: **0.424 s**; subprocess wall time: **5.120 s**.
  Neither is DAM/MiniCPM latency, steady throughput or a warmed benchmark.
- Two CPU intra/inter-op threads; no CUDA process remains from this experiment.
- Before/after free/used GPU values match. Other GPU processes were not stopped,
  changed or attributed as owned by this experiment.

## Checkpoint access changed since the earlier unauthenticated audit

The exact pinned DINOv3 weight URL returned **HTTP 200** for an authenticated
HEAD request using the existing local Hugging Face token configuration. No token
value, authorization header or private credential file was copied into artifacts.
This establishes current URL access for that configuration, not a downloaded,
loaded or executed DINOv3 model. Historical unauthenticated HTTP 401 evidence is
preserved and must not be reported as the current authenticated outcome.

DAM language range requests used public access and both returned HTTP 206.
The MiniCPM/DAM isolated environments, full checkpoint sets and genuine upstream
examples were not installed/run after admission failed. Existing Python 3.12
environments do not themselves satisfy MiniCPM's original Python `<3.12` package
constraint. No existing environment was modified.

## Traceability and evidence limits

| Link | Actual evidence/state |
| --- | --- |
| User requirement | Try the proposed mask → DAM → text → MiniCPM waypoint composition on local GPU |
| Required upstream method | Original DAM regional caption API and original MiniCPM RGB/history/text policy; pinned sources retained |
| Supported app entry point | **Absent for this composition**; this was a standalone readiness experiment |
| Actual experiment entry | `python runs/2026-11-11-region-waypoint-gpu/preflight.py` |
| Inputs actually consumed | GPU metadata, original tensor headers, gated URL HEAD, explicitly labeled synthetic matrix |
| Image/mask inference input | **None admitted**; user images preserved, not submitted to a model |
| Processing path | Header parsing → weight-only admission failure; separate CUDA math smoke |
| Model/user-visible output | **No caption, query generation, waypoint, app UI, video or robot motion** |
| Performance/quality | **Unmeasured** for the requested models and composition; no latency/FPS/accuracy claim |
| Full Follow acceptance | **OPEN / FAIL**, including exact selected identity and target-loss behavior |

The [source/evidence inventory](source-inventory.json) records pins and hashes.
Private/reproducible artifacts are retained under
`runs/2026-11-11-region-waypoint-gpu/`: experiment script, source-header receipts,
GPU snapshots, CUDA stdout/stderr, access receipt and `result.json`.
No app/worker/store/tunnel/APK, robot control, paid API or Docker change occurred.
All nine root `image*.png` files and the user's `.gitignore` were fingerprinted
before/after and preserved unchanged. Evidence is retained rather than erased.

Next required step: obtain an explicitly available device allocation with enough
free memory for the original complete model plus measured runtime headroom, then
prepare the isolated environments and run the original examples before the
paired composition. No minimum runtime-memory or real-time guarantee is inferred
from weight-file sizes. Re-running the preflight records readiness only; it does
not automatically load models or actuate anything.

## Verification

`make check` **PASS**: Ruff, 1,301 local link targets in 136 documents, 131 commit
subjects and unstaged/staged whitespace. Source checkouts remain unpatched.
User-image/ignore hashes also match the prior 2026-11-07 preservation records.
These documentation/artifact checks do not qualify any model or Follow gate.
