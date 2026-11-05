# Tracking presentation: remove repeated blanking and expose real annotations

Date: 2026-11-05. **The actual GPU app's repaired presentation ran for a requested
15 seconds: 74 model observations and 60 total paint events, with no JavaScript
error or resource violation.** A fixed-camera scan of 12 seconds found zero blank
samples in the new recording, versus 34 samples across 30 blank intervals in the
preserved old recording. These are short native-simulator/browser observations,
not sustained or physical-phone acceptance.

[Watch the actual repaired app recording](puppypi-tracking-stable.mp4).

![Actual native Gazebo / original SAM and Cutie GPU result, landscape browser](phone.png)

[Desktop screenshot](desktop.png), [execution record](execution.json),
[before/after scan and its limits](flicker-comparison.json).

## What caused the blinking

The old `ProcessedFrame` used a key containing every observation's sequence. Each
new result destroyed the previous view, created a new SVG and set it invisible
until both source and mask loaded. This created repeated loading gaps even when
Cutie itself completed quickly. The faint filled mask also omitted the existing
worker's actual mask extent and a stable tracking-session label.

The old actual-app recording remains unchanged in
[the preceding report](../2026-11-05-app-gpu/report.md). Its preserved blank frame:

![Old GPU app recording during a replacement load](before-blank.png)

This is a frontend lifecycle/presentation defect. It is separate from upstream
segmentation quality, model inference speed, source scheduling and physical motion.
The evidence does not suggest that the SAM/Cutie papers caused the repeated blanks.

## Requirement → executed mechanism → result

Implementation commit: `d27181d`.

The pre-implementation [repair contract](../../54-tracking-presentation-repair.md)
requires stable, source-paired evidence and visible annotations without changing
inference. The executed path was:

1. Native furnished-room Gazebo RGB, 960×720, JPEG 50; stationary robot, authored
   room. Operator-inspected box `[460, 288, 572, 410]`, not simulator identity input.
2. Actual app anchor and original SAM 2.1 tiny preview; operator candidate approval.
3. Original Cutie base-mega seed/handoff/future-frame inference on CUDA, FP32,
   internal size 480. The same experimental 4-second initial / 0.6-second steady
   gap and 1-second result-age gates remain unchanged.
4. Persisted exact source image, original binary PNG mask and worker-produced
   `xyxy` mask extent. Preview provenance retains actual pinned source/checkpoint
   digests, device and original Cutie configuration in `execution.json`.
5. `TrackingConsole` polls session metadata. `TrackingFrameView` owns one active
   pair and one replaceable latest pending observation. `trackingPair.ts` fetches
   both assets, decodes them, checks dimensions/binary representation, composes
   offscreen and copies the complete result to a persistent canvas in one draw.
6. Actual browser rendering and original-timing screen recording. The source ID,
   sequence, estimated age and annotations accompany the committed pair. Failed
   or stopped evidence is historical; old masks are never moved to newer images.

Mask fill and contour derive from the saved original mask. The box is its actual
worker-computed extent; it is not a second detector. `Target <session ID>` is a
session identifier, not an inferred semantic name, identity or confidence score.
Presentation derivation does not modify stored masks/model output. Toggles affect
only rendering and cannot create new model-output or paint-rate credit.

A failed replacement retains the previous complete pair with a visible error and
increasing age. Active work has a 5-second presentation deadline. Stop cancels
pending work before paint independently of its API reply; close/reset rejects
late callbacks and releases owned blob URLs. Paint callbacks are also bounded.
An exact failed observation is not retried on every status poll; a newer result
may recover normally. Required models and temporal gates retain explicit failure.

The existing `WorkspaceShell` now keeps the complete camera frame fixed beside
an independently scrolling task pane. The original Panzoom component supports
frozen source selection, with source-coordinate prompts and current image/mask
readiness before Track. No custom replacement tracking algorithm was introduced.

## Actual measurements and limits

The primary run is `runs/2026-11-05-tracking-presentation/gpu-accepted-ui/`.
Its final loop sample was at 14.930 seconds before the last scheduled wait and
Stop. The full video is 20.72 seconds including selection and Stop; it is not
20.72 seconds of steady tracking. The 48-pixel English footer was added on CPU;
no masks, scene pixels, intermediate frames or playback timing were fabricated.

