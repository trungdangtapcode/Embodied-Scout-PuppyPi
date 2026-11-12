# SigLIP INT8 through the PuppyPi Waypoints app

Date: 2026-11-11. **PASS for the local experimental snapshot workflow.** A
paired Chromium browser used Missions → Waypoints with live native Gazebo RGB
and an actual MiniCPM-RobotTrack worker on RTX 6000 Ada. The run used isolated
loopback ports, a disposable app store and a separate frontend build.

## Executed path

Operator query + freshly painted 960×720 Gazebo JPEG → authenticated PuppyPi
snapshot API → original OpenBMB `/eval_dual` route → original DINOv3, SigLIP
with the [tested INT8 loader](../2026-11-11-siglip-int8/report.md), and the
original planner → eight robot-local waypoint triples → paired frozen image
and plot in the app. The worker loaded the complete pinned checkpoint files
and verified 162 CUDA INT8 linear layers and FP32 pooling head before serving.
DAM was disabled and the original 31-slot snapshot history reset each time.

The run-local launcher diff is retained as `launcher.patch`. It selects the
experimental loader and capacity budget, exposes runtime provenance and records
request JPEG hashes without changing the bytes passed to upstream. The existing
`make waypoint-worker` profile and its admission gate remain separate.

## Measured results

Six warm taps used six distinct camera frames and the same operator query,
`Follow the target person and keep a safe distance.` All six jobs completed
with eight finite waypoint triples. The SHA-256 matched across the painted
live JPEG, saved job JPEG, frozen image blob and worker multipart payload for
every job. The host remained disarmed with a zero drive command.

| Stage | Warm median | Observed range |
|---|---:|---:|
| MiniCPM model step | 167 ms | 154–171 ms |
| Host-to-worker round trip | 181 ms | 169–189 ms |
| Browser tap to decoded image and plot in the DOM | 1,017 ms | 1,002–1,053 ms |

The browser measure includes the app's 1.25 s completion polling cadence and
local rendering. The chart may require panel scrolling before it is in view.
A separate first request after worker restart took 889 ms in the model,
920 ms host round trip and 1,023 ms to the paired browser result. Free VRAM
was 2,833 MiB before load and 321 MiB after inference. PyTorch reserved a peak
of 1.94 GiB. These are local snapshot measurements. Phone/tunnel latency,
sustained video throughput and physical behavior remain unmeasured.

The room contained no person. The six warm responses still proposed forward
velocities of 0.43–0.58 m/s. This is a target-absent counterexample, and the
returned velocities stayed in shadow mode. Follow and target-loss acceptance
remain open. After the worker stopped, a new browser session showed the live
camera, the unavailable-worker state and a disabled Run button.

A [later CPU-only same-frame comparison](../2026-11-11-waypoint-query-check/report.md)
records the exact person/cube queries and the original FP32 SigLIP results.

## Screenshots and retained evidence

- [Desktop, with actual plotted result](desktop-path.png)
- [900×420 touch viewport, scrolled to the actual plot](landscape-path-scrolled.png)

At 900×420, the plot was initially outside the visible panel in the measured
sequence. Scrolling to it still clips the top and bottom of the chart. The
fixed ±1 m axes also bunch up the labels on these short paths. Both are visible
UI limitations. The unscrolled screenshots remain in the run directory.

`runs/2026-11-11-siglip-int8-app/` retains the actual JPEGs, JSON results, logs,
launcher/browser scripts, screenshots, `summary.json` and artifact hashes. The
first browser harness captured an empty Playwright network body and failed its
hash assertion after a successful model response. The corrected harness reads
the application's consumed blobs and independently matches the worker hash.
That initial harness failure is retained under `first-browser-attempt/`.

The owned worker, test app and its Gazebo container were stopped. The prior
Gazebo containers were preserved, the test ports closed and all GPUs returned
to their original free-memory readings. The phone deployment was not changed.
