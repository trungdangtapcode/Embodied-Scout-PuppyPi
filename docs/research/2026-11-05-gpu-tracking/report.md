# Short CUDA component run and saved-output video

Date: 2026-11-05. **Original Cutie completed on GPU on four author-example
frames. SAM inference and PuppyPi app tracking on GPU were NOT run.** This does
not pass the application's 5 FPS, sustained tracking or quality gates. The
[earlier native CPU failure](../2026-11-03-tracking-handoff/report.md) remains.

[Open the MP4 replay](cutie-gpu-four-frames.mp4).

![Four saved input/output pairs, replayed at one pair per second](cutie-gpu-four-frames.gif)

The video contains exactly four distinct source/result pairs. Each is held for
one second for inspection; GIF playback repeats those same four pairs. MP4 is
encoded at 24 FPS (96 encoded display frames), **not 96 model predictions**.
No interpolation, model rerun or new GPU use was performed to make the video.
Original capture cadence is not assumed; playback speed is not inference FPS.

## What actually ran

- Source: original [Cutie author repository](https://github.com/hkchengrex/Cutie),
  revision `ec5cdd4cf16f75c73ad785a2f96fb97dbad4125a`; original `CUTIE`,
  `InferenceCore.step` and `output_prob_to_mask`.
- Input: four checked author `examples/images/bike` frames. Initialization uses
  the author's supplied first-frame two-object mask. The first displayed mask is
  supplied initialization evidence, not a discovered target or SAM prediction.
- Checkpoint: `cutie-base-mega.pth`, SHA-256
  `9c05402ee36d3a356fb72715d263ba7e1ea06ad3bada48c1306491792da43023`.
- Device: RTX 6000 Ada / CUDA, FP32, original 480-pixel internal size, eight Torch
  threads. Explicit allocator budget 4,096 MiB, 90-second wall limit, free-memory
  and owned-process-memory guards; no CPU fallback or other-workload termination.
- Existing original-example probe completed with exit 0. Measured process wall
  time was 11.138 seconds including interpreter/tool monitoring; the probe's own
  timed scope was 8.036 seconds. Peak Torch allocated/reserved: 381.5/432 MiB.
  These differ from total device/context memory; they are not a production VRAM
  capacity certificate.

| Source frame | Role | Measured model-call duration |
| --- | --- | ---: |
| 0 | Seed from supplied reference mask | 2,541.7 ms |
| 1 | Future-frame prediction | 288.6 ms |
| 2 | Future-frame prediction | 18.6 ms |
| 3 | Future-frame prediction | 21.9 ms |

The two later calls suggest GPU feasibility but cannot establish steady FPS,
p50/P95 or an application speedup: only four frames ran, on different inputs from
the native CPU application. All-four-call compute throughput including seed is
about 1.39 FPS. No full SAM/Cutie adapter, live camera pipeline, motion, tunnel,
phone or independent mask-quality experiment ran on GPU.

## Source, output and visualization provenance

[Execution/visualization manifest](execution.json) retains source and mask hashes,
per-call times, device/resource cleanup and artifact hashes. Source and output
mask hashes were rechecked before rendering. Preview colors identify original
output IDs 1 and 2; names/identity are not inferred. The footage comes from the
author's supplied example; the repository's MIT code license does not establish
a broader footage-license claim.

Raw run, console logs, checkpoints/source identities, resource samples and the
CPU-only visualization helper remain in `runs/2026-11-05-gpu-tracking/`.
Original source was cloned from the verified existing checkouts into ignored
`.upstream/tracking/` at the pinned revisions before execution. No algorithms were
independently reimplemented or altered.

After the user clarified the shared GPU allocation, further GPU work stopped.
The owned process was verified absent from both OS and GPU process inventory;
logs/results remain intact. This video was subsequently assembled on CPU from
saved results. The current CPU phone host and user store were not restarted,
modified or converted to GPU. Only the requested benchmark video was added as a
static viewing artifact beside that console; its public response hash was checked.