| Primary GPU app trial | Observed |
| --- | ---: |
| SAM preview | 537 ms |
| Observations: seed / handoff / steady live | 1 / 1 / 72 |
| Published steady-output cadence | 5.05 FPS |
| Non-seed browser-paint cadence | 3.92 FPS |
| Steady model step P50 / P95 | 32.8 / 41.2 ms |
| Estimated same-host source-to-paint age P50 / P95 | 556 / 691 ms |
| Maximum estimated paint age | 717 ms |
| Maximum steady input gap | 381 ms |
| Peak pending model work | 1 |
| Sampled owned GPU memory | 1,486 MiB |
| Resource-guard violations / JavaScript errors | 0 / 0 |

Cadence uses first/last publication or non-seed paint timestamps. Paint age uses
same-host capture estimates and browser paint clocks; it is not a synchronized
phone/camera measurement. Presentation polls at 250 ms: displaying about four
actual paired outputs each second does not establish smooth 30/60 FPS motion.
This repair removes repeated blanks; it does not invent intermediate masks or
claim a throughput/latency improvement. The prior 558 ms P95 and this run's
691 ms P95 are independent short runs, not a controlled latency comparison.

For flicker inspection, both recordings were scanned at 25 samples/s over
`[4, 16]` seconds, 301 inclusive samples. A manually inspected fixed interior
camera ROI with mean per-channel standard deviation below 2 identifies a uniform
blank. Different layouts require different ROIs, recorded in the comparison JSON.
The old scan found 34 blank samples (1.36 seconds) across 30 intervals of roughly
40–80 ms; the new scan found 0/301. This custom diagnostic excludes initial load,
viewport changes, sub-frame flashes and untested scenes/devices. Browser pixel
regressions independently check retention while both assets are delayed.

## Failures retained and final checks

The first GPU presentation attempt stopped before selection: the diagnostic read
API worker readiness just before the heartbeat advertised ready, despite the
worker's log line. It produced zero model observations. The diagnostic now waits
up to 10 seconds for actual API readiness and still fails on missing/failed models
or deadline; it does not substitute a worker. This first FAIL remains in
`gpu-app/`. Subsequent `gpu-app-ready/`, `gpu-final/` and `gpu-accepted-ui/` are
independent completed short trials with their original logs, movies and resources.
They were not merged into a longer stability or quality result.

An intermediate browser suite also caught unavailable-worker text hidden inside
collapsed details. Its trace remains under `worker-disclosure-failure/`; the
final view exposes that error directly. A final Camera exit was added only to the
disabled-host branch after the primary recording; final browser tests cover it.
The primary recording's exact source and static hashes are retained separately;
its original presentation source snapshot is retained under `gpu-accepted-ui/source-snapshot/`.

- `make check`, `make test` (252 Python tests) and `make build` pass.
- Isolated `make app-build APP_BUILD_DIR=runs/2026-11-05-tracking-presentation/static`
  passes; `PUPPYPI_BROWSER_STATIC_DIR=... make app-test` passes 69 browser scenarios
  and 8 scheduler tests. The 11 new scenarios exercise slow/coalesced updates,
  identical mask bytes, corrupt/wrong-size/missing assets, deadline, Stop, late
  callbacks, generation changes, collisions, empty masks, zoom/prompt coordinates,
  current preview readiness, disabled-host exit and layout rectangles.
- Desktop, 900×420, 667×375 and 390×844 screenshots were inspected. Fixtures are
  declared UI inputs; these checks do not execute SAM/Cutie or qualify phone touch.
- A separate presentation replay verified six original saved source/mask hashes
  over three observations. It is explicitly labeled historical replay and executes
  no inference; the primary video above is a new actual GPU application run.

## Cleanup, deployment and outstanding gates

Each opt-in GPU trial used the confirmed GPU UUID, a 4 GiB allocator cap, a
5 GiB owned-process guard, at least 8 GiB shared free memory, a 90-second worker
limit and a 120-second overall limit. Sampled final-worker memory returned to
zero. Only owned workers/apps/disposable Gazebo containers were stopped; normal
logs remain. Unrelated GPU/container users were untouched.

**The keep-running phone CPU registration host, served UI, tunnel, APK and durable
Library store remain unchanged.** The new UI is built/tested in an isolated static
directory. Viewing artifacts can be added beside the existing console without
restarting it. This is not a continuous GPU deployment; no new APK is required for
a later host-UI deployment. `make build` is the required packaging check using the
existing preserved package-static directory, not a release claim for the new UI.

The original full five-minute/30-minute stability, held-out moving/occluded/similar
object quality, reacquisition, physical-phone/network and physical-robot gates
remain OPEN. A stationary authored room proves this short software/model path and
presentation subset; it cannot establish those missing capabilities or close the
original critical capability review.
