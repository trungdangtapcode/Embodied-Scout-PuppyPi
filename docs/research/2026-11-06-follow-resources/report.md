# Following parameter, resource and checkpoint audit

Date: **2026-11-06**. User requested adding parameter/configuration and runtime
capacity columns, with genuine checkpoints required before applying a method.
This extends the [comparison](../../60-following-candidate-comparison.md),
not the robot implementation. **No inference, GPU, environment installation,
model imports, paid API, app build/restart or motion occurred.**

## Acquisition and inspection

Nine fresh official Hugging Face manifests were fetched with revisions, license
and gating metadata, weight filenames/sizes, LFS digests and available tensor
element counts. Small original cards/configs/processors were fetched where
listed. The [inventory](source-inventory.json) preserves those facts and hashes
of local acquisition receipts. Raw originals and the bounded acquisition script
are in ignored `runs/2026-11-06-follow-resources/`.

Original source inspected includes the existing pinned model/vision/controller
checkouts, additional original FAn/DEVA download/config sources, OmTrackVLA's
vision cacher, and DEVA's backbone constructors. Original GitHub release records
for DEVA, GroundingDINO and Ultralytics assets were fetched using the GitHub
connector. Model tensors were not executed or deserialized.

| Asset check | Actual evidence | What it does not establish |
| --- | --- | --- |
| MiniCPM, VLX, OmTrack, SigLIP safetensors | Actual HTTP 206 headers; JSON parsed without importing model code; **211,952 header bytes** retained in total | No full payload/checksum verification, strict load, runtime or quality |
| LightNav main tensor and first RVQ codebook | Actual byte-range requests returned 206 with expected full file sizes | Other required files still need complete acquisition/hash/example validation |
| ReferTrack full policy and OA-VAT DP | Actual byte-range requests returned 206, matching manifest file sizes | A zip/pickle prefix is not parameter counting or safe/complete inference validation |
| DINOv3 ViT-S/16 | Public manifest lists original checkpoint; `gated=manual`; unauthenticated tensor request **401** | Does not prove the user's authenticated account lacks access; no license acceptance/authenticated acquisition was performed |
| SAM ViT-B, SAM ViT-H, DINO ViT-S/8 | Original author download endpoints returned 206 for bounded 32-byte requests | No full checksum, model loading or FAn/Offline EVT qualification |
| DEVA, GroundingDINO, YOLO11x | Official release records identify assets and sizes | Release metadata is distinct from complete binary acquisition |
| FAn R50-DeAOT-L | Original script's Drive `/view` URL returned **200 text/html** | This is a preview, not downloaded model weights; no exact DeAOT tensor verified |
| USS | Fresh main-branch resource source still renders disabled `Code ... soon`; scoped repository search returned no release | Scoped negative evidence, not proof no private/renamed/future release exists |

No large tensor was fully downloaded in this audit. The earlier original
Offline EVT 2.73 MB policy remains acquired and unexecuted. The 32-byte prefixes
and safetensors headers are limited access evidence, not checksum certificates
for the entire weight files. Temporary signed redirect URLs are not published.

## Parameter-count derivation

Counts below refer to **serialized elements**, not a measured trainable-parameter
count. Safetensors can contain buffers and omit tied aliases. The four successful
header-derived totals match their official HF metadata.

| Component | Stored elements | Evidence |
| --- | ---: | --- |
| LightNav released integrated model | 4,847,825,408 | Official manifest, BF16; header not parsed in this audit because release uses a numbered shard |
| MiniCPM planner | 449,787,035 | 433,873,920 BF16 + 15,913,115 FP32, actual header |
| VLX-Go planner | 609,224,734 | 596,049,920 BF16 + 13,174,814 FP32, actual header |
| OmTrackVLA planner | 609,229,851 | 596,049,920 BF16 + 13,179,931 FP32, actual header |
| DINOv3 ViT-S/16 | 21,596,544 | Official manifest, FP32; payload gated |
| Full SigLIP download | 877,960,498 | Actual header, FP32 |
| SigLIP vision subset actually selected by inspected runtimes | 428,225,600 | Sum of original header entries prefixed `vision_model.`; extra SigLIP text tower excluded from active count |

