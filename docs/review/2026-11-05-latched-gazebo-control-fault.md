# Live camera, permanently unavailable control

Status: the phone counterexample is **FAIL**. The repair has software and native
Chromium evidence. Recurrence and actual-phone acceptance are separate gates.
The user authorized replacement of the failed session.

## What actually failed

The user's `image7.png` shows a live Gazebo image, 4.3 displayed FPS and a 532 ms
image-age bound, but disabled Arm and only `Robot unavailable`. Read-only
inspection of that exact session found:

| Signal | Recorded value |
| --- | --- |
| Backend fault | `LOCOMOTION_FAILED: INVALID_OR_MISSED_CONTROL_PERIOD` |
| Simulation interval at failure | 210 ms |
| Configured maximum interval | 80 ms |
| Joint feedback age at failure | 1.636 ms |
| Fault time | 2026-11-04 19:33:47.063526 UTC |
| Camera at later inspection | Available, fresh; approximately 87 ms source age |
| Control at later inspection | Enabled, not ready, disarmed; Stop acknowledged |

The fault happened during the previous night's session and remained latched.
The later screenshot's image age is **not** the control interval that caused the
fault. Camera availability and host connectivity do not establish locomotion
readiness. Neither phone input, model accuracy nor GPU failure explains this
particular disabled Arm button.

`SimulationBridge.run` samples measured joint timestamps in its wall-clock loop.
`ClassicalKdlTrot.step` rejects an interval exceeding its configured maximum;
the bridge records the failure and revokes authority. `GazeboRuntime` propagates
`ready=false`. This is the actual KDL/Gazebo path, not the old OpenCV renderer.
The backend has no in-session fault recovery.

The independent presentation defect: `driveFeedback` replaced the available
backend fault with a generic unavailable message. `DriveFailure` only rendered
errors from attempted commands. Disabled Arm cannot produce such a command,
so the operator never saw the actionable error.

## Resource evidence and limits

The failed session had an eight-CPU Docker quota, `gzserver` with 254 threads,
16 named LLVMpipe rendering workers, and approximately seven CPUs of container
usage in the later snapshot. Its cumulative cgroup statistics included throttled
periods. These are later observations, **not scheduler measurements at the instant
of the original 210 ms fault**. Total thread count alone does not prove contention.

Installed Mesa: `21.2.6-0ubuntu0.1~20.04.2`, actually loaded from
`/usr/lib/x86_64-linux-gnu/dri/swrast_dri.so`, SHA-256
`1650ac1b4728c10abc10619883ad978018cee749368db8fcb41af7f72ebca72b`.
Mesa's original [`LP_NUM_THREADS`](https://docs.mesa3d.org/envvars.html#envvar-LP_NUM_THREADS)
controls software rendering workers. Docker's [`--cpus` quota](https://docs.docker.com/engine/containers/resource_constraints/#cpu)
limits CPU time; it does not configure every library's worker pool.

The same-image diagnostic experiment explicitly selects `LP_NUM_THREADS=2`.
Its early snapshot used approximately three CPUs with 226 `gzserver` threads;
sampled cgroup periods had no throttling. A fresh default-renderer comparison and
sustained full-app experiment are retained separately. Resource contention is a
supported investigation, not a proven sole cause of the original fault.

Fetched official documentation, original logs, image/profile identities, commands
and private raw state are in ignored `runs/2026-11-05-phone-unavailable/`.
Never publish authority tokens or pairing credentials from those raw files.

## Implemented repair

- Drive shows the actual latched simulator error before any Arm attempt. The alert
  explains restart is required and camera availability is independent of control.
- Expandable timing retains the original failure time, observed interval and
  joint age. New runtime records carry the configured maximum interval; the UI
  does not invent an 80 ms constant.
- The managed launcher explicitly configures two Mesa rendering workers, records
  the count in the run profile and supports `--render-threads 1..16`. Invalid
  values fail before container launch.
