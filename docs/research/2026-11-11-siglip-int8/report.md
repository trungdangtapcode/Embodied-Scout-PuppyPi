# MiniCPM-RobotTrack SigLIP INT8 diagnostic

Date: 2026-11-11. **PASS for local single-frame inference with the experimental
loader.** The original CUDA worker hit OOM loading FP32 SigLIP. The revised
loader ran the original planner, DINOv3 and quantized SigLIP together on GPU 0
(RTX 6000 Ada), using the same complete checkpoints. The supported dashboard
profile still requires its own end-to-end model acceptance.

## Method and provenance

- [OpenBMB source](https://github.com/OpenBMB/MiniCPM-Robot/tree/f666593066641d2c0cef06bc17bfb1e954547674)
  is pinned at `f666593066641d2c0cef06bc17bfb1e954547674` under
  `.upstream/follow-minicpm-robot` (Apache-2.0). The diagnostic invokes
  `MiniCPMRobotTrackRealworldAgent.step` in the original real-world server
  module and validates the returned prediction against the project schema.
- [Transformers 4.57.3's bitsandbytes integration](https://huggingface.co/docs/transformers/v4.57.3/en/quantization/bitsandbytes)
  loads the original SigLIP checkpoint directly on CUDA with
  `BitsAndBytesConfig(load_in_8bit=True, llm_int8_skip_modules=["head"])`.
  [bitsandbytes 0.48.1](https://github.com/bitsandbytes-foundation/bitsandbytes/tree/7e16503e403de460d4ed7dfd6c90a656628f5149)
  is pinned under `.upstream/bitsandbytes-0.48.1` (MIT). The wheel is isolated
  in the run directory. The method uses the released [LLM.int8](https://arxiv.org/abs/2208.07339)
  implementation with the default outlier threshold of 6.0.
- The loader patch is confined to a run-local copy of `vision_cache.py`.
  It materialized 162 `Linear8bitLt` weights as CUDA INT8 tensors. The SigLIP
  pooling head stays FP32 because `MultiheadAttention` directly accesses its
  projection weights. The runtime reported FP16 input casting within the
  INT8 matmul path. DINOv3 and the planner retain their original precision.
  The probe verified device placement for all parameters of the three models.
- Python 3.10.20, PyTorch 2.6.0+cu124, Transformers 4.57.3. The weight manifest
  under `data/models/manual-waypoints/` is shared by both executions. Its
  SHA-256 is `57291b6fa2a10eb7bc77d11e79f651b86bc6407dbb7c97d89b2e27744f7f1043`.

## Observed results

SigLIP parameter storage fell from 1,712,902,400 to 479,691,008 bytes (~72%).
The latter sums INT8 and FP32 parameter tensors and excludes buffers and
runtime overhead. CUDA inference peaked at 1.88 GiB allocated and 1.94 GiB
reserved in the PyTorch allocator. Device-level free memory was 2,833 MiB
before CUDA initialization, 527 MiB after load and 321 MiB before exit. Those
device snapshots include CUDA context and other workloads. All three GPUs
returned to their initial free-memory readings when the probe exited.

Both inputs used `Follow the target person and keep a safe distance.` Each
step reset the original single-frame history. Each run produced eight finite
waypoints and a proposed base velocity per image. The INT8 timing includes
vision and planning in the agent's synchronized step after the first call.
The CPU reference uses the original loader with FP32 SigLIP and retains one
step per input. The drift figures compare corresponding waypoint indices
between the first CUDA and CPU outputs.

| Input | INT8 CUDA median / max (12 steps) | Original CPU single step | Max XY difference | Max yaw difference |
|---|---:|---:|---:|---:|
| Upstream example JPEG, with visible text and path overlay | 177.5 / 192.8 ms | 2,998 ms | 0.61 cm | 0.07° |
| [Archived Gazebo RGB](../2026-11-03-furnished-gazebo/camera.jpg), with no target person | 180.0 / 193.7 ms | 2,641 ms | 0.18 cm | 0.15° |

The CPU comparison changes both device and precision. It measures output drift
on two frames without ground-truth waypoints. On the Gazebo frame both models
proposed positive forward velocity despite the absent target (0.309 m/s INT8,
0.318 m/s original). Target-loss safety and navigation quality remain open.
These are local model-step timings. HTTP, sustained video, phone display,
concurrent app load and physical movement remain unmeasured for this profile.
The experiment did not send velocity commands or change dashboard runtime.

## Reproduction and retained evidence

Use the prepared `.venv-waypoints/`, full checkpoint manifest, retained example
JPEG/query receipt and run-local patched copy/wheel. From the repository root:

```bash
OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 timeout 120s \
  .venv-waypoints/bin/python runs/2026-11-11-siglip-int8/probe.py int8-cuda
OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 timeout 120s \
  .venv-waypoints/bin/python runs/2026-11-11-siglip-int8/probe.py original-cpu
```

The experimental runner selects the CUDA device with most free memory, fails
below 2,600 MiB and bounds the PyTorch allocator using a 128 MiB reserve. The
CPU mode is a separately selected reference. Original worker admission still
uses the existing 512 MiB reserve and original model configuration.

Artifacts in ignored `runs/2026-11-11-siglip-int8/` include raw outputs, timing
samples, logs, run-local source, the paper and the following hashed files.

| File | SHA-256 |
|---|---|
| `llm-int8-2208.07339.pdf` | `40da3ce2d38eb3baa8b638cab093bd048178205c1eb4d0671e79c108f72906bf` |
| `siglip-int8.patch` | `14e424f730ffe086406ab09d45045721100350982d63470bb0a15094910e956b` |
| `probe.py` | `a40a394a794d923b1795349da3c90725edba2f17fecaefbd06696106af1d9e00` |
| `int8-cuda-result.json` | `70e94c3859589513fbca21114f8030d0893e4e70fa1aa2e8ca7a5fcfff2fac0c` |
| `original-cpu-result.json` | `d9568fc31ee84b4ee9b1eaa6e285415d98f0cfc08c447d579ff7276833a9c713` |
