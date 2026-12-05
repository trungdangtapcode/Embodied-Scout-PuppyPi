# Telemetry Console: actual application implementation

**Later deployed failure, 2026-11-05:** the native user session subsequently
filled the 64 MiB archive after 28.4 minutes. Ongoing recording and independent
Live/archive behavior are FAIL; the earlier component/synthetic results below do
not qualify that workload. See [the later audit and preserved counterexample](../../45-controller-monitor-ux-audit.md#newly-observed-deployed-failure-archive-quota-couples-back-into-live).
No prior run results are rewritten by this correction; the deployment restriction
below describes the earlier test phase, before the user's explicit restart.

Started 2026-11-04; continued across midnight into 2026-11-05 JST.
The user approved implementing [the researched proposal](../../43-telemetry-console-research.md).
[The implementation contract](../../44-telemetry-console-implementation.md) was
written before code. **Integrated software/native-simulator subset; not deployed
into the user's still-running phone session and not physical-phone qualified.**

## Actual application, not the earlier standalone specimen

![Actual integrated Signals, isolated Gazebo camera/control session](native-signals-900.png)

![Actual Events inspector with the retained original Gazebo JPEG](native-event-900.png)

![Actual owned-process sampling through original psutil](native-processes-900.png)

These are the actual Preact app on a separate Gazebo backend through loopback
Chromium. Hiwonder robot assets, Gazebo physics/RGB, native KDL and the previously
disclosed custom classical gait remain unchanged. The input sequence was agent
generated on this isolated simulator. It is not a physical-phone/robot trial.

The final browser bundle additionally repairs unit changes and aligns both time
axes. Final disposable-synthetic app layouts:
[900×420](app-signals-900.png), [667×375](app-signals-667.png),
[390×844](app-signals-390.png), [desktop](app-signals-1440.png).
Native runs precede these last presentation-only changes; do not imply identical
bundle hashes. Their raw records and measurement-chain result remain separate.

## Requirement → implemented path → evidence

| Requirement | Actual implementation | Executed evidence / limit |
| --- | --- | --- |
| Signals | Actual host camera age and client FPS/reply durations → bounded raw pages → original uPlot ESM | Both signal groups, shared original cursor/drag selection, resize/destroy and mode-unit regression; Android touch/scanout not qualified |
| Events | Runtime event hook → nonblocking admission → SQLite records plus exact JPEG → immutable session/frame URL | Native Stop/Arm events open original retained camera pixels; missing image returns explicit error/Not recorded |
| Processes | Original psutil Process API, verified host descendants, PID/start identity, warmed CPU samples | Actual host CPU/RSS/threads; no invented per-thread PIDs or Pi/GPU/container readings |
| Worker health | Read-only existing durable worker tables and latest job metadata | Actual existing heartbeat timestamps/status/errors; no model initialized and no quality inference from heartbeat |
| Sessions | App lifespan session → separate versioned SQLite WAL archive | Restart interruption, bounded pages, explicit inactive deletion, retained images independent of Replay |
| MCAP export/import | Original pinned Writer/NonSeekingReader with explicit bounded unchunked profile | Native export → actual import, exact synthetic image preservation and real >6 MiB middleware regression |
| Overload/failure | Count/byte-bounded admission, explicit gap records/status; separate collector/writer and control | Full queue, lock deadline, slow writer, injected full disk, required-framework removal and resource failure tests |

Code entry points: [collector/lifecycle](../../../teach_and_find/telemetry/service.py),
[durable archive/migrations](../../../teach_and_find/telemetry/store.py),
[original MCAP adapter](../../../teach_and_find/telemetry/mcap.py),
[authenticated API](../../../teach_and_find/mobile/routes/telemetry.py),
[bounded browser transport](../../../web/src/features/telemetry/useTelemetrySession.ts),
[workspace](../../../web/src/features/telemetry/TelemetryConsole.tsx),
[original uPlot lifecycle adapter](../../../web/src/features/telemetry/TelemetryPlot.tsx).

The main app now opens this full viewport workspace from **Health**. Signals,
Events, Processes, Sessions and the existing Connection diagnostics are reachable
without adding another long page beneath Drive. Opening still requests Stop;
reading, import, export, pause, zoom and closing never arm or replay movement.
English remains default; Vietnamese strings are in the dedicated locale file.

## Framework fidelity and the one declaration repair

The [original source/material acquisition](../2026-11-04-telemetry-console/manifest.json)
and original-example execution precede integration. Python app/dev dependencies
now resolve directly to the pinned MCAP and psutil Git revisions; `uv.lock`
retains exact source identities. The unchanged author uPlot ESM/CSS and MIT
license are vendored in [the source directory](../../../web/src/vendor/uplot/README.md).
The integration calls original APIs rather than redrawing an imitation chart or
implementing a replacement recording format/resource collector.

The author declaration contains a reserved tuple label `enum`, which TypeScript
7 rejects. Its renamed ESM declaration changes only that label to `values`.
Runtime JavaScript and CSS remain byte-for-byte upstream. Original files remain
in the pinned checkout; the manifest records paired source hashes and this patch.

Project-owned code handles lifecycle, immutable records, transport, SQL,
resource ownership, validation, UI and diagnostic thresholds. This is engineering
observability, not a new AI/paper inference method. Existing perception/tracking
quality and the broader capability-integrity incident are unchanged.

## Bounds, clocks, persistence and failure behavior

- Collector at most 4 Hz, resources at most 1 Hz. Runtime snapshot lock timeout
  3 ms; no model initialization, disk or network within that lock. Diagnostic
  hooks only offer immutable references. Camera/control scheduling is unchanged.
- FIFO admission <=4,096 items **and <=8 MiB reserved bytes**, including a batch
  being written. Reserve the full 256 KiB record budget plus retained JPEG bytes;
  this conservatively bounds objects before serialization. JPEG <=1 MiB;
  writer batch <=64 including an observed gap marker. Overload counts losses,
  persists gaps and marks archive incomplete rather than declaring lossless history.
- Separate `telemetry.sqlite3` schema v1, WAL, 64 MiB logical archive and 96 MiB
  SQLite page limit, 32 sessions. Startup marks abandoned recording sessions
  interrupted. Explicit inactive deletion only; referenced JPEGs belong to this
  archive and survive Replay/mailbox cleanup.
- Live polling has one request in flight and 2 s abort; the server admits four
  telemetry requests and one interchange at a time. Live reads jump directly to
  the newest bounded page after startup/reconnect; skipped older view records are
  counted separately from archive loss and remain in History. No live catch-up spool.
- Pages are configurable 100/250/500/1,000 records, bounded to 2 MiB. Explicit time
  ranges are checked against one hour. Raw page boundaries and extrema are retained;
  no averaging disguises spikes. The browser retains at most its chosen page size,
  with <=240 points per chart. Pause freezes the view; collection continues.
- Both charts share a host-receipt time range. Client durations remain separate
  monotonic measurements. Published time unknown to MCAP uses the specified
  log-time alias with explicit provenance. No phone/server wall-clock subtraction.
- Export <=16 MiB and <=10,000 records; the UI exports the selected raw page.
  Import has a five-second streamed-body deadline, rejects compressed chunks and
  oversized records before SDK decoding, validates presentation fields and uses
  a separate imported history session. No imported value can reach motion control.
- Original images retain exact IDs, timestamps and hashes. An event's latest-known
  image is a reference, not proof the pixels show the event. Missing frames stay
  missing. Resource first CPU sample stays unavailable, never a fabricated zero.

Required psutil/MCAP absence returns an explicit unavailable telemetry API while
independent Stop remains operational. Storage/collector failures remain visible;
a recorder error does not change camera compression, select a substitute or rearm.
External/sibling model workers may have heartbeat/job data without owned-process
CPU/RSS. Pi, GPU and Docker container resource adapters are unavailable; the table
does not pretend the API process represents those machines/containers.

## Actual native run and preserved failures

[The successful isolated run](native-results.json) records **5.19 cm** simulator
translation during a three-second held input, zero control rejections, zero
JavaScript errors and a drained archive queue with zero recorded drops. The
saved snapshot contains 337 host, 68 resource, 19 command, nine client and four
event records. The actual exported snapshot imports **440 records** as history;
the source snapshot and export were collected at different instants, so their
counts are deliberately not conflated. Both source and imported sessions survive
shutdown; the source ends completed with zero gaps.

[Preserved failures](preserved-failures.json) include clipped plot legends,
the author's declaration parse issue, a driver missing baseURL, the initial soak
driver's WAL-stat race, the real native >6 MiB import failure, and the stale FPS
legend on a control plot. These are corrected separately; failures are not erased
or converted into earlier passes. The actual original MCAP bytes and raw camera
archive stay ignored, not committed as a complete recording.

## Sustained recorder evidence

![Actual process RSS and recorded queue peak](sustained-measurements.png)

The [saved sustained measurements](sustained-summary.json) cover about **910 seconds**
on the isolated synthetic camera app, 91 ten-second resource observations,
completed archive status, **zero recorded drops/errors**, maximum queue peak **2**
and joined collector/writer threads. Warm process RSS and thread bounds are in
that summary. Logical stored data is about 20.7 MB. This is the recorder/camera
workload, not a 15-minute active-phone/control or rendering benchmark.
The final inspected first page has 1,000 records; total record count was not
retained, so 1,000 is not reported as the whole archive count. The earlier driver
WAL-stat failure is preserved separately rather than counted as this pass.

## Validation scope and remaining acceptance

See [the execution manifest](execution-manifest.json) and
[validation record](validation.json) for final
source/bundle identities, commands and results. Default tests use isolated
synthetic inputs; native evidence above uses actual simulator physics/RGB.
The sustained-run report records its exact loaded source snapshot. Later history
tail/API-upload, import image-integrity and presentation fixes are separately regression tested; they
must not be retroactively assigned to the earlier soak's source identity.

Still unverified: actual Android touch/picker/background handling of this new
workspace, same-phone telemetry off/on <=10% added control latency, physical Pi
resources and robot acceptance, adversarial/mobile performance at every budget.
No full hardware or issue #1 closure follows. The actual-phone v1 session stays
running unchanged at the user's explicit request; new source/bundle/package
builds and tests use isolated paths. The existing APK can load the new workspace
after a deliberate host deployment; no APK rebuild is required for these changes.

Owned native containers are removed; [exact cleanup](cleanup.json) retains the
user's phone session and old simulator. Environments, upstream sources, private
stores and user images are preserved. No paid API, GPU inference or global Docker
prune was used.
