# Experimental direct handoff for interactive tracking

Date: 2026-11-03. The user authorized implementation after the
[startup audit and proposal](35-tracking-bootstrap-audit-and-proposal.md).
**Implemented experimental profile; continuous Gazebo tracking still FAILS.**
All three actual CPU app runs reached live; all subsequently failed the unchanged
steady-state gap requirement. None completed the requested five-minute run.
See the [execution report and preserved failures](research/2026-11-03-tracking-handoff/report.md).


Later diagnostic preparation: [document 52](52-app-tracking-gpu-test.md) adds an
explicit worker VRAM-budget setting and actual app screen recording. The harness
now requires `PUPPYPI_HANDOFF_URL` explicitly and can validate the actual device;
it authenticates through the API so the recording does not expose a pairing code.
Its new CPU/native preflight reached live and then failed the unchanged gap gate.
A GPU application run remains UNRUN pending allocation clarification; the separate
four-frame CUDA author example is not application acceptance.

## Requirement and implementation

Selection must initialize original Cutie with the exact original SAM mask on the
image the operator approved. It must then process actual subsequent images without
building a live replay backlog. Each displayed mask belongs to its processed image.

The previous v2 bootstrap tried to traverse history in hops of at most 0.6 seconds
until it reached the camera head. On the recorded Gazebo run it never caught up.
The explicit v3 experiment uses **seed → one direct handoff → latest-only live**.
This changes temporal sampling, not SAM/Cutie implementation, precision or weights.
The initial 4-second envelope is an experiment from the previous research grid,
not a validated quality limit. No automatic v2-to-v3 switch occurs on failure.

![Implemented lifecycle with explicit temporal limits](research/2026-11-03-tracking-handoff/lifecycle.png)

| Responsibility | Implementation and invariant |
| --- | --- |
| Configuration | `TrackingSettings` + `tracking_profile.py`: v3 requires an explicit finite initial gap; v2 remains default. Canonical paths still undergo original source/checkpoint validation. |
| Camera boundary | `TrackingFeed`: v3 always offers into a capacity-one raw mailbox. The separate writer samples its newest value at a maximum 5 Hz; persistence time counts toward that period. |
| Model boundary | `FrameInbox`: immutable anchor plus at most one pending future record from pin onward, including preview and approval. A claimed source belongs independently to the worker. |
| Initialization | `TrackingRunner._initialize`: original `InferenceCore` receives the original anchor and approved mask. The saved seed is labeled initialization-only, never live evidence. |
| Handoff | `select_handoff`: select newest actual source, require positive initial gap ≤ configured envelope and current input age ≤1 s. Original Cutie propagates; no mask is pasted onto the new image. |
| Live | Existing latest-only selection retains positive source gap ≤0.6 s. Missing, future-clock or stale inputs fail; an older input cannot rescue an unsupported newest one. |
| Publication | Check generation, status, owner/session expiry and freshness after model work, image/mask I/O and lock acquisition; check age again after commit. Cancellation cannot publish a new success. |
| Presentation | UI/API/export retain each session's own profile, initialization label, actual source/mask and experimental qualification status. |

The general lifecycle, feasibility, time-accounting and evidence rules are now in
[AGENTS.md](../AGENTS.md#mandatory-swe-and-systems-design-discipline). This is a
system rule for startup, approval, warmup, recovery and overload, not a special
exception for tracking.

### Bounds and measurements

Separate capacities: one pending raw camera frame, one writer operation in flight,
one pending model input and one model call in flight. The original anchor is
retained separately. These do not imply one total buffered image in the application.

Unprocessed records are replaced, but persisted evidence files are retained under
the existing 512 MiB per-session accounting limit. The session fails when that
budget is exhausted; indefinite archival operation is not delivered. Wall-clock
capture times measure source age/gaps; monotonic time measures local deadlines.
Source clock synchronization across physical devices remains a separate requirement.

Record model step time, image load, mask persistence, publication lock wait,
capture gap, publication age, sequence skips and pending replacements separately.
`published_unix_ms` is assigned after lock acquisition, just before the observation
transaction commits; it is **not** the browser paint time. The post-commit guard
and separate browser paint events do not turn this field into an end-to-end latency.

The v3 feed also removes an arrival-throttle defect: with two nearly equal 5 Hz
clocks, rejecting a capture arriving just before a 0.2-second boundary can skip a
whole additional camera cycle. Rate limiting the consumer while retaining newest
raw input avoids that aliasing. A virtual-clock regression executes the real feed
and storage boundary; it is not a measured native FPS improvement. The final native
runs still fail after this correction.

## Explicit configuration and reproduction

Use the same profile and source/checkpoint configuration in host and worker shells:

```bash
export PUPPYPI_TRACKING_ENABLED=1
export PUPPYPI_TRACKING_PROFILE=3
export PUPPYPI_TRACKING_INITIAL_GAP_S=4
export PUPPYPI_TRACKING_SESSION_SECONDS=600
export PUPPYPI_TRACKING_SOURCES=runs/interactive-tracking-research-2026-11-02
```

That source path is the existing pinned checkout used for these runs. On a fresh
checkout, use `make tracking-setup` and its actual verified source path instead;
configuration must agree in both processes. CPU runs must set
`CUDA_VISIBLE_DEVICES=-1` before starting the worker. No implicit model download or
GPU-to-CPU fallback is added.

Start the native app using the existing [Gazebo session launcher](34-hiwonder-simulation-integration.md):

```bash
.venv-dev/bin/python scripts/gazebo_session.py run --observation-experiments
```

Set `TEACH_FIND_DATA_DIR` in the worker shell to the **actual printed run directory**
plus `/store`, then run `make tracking-worker`. Other optional AI workers are not
required for this tracking experiment. Default Gazebo remains remote-only without
its explicit observation opt-in.

For the checked-in browser diagnostic, set `PUPPYPI_HANDOFF_RUN` to a new ignored
output directory, `PUPPYPI_HANDOFF_PAIRING_FILE` to that session's private pairing
file and `PUPPYPI_HANDOFF_BOX` to an operator-inspected `[left,top,right,bottom]` box.
Then run:

```bash
node scripts/experiments/tracking/handoff.mjs
```

The script requires local simulation and a ready v3 worker, requests 300 seconds,
drives actual pin/SAM preview/approval, records observations and paints, and stops
its tracking session in `finally`. It does not start/stop the Gazebo launcher or
worker; terminate those owned processes afterward. It issues no motion or paid API
requests. Do not reuse the example box as inferred identity on a different scene.

## Acceptance and remaining work

- Software tests cover bounded work from selection, exact seed binding, newest
  handoff, replacements during inference, invalid gaps/clocks, cancellation, lease
  expiry, worker-state loss and slow persistence. They use declared model doubles.
- Actual original SAM/Cutie execution and entry into live passed on the recorded
  local Gazebo scene. Source/checkpoint provenance and screenshots are retained.
- Continuous five-minute operation **FAILS**. Final runs failed at source gaps
  **0.610892 s** and **0.724084 s**, exceeding the preserved 0.600000-second rule.
  Model execution is not an identity/segmentation-quality measurement.
- Full 5 FPS, held-out temporal quality, arbitrary motion/occlusion, tunnel,
  physical phone/robot and recovery remain unqualified. No earlier certificate
  transfers to this new profile.

Next, measure runtime optimization with the original models and frozen bounds,
and complete the approved held-out temporal-quality study before proposing any
new steady-state envelope. A reduced-frequency CPU mode needs its own explicit
acceptance contract. Raising a threshold or assuming a GPU will fix quality is not
resolution of the remaining failure. The broader integrity review stays OPEN.
