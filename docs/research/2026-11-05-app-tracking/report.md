# Actual app browser-recording preflight

Date: 2026-11-05. **CPU preflight FAIL; GPU application trial UNRUN.**
See [the prepared experiment](../../52-app-tracking-gpu-test.md).

[Actual PuppyPi app CPU screen recording](puppypi-app-cpu-preflight.mp4).
The video retains browser timing and adds a persistent CPU label. It shows the
native application's real selection, original SAM/Cutie path, painted model
results and terminal failure. It is not an author-example replay, GPU result,
physical-phone measurement or a throughput/quality certificate.

![Actual native app reached live on CPU](cpu-first-live.png)

Native Gazebo 960×720 RGB → app-owned anchor → human-inspected box
`[460, 288, 572, 410]` → original SAM 2.1 tiny preview/candidate → original Cutie
base-mega → persisted image/mask → actual TrackingConsole. No motion, paid API,
model substitute or user-phone change. Original pinned models/FP32/internal-size
480 and the v3 4 s initial / 0.6 s steady / 1 s age contract are unchanged.

The browser requested ten seconds. It observed five model outputs and five paint
events, then `TRACKING_FRAME_GAP` after 2.621 s. The original source/mask identities,
actual timestamps, metrics and paint events are in [execution.json](execution.json).
The supplied stationary room/box is a diagnostic input, not identity truth or a
motion/occlusion benchmark. No GPU inference ran during this preparation.

![Actual failure retained in the app](cpu-failure.png)

The new VRAM-budget environment option is configuration only; all checks, 249
Python tests and package build pass. Browser recording was exercised on this
actual CPU/native run; its authentication does not put the private pairing token
on screen. Disposable CPU worker/app/container were stopped after recording.
The existing phone host/store/tunnel remain unchanged.
