# Direct handoff implementation: actual execution and remaining failure

Date: 2026-11-03. **Startup handoff executed; sustained tracking FAIL.**
The user requested a general systems-design rule in AGENTS followed by implementation.
The [implemented design](../../36-tracking-direct-handoff.md) and
[pre-run contract](experiment-contract.md) keep this an explicit v3 experiment.
V2 remains the default and its historical failures are preserved.

## Traceability and method fidelity

Actual native Gazebo RGB, 960×720, from the existing furnished room → authenticated
browser pin with an operator-supplied box → original SAM 2.1 tiny preview → approved
candidate → original Cutie base-mega seeded on that exact image/mask → newest actual
image through original Cutie → persisted paired output → browser tracking panel.
No renderer identities, canned masks, alternative model or paid API entered inference.
No movement command was issued. This is stationary simulated imagery and local
Chromium desktop/phone viewport emulation, not a physical-phone experiment.

CPU, FP32, 8 Torch threads and original 480-pixel internal Cutie size were unchanged.
The [executed model provenance](model-provenance.json) records source revisions,
checkpoint hashes, actual configuration and framework version. Original source
inspection/material acquisition and paired upstream-example evidence remain in
[the audit](../../35-tracking-bootstrap-audit-and-proposal.md) and
[earlier model execution](../2026-11-02-tracking-freshness/report.md).
No upstream source or model adapter was altered in this implementation.
The [implementation manifest](implementation-manifest.json) records final source
hashes, exact owned container names/image identity and the empty cleanup inventory.

## Actual outcomes

All attempts requested 300 seconds; failure terminated each early. This is not a
five-minute soak PASS. The raw ignored artifacts and their SHA-256 hashes, actual
failure events, per-output timestamps and selected paint records are in
[metrics.json](metrics.json). All observations include their actual image/mask hashes.

| Attempt | Software variant | Time from approval request to first API-observed live | Outputs | Terminal outcome |
| --- | --- | --- | --- | --- |
| `native-first` | Direct handoff with old arrival throttle | 1.100 s | 1 seed + 3 future | `TRACKING_FRAME_GAP`, detected 2.202 s after approval request |
| `native-repeat` | Final v3 feed samples newest raw input | 1.405 s | 1 seed + 2 future | Gap 0.610892 s > 0.6 s; detected at 1.968 s |
| `native-final-repeat` | Same final configuration, fresh selection | 1.369 s | 1 seed + 2 future | Gap 0.724084 s > 0.6 s; detected at 1.942 s |

Those approval timings are measured by the browser script around its POST/cycle;
they exclude earlier SAM preview and are not capture-to-display latency. The first
live screenshot can still show the preceding initialization state because the
panel polls independently. It must not be used as proof of the exact transition.

![Actual age traces; short failures are not sustained performance](timing.png)

The final two handoff inputs were respectively 2.602 s and 2.524 s newer than their
anchors. Original propagation produced future results with publication ages
0.763/0.837 s and 0.832/0.941 s. Seed ages were 2.738 and 2.782 s; seeds are explicitly
initialization-only. Maximum sampled pending work was one in every attempt.
The final runs recorded 15 and 14 pending replacements; no bootstrap replay occurred.

Final-run model calls took 0.491–0.526 s, excluding loading, persistence, polling
and camera age. A nominal 0.5-second model call does not guarantee an input gap
below 0.6 seconds: source arrivals are irregular and an intervening image can be
replaced while the model works. The next actual selected sources exceeded the
configured gap, so the scheduler correctly failed rather than using older history
or ignoring the limit. The code defect in startup and the unresolved temporal
operating envelope are separate findings. These runs cannot attribute poor
segmentation accuracy to a paper, GPU absence or model failure: no ground-truth
accuracy evaluation was performed here.

The first and final runs are **not a controlled speed benchmark**. Their short
traces and differing host timing do not establish a feed performance gain. The
arrival-throttle defect is instead reproduced by the deterministic feed regression.

## Visible results and boundaries

![Actual final desktop failure with historical evidence](desktop-failure.png)

![Actual landscape phone viewport, captured as a scrolling page](phone-failure.png)

The phone screenshot is a full-page capture at a 900×420 viewport, not an image of
all content fitting into one phone screen. The failure and initialization labels
were visually inspected. No physical phone or public tunnel ran in this experiment.

The harness sent Stop after failure and observed zero subsequent outputs over its
1.5-second check. This proves terminal non-resurrection in these runs, **not**
physical stopping or cancellation of an active model call. Active cancellation,
lease expiry during inference, slow-mask storage and worker-state loss are tested
separately with explicitly declared model doubles.

## Verification and cleanup

Regression coverage includes 100 arrivals during initialization, replacement while
inference owns an immutable source, exact approved seed/image, source/config
compatibility, future clocks, gap rejection without historical rescue, monotonic
handoff deadline, Stop/lease races and slow persistence. The feed clock test covers
arrivals at 199/199.5 ms before a 200 ms deadline and a 350 ms write stall; it neither
drops the newest pre-deadline capture nor adds a full post-write sleep.

Default checks/builds, **184 Python tests and 16 browser tests passed**, recorded
in the ignored `runs/tracking-handoff-2026-11-03/` logs. One existing Starlette/httpx
deprecation warning remains. These checks establish software behavior only. The pre-existing 5 FPS requirement,
five-minute run, 30-minute soak, held-out mask/identity quality, loaded/tunnel
scenarios and physical acceptance are not passed by these short runs.

Both owned Gazebo sessions and their CPU workers were stopped after testing:
`20261103-152956-3f4cf34d` and `20261103-153701-7d0a0e7b`. Their exact container
identities remain in the ignored launcher manifests. No container remained under
`io.puppypi.owner=embodied-scout` after cleanup. Existing reusable image/source and
Python environments were preserved; no global prune or unrelated-service stop.
No paid API calls or GPU inference were used. The prior 8/10 API ledger is untouched.

## What is and is not resolved

The startup dependency on catching an advancing history is removed in explicit v3;
the initial mask remains bound to its approved image. Pending work is bounded from
selection onward and the application exposes the true experimental method.
**Continuous tracking remains FAIL under the frozen 0.6-second steady-state gate.**
Do not mark this feature complete or promote the 4-second initial experiment as a
quality certificate. Next work is runtime/temporal-quality evaluation with preserved
counterexamples, not threshold tuning on these failed scenes.