- The disposable synthetic browser server accepts `PUPPYPI_BROWSER_STATIC_DIR`
  for testing a separate build without modifying an ongoing phone trial's assets.

Gait, native KDL, actual Gazebo physics/RGB, 960×720 image, 10 Hz camera, maximum
80 ms step, feedback/command deadlines and explicit Arm remain unchanged. There
is no fault clearing, threshold increase, automatic rearm, step replay or alternate
renderer. A future missed deadline must still fail explicitly.

The resource change is an operational configuration repair within the same method,
not a hard real-time guarantee. In-session recovery or a different control execution
method would need its own reviewed design.

## Execution and deployment boundaries

The original failed run and logs remain preserved. After explicit restart approval,
the owned failed session was stopped/removed. The complete durable store was copied
to an ignored pre-restart snapshot. The replacement uses the same
`data/gazebo-registration/` store: the existing Library object remains present.
No references, archive evidence or quota failure were deleted.

Code: `6532221` exposes faults; `19c6cce` applies the rendering budget. Native image:
`sha256:aafff7ee664b9fb79f5eeeb860c22917df72198adf61697ad71094ebb7c4a6ef`.
Private connection details and process/run identity:
`runs/2026-11-05-phone-unavailable/phone-ready.json`.

**Before inviting the user**, the replacement's Chromium check used the actual
public HTTPS tunnel and production bundle. Arm, three-second Forward, release to
neutral while armed, and Stop ACK passed; diagnostic displacement was approximately
5.2 cm, with no page errors. An isolated local native run measured approximately
5.4 cm. These evaluator-only Gazebo poses never enter locomotion or perception.

Its instantaneous public-browser readout was 4.9 FPS and approximately 500 ms image
age bound. This is neither sustained FPS nor touch-to-motion latency, P95, or a
physical-phone measurement. Unchanged APK 0.2.0 loads the new host UI.

Early harness attempts that fulfilled HTML directly in Playwright could not open
WebSocket: Chromium returned `ERR_BLOCKED_BY_LOCAL_NETWORK_ACCESS_CHECKS`. They
never tested Arm. Retained isolated execution instead serves the actual build
through a loopback Vite preview/API proxy; replacement preflight uses the actual
public tunnel. No origin policy or browser security check was disabled.

To start the same explicit profile after ending an existing managed session:

```bash
make gazebo-setup
make app-build
make phone-gazebo-register GAZEBO_ARGS="--jpeg-quality 50 --render-threads 2 --relay-port 18768 --app-port 18081"
```

A second manager must fail on the existing store lock rather than run against the
same evidence store concurrently. This command does not authorize stopping another
operator's active trial.

## Acceptance

The [subsequent sustained experiments](../research/2026-11-05-control-fault/report.md)
record 30-minute monitoring, later Arm and a genuine injected deadline fault.
The real fault still disables Arm while independent Stop acknowledges zero.

| Dimension | Evidence / state |
| --- | --- |
| Exact cause of disabled Arm in the phone screenshot | Confirmed latched native backend fault |
| Fault visible before rejected command | Three synthetic viewport regressions pass |
| Image and visible Arm/Stop in bounded layout | Synthetic fault/native healthy screenshots inspected |
| Native Arm → displacement → release → Stop | Isolated and actual replacement Chromium subsets pass |
| Software suite | 239 Python, 45 browser, eight scheduler tests pass; build/check pass |
| Sustained subset | 30-minute full-app monitor and later Arm pass; unlimited recurrence remains unverified |
| Actual phone after replacement | Awaiting the user's new trial; not inferred from Chromium |
| Physical robot / hard real-time guarantee | Unverified |
| Existing 64 MiB recording failure | Preserved, independent of control readiness |

Issue #1 and the original capability-integrity review remain OPEN. Restart restores
startup; the longer experiment and device result must be assessed separately
before claiming this failure cannot recur.