Thus the selected component sums are **899,609,179** for MiniCPM,
**1,059,046,878** for VLX-Go and **1,059,051,995** for OmTrackVLA. Calling the last
two complete pipelines merely “0.6B” would omit their vision towers. MiniCPM's
~0.9B label is consistent with its planner plus these original vision towers,
while the planner checkpoint alone is ~0.45B. The source paths use 384×384 images;
MiniCPM/VLX retain 31 history frames/features and emit eight waypoints.

No total policy parameter count was verified for USS, Offline EVT or the full
FAn composition. Their actual architecture/configuration is supplied instead.
ReferTrack declares a Qwen3-4B policy; its `.pt` was not parsed for a complete
count. OA-VAT's paper reports 584M, but the pinned source defaults name a
DINOv3 H16+ checkpoint. That profile correspondence is unverified: do not apply
the paper's count to whatever the repository loads by default.

## Storage and memory accounting

GB means decimal bytes / 10⁹; GiB means bytes / 2³⁰. Selected weights are counted
once per format, excluding duplicate `.bin` exports. No number below is a
measured whole-host or minimum inference-memory specification.

| Profile | Selected disk bytes | Nominal weight-only bytes / caveat |
| --- | ---: | --- |
| MiniCPM + required DINO/SigLIP files | 4,529,785,460 | 2,730,688,876 for mixed planner plus FP32 active vision; actual dtype/loading path can differ |
| VLX-Go + same encoders | 4,843,192,648 | 3,044,087,672 under the same arithmetic; original FlashAttention path may load lower-precision vision |
| OmTrackVLA + same encoders | 4,843,215,228 | 3,044,108,140 under that arithmetic; no runtime measurement |
| ReferTrack original loader assets | 19,941,113,277 | Includes trained policy, separately loaded base Qwen3-4B, both encoders and YOLO11x; not a claim of two Qwen copies staying on GPU |
| Offline EVT policy + DEVA + GroundingDINO + default SAM-H | 3,538,191,608 | A lower subtotal, not full dependency closure: original DEVA constructs pretrained ResNet-50/18 before loading its task checkpoint |
| FAn SAM-B + DINO-S/8 | 461,771,332 | Incomplete subtotal: required DeAOT tensor missing; optional branches extra |
| OA-VAT diffusion file | 4,379,590,063 | DP branch only; checkpoint may include training/EMA/optimizer state; do not divide by bytes-per-weight to claim parameter count |

Original LightNav guidance estimates ~15 GB VRAM with its released BF16/vLLM
profile and recommends 24 GB GPU. Original MiniCPM deployment uses **Orin NX
16 GB unified memory**, which is hardware capacity, not a published minimum or
a separate dedicated VRAM requirement. FAn reports 6–8 GB GPU memory for its
profile. No trustworthy full-runtime RAM/VRAM minima were verified for the other
candidates, so the table explicitly retains unknowns.

Runtime budgets need weights + activations/workspace + KV/temporal caches +
loading/compilation copies + framework/runtime, as well as existing simulator,
camera, control, SAM/Cutie and storage workloads. FP16/INT8/FP8 extrapolations,
parameter count or checkpoint size alone do not qualify a new deployment.
No quantization or precision revision was applied.

## Binding checkpoint gate

Before applying a method, establish the **actual trained task checkpoint and all
required dependent weights**, exact source/config/revision, usage terms and
authorized access. Fully acquire/hash them, run the original example, check
strict load/missing components and compare paired original/project inputs.
Then qualify timing, resources, semantics and the approved robot method.

Missing task weights remain FAIL; missing required dependent assets keep the
candidate blocked. Do not implement a guessed USS policy, replace gated DINOv3
with DINOv2, replace Offline EVT's default SAM-H with MobileSAM/Cutie, or treat
the OA-VAT diffusion branch alone as the full paper method. Such changes need a
concrete researched method revision and user agreement before implementation.

The table distinguishes **public release evidence**, **authorized acquisition**,
**successful model execution** and **PuppyPi integration**. No candidate acquired
a new execution/integration pass in this audit. USS-first selection and the
current phone deployment/Stop/motion guards remain unchanged.

Validation required for these documentation changes: `make check` plus direct
inventory/header arithmetic/hash consistency checks. No optional model/hardware
test was run or is implied by passing those documentation checks.

Completed validation: `make check` passed Ruff, documentation links, 131 commit
subjects and tracked/staged whitespace checks. Direct validation checked **68
artifact hashes**, four header/manifest totals, three pipeline sums and new-file
whitespace. These are documentation/provenance checks, not model execution or
runtime-memory measurements.
