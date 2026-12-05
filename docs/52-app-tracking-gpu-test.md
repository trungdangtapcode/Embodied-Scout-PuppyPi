# Real application tracking experiment: prepared GPU path

Execution follow-up: the user subsequently explicitly confirmed GPU use. The
[actual application trials](research/2026-11-05-app-gpu/report.md) include the first
GPU FAIL, source-identity repair, requested 15-second completion and final-code
5-second completion. The preparation/allocation-pending state below is historical;
none of these short runs qualifies the full quality/five-minute/phone gates.

Date: 2026-11-05. The user clarified that they require tracking in the PuppyPi
application, not the unrelated four-frame Cutie author example. **GPU application
execution is UNRUN pending clarification of an allocated device.** The shared-GPU
allocation concern came from the user's explicit statement, not a new model or
licensing requirement. No further GPU work has been performed in this task.

## Exact path and configuration

Native Gazebo RGB → application anchor from the displayed frame → original SAM
2.1 tiny preview → operator box/candidate approval → original Cutie base-mega →
paired persisted image/mask → actual TrackingConsole paint → browser screen video.
Use the real host API, live TrackingFeed, worker and browser. No sample video,
supplied reference mask, simulated inference, replacement algorithm or CPU fallback
can establish this GPU application requirement.

Reuse the approved experimental profile 3, initial gap 4 seconds, steady gap
0.6 seconds, result age 1 second, 5 Hz source offer ceiling, FP32 and original
480-pixel Cutie internal size. Device and allocator budget are explicit. The new
`PUPPYPI_TRACKING_CUDA_BUDGET_MIB` setting keeps the 768 MiB default and permits
an explicitly selected 4096 MiB experiment in both host and worker. Invalid budgets
fail; no unannounced device/precision/threshold change is permitted.

Use a disposable store and host/relay ports 18770/18769. Do not restart or control
the user's phone session on 18081/18768. Keep logs, failures, exact model/source
hashes and resource cleanup. A short trial cannot qualify the original five-minute
5 FPS, held-out tracking-quality or physical-phone requirements.

## Prepared invocation on a permitted device

Set the following environment identically in the isolated host and worker shells,
with the UUID of the device actually allocated for the experiment:

```bash
export CUDA_VISIBLE_DEVICES="$PUPPYPI_GPU_UUID"
export PUPPYPI_TRACKING_ENABLED=1
export PUPPYPI_TRACKING_DEVICE=cuda:0
export PUPPYPI_TRACKING_SOURCES=.upstream/tracking
export PUPPYPI_TRACKING_PROFILE=3
export PUPPYPI_TRACKING_INITIAL_GAP_S=4
export PUPPYPI_TRACKING_CUDA_BUDGET_MIB=4096
export TEACH_FIND_DATA_DIR="$PWD/runs/2026-11-05-app-tracking/store-gpu"
```

Start the unchanged native launcher with explicit observation opt-in:

```bash
.venv-dev/bin/python scripts/gazebo_session.py run \
  --observation-experiments --relay-port 18769 --app-port 18770 \
  --jpeg-quality 50 --render-threads 2
```

Run the original project worker in the separate shell, bounded to 90 seconds:

```bash
timeout --signal=TERM --kill-after=3s 90s \
  .venv-tracking/bin/python -m teach_and_find.tracking.worker
```

Only after the worker is ready, execute `scripts/experiments/tracking/handoff.mjs`
with explicit `PUPPYPI_HANDOFF_URL=http://127.0.0.1:18770`, a fresh
`PUPPYPI_HANDOFF_RUN`, the launcher's actual private pairing-file path,
`PUPPYPI_HANDOFF_EXPECT_DEVICE=cuda:0`, `PUPPYPI_HANDOFF_RECORD_VIDEO=1`, a bounded
`PUPPYPI_HANDOFF_DURATION_S` and an operator-inspected `PUPPYPI_HANDOFF_BOX`.
The script authenticates through the API to avoid recording a private pairing
code, checks the actual app device, drives the real UI and retains actual browser
paint events, errors, screenshots and a screen recording. It does not launch a
model or turn a supplied example into native application evidence.

## Actual preflight and unresolved gate

The revised browser harness was executed through the complete real app on CPU
with native Gazebo while awaiting the GPU allocation answer. It reached live,
recorded five model observations and five painted events, then failed at
`TRACKING_FRAME_GAP` after 2.621 seconds of the requested ten seconds. This is an
actual failed run, not completion of the GPU experiment or a replacement for it.

[Actual CPU application recording and report](research/2026-11-05-app-tracking/report.md).
Checks/build and 249 Python tests pass. The CPU worker and disposable Gazebo
session/container were stopped afterward. The user's phone session remains up.
