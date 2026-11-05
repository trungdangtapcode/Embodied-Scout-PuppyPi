# Actual PuppyPi application tracking on GPU

Date: 2026-11-05. The user explicitly confirmed GPU use after the allocation
question. **Original SAM 2.1 and Cutie ran through the actual PuppyPi application
on CUDA. A requested 15-second live trial and a final-code 5-second smoke completed.
The full five-minute 5 FPS, held-out quality and actual-phone gates remain OPEN.**

[Watch the actual app GPU screen recording](puppypi-app-gpu.mp4).

![Actual app screen during the GPU trial](preview.png)

This is an actual Chromium recording of the existing app, retaining its original
screen timing. The footer was added on CPU to disclose CUDA, the actual model
pipeline and the short stationary-scene scope. No model masks or intermediate
frames were synthesized. The complete video is 19.68 seconds including selection
and Stop; it is not 19.68 seconds of steady tracking. It contains no private
pairing code: authentication occurred through the app API before navigation.

## Executed requirement → mechanism → visible result

Native Gazebo furnished-room 960×720 RGB → app's exact displayed-frame anchor →
operator-inspected box `[460, 288, 572, 410]` in the real TrackingConsole → original
SAM 2.1 tiny preview → operator candidate approval → original Cutie base-mega seed
on the approved source/mask → original future-frame inference → durable paired
image/mask → actual browser paint. The browser checked the app device `cuda:0`.
Original-model provenance, source/checkpoint hashes and timestamps are retained in
[execution.json](execution.json) and the ignored raw workspace artifacts.

Models, FP32, 480-pixel internal Cutie size, the 4-second experimental initial gap,
0.6-second steady gap, 1-second result-age gate and 5 Hz offer ceiling are unchanged.
This uses the original source/checkpoints already pinned and executed by the
project, not an author-example video, supplied initialization mask or handwritten
tracking substitute. Robot motion was never requested. The room and test box are
authored diagnostic inputs; simulator object labels/poses do not enter inference.

## First actual GPU app run: FAIL, preserved

The GPU ran both models. SAM preview took 0.531 s; later Cutie calls took roughly
26–31 ms. The app nevertheless failed after 1.255 s at `TRACKING_FRAME_GAP`.
The error was a **negative estimated input gap of 0.133 ms**, not model slowness.

Exact database evidence shows the same original camera frame `:33`, the same
image digest and the same original native capture token accepted as stream
sequences 10 and 11. Their receipt-derived capture estimates differed slightly.
`TrackingFeed` checked duplicate IDs only in disposable `tracking_frames` rows;
claim/publish deleted those rows, so it forgot an already-consumed source.
The scheduler correctly rejected the resulting nonmonotonic model input.

This is a project admission/lifecycle defect. It is not evidence of a Cutie paper
failure, incorrect GPU computation, low identity accuracy or a growing FIFO.
The original failed run remains in
`runs/2026-11-05-app-tracking/gpu-approved/`, including video, exact observations,
inbox state, events and resource samples. It was not overwritten by retries.

## Repair and final source

Commit `09b7966` adds constant-size durable last-source identity/fingerprint state
independent of queue removal and model claim/publication. An exact repeated source
is counted and receives no new tracking sequence or evidence-byte charge. Same-ID
conflicting pixels/source-clock metadata fails explicitly. A distinct source with
an invalid camera sequence fails before replacing pending evidence. A genuinely
new backward capture estimate still fails the unchanged temporal scheduler.

The writer now delegates identity decisions to stream admission instead of hiding
same-ID collisions behind a disposable-row query. Original estimated timestamps
are not clamped, rewritten or substituted, and all timing limits remain frozen.
The pre-run repair contract is
`runs/2026-11-05-app-tracking/duplicate-frame-fix-contract.json`.
Existing closed histories are not reconstructed; absent last-source state remains
unknown. New counters count rejections by the new admission code, not a retrospective
claim that older sessions contained no duplicate polls.

## Actual short-run measurements

The 15-second browser loop completed with the session still running; its last
sample was at 14.778 s before the final scheduled wait and Stop. It recorded 74
observations: one seed, one handoff and 72 steady-state live outputs. There were
60 non-seed browser paint events. These measurements are local Chromium/native
Gazebo, not phone/tunnel/network measurements.

| Measurement, 15-second requested trial | Observed |
| --- | ---: |
| SAM preview | 467 ms |
| Steady Cutie step P50 / P95 | 30.1 / 43.7 ms |
| Steady published-output cadence | 5.02 FPS |
| Non-seed browser paint cadence | 4.00 FPS |
| Estimated source-to-browser paint age P50 / P95 | 439 / 558 ms |
| Maximum observed paint age | 637 ms |
| Maximum steady input gap | 330 ms |
| Peak pending model work | 1 |
| Sampled owned GPU process memory | 1,486 MiB |

Output cadence is estimated from first/last steady publication timestamps;
browser cadence uses first/last non-seed paint timestamps. Age subtracts the
host-estimated source capture timestamp from the same-host browser paint clock.
It includes capture/transport/storage/inference/poll/decode stages, but is not a
synchronized physical-camera/phone measurement. The UI polls at 250 ms, so a
5 FPS model output stream need not paint five distinct results every second.
Sampled NVML memory is not a guaranteed true peak; the explicit Torch allocator
budget was 4,096 MiB and the owned-process guard was 5,120 MiB.

After the writer's obsolete queue lookup was removed, a fresh **final committed
code** 5-second GPU application run also completed: 23 observations, 19 total paint
events, two duplicate source admissions rejected, no JavaScript error, and steady
model-step P95 36.4 ms. The duplicate count is actual native execution evidence;
unit tests separately cover claim/completion, reopen, collisions and reordered
pending input. The primary video is the longer 15-second trial; the final-code
smoke's own raw screen recording is retained separately in the workspace.

## Verification, cleanup and limits

`make check`, `make test` (**252 tests**) and `make build` pass. Regressions cover
the preserved 133 us repeat after claim and completion, database reopen, same-ID
collision, pending-newer preservation, unchanged distinct-source backward-clock
failure, and the real writer path's collision behavior. Default tests use declared
fixtures and execute no GPU. Existing original-model adapters were not rewritten.

Both successful GPU app runs returned browser exit 0, requested Stop, retained
stopped session state, and had no resource-guard violation. Each owned worker,
app and disposable Gazebo container was stopped afterward; sampled worker VRAM
returned to zero. Logs/results remain. No unrelated GPU process/container was
stopped. The user's phone CPU registration host, store, APK and tunnel are unchanged.
Only the recorded video was added beside that console for viewing; its actual
HTTPS response digest matches the artifact.

Raw trial directories under `runs/2026-11-05-app-tracking/` are `gpu-approved`
(first FAIL), `gpu-approved-fixed` (15-second PASS subset) and `gpu-final` (5-second
final-code PASS subset). Their independent contracts, source/config identities,
resource traces, API records and original browser recordings remain available.

**Not established:** five-minute/30-minute stability, sustained full 5 FPS gate,
moving/occluded/similar-object quality, calibrated identity or reacquisition,
physical-phone latency/ergonomics, physical PuppyPi operation, or robot following.
The stationary rendered scene proves this app/model path and its short-run timing;
it cannot qualify those missing capabilities or close the original critical review.
