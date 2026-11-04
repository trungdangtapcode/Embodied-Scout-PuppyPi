# Telemetry Console: signals, events, processes and recorded sessions

**Later approved implementation:** the user subsequently authorized implementation.
Read [the contract](44-telemetry-console-implementation.md) and
[actual app execution](research/2026-11-05-telemetry-app/report.md). The proposal
and component-only states below describe the original research turn.

Date: 2026-11-04 JST. **Research proposal and separate component prototypes;
not an implemented app workspace.** The user asked for historical signal
monitoring like a task manager while testing issue #1. The active phone app is
kept unchanged; research uses a separate environment/static prototype.

The appropriate product name is **Telemetry Console**. A signal plotter shows
numeric values over time; an event timeline shows discrete state changes; a
process/system monitor shows resource usage and worker health. A session inspector
correlates these with the original recorded camera/action evidence. These are
related views of one observability feature, not four completed research features.

## Source-backed proposal and executable design specimen

![Proposed Signals tab, original uPlot over actual recorded native/Gazebo data](research/2026-11-04-telemetry-console/proposed-telemetry-900.png)

![Proposed process tab, actual one-time psutil probe snapshot](research/2026-11-04-telemetry-console/proposed-processes.png)

These are screenshots of a **standalone research prototype**, not the PuppyPi
app. Its signal data comes from the recorded 29-cycle native Gazebo / Chromium
run, round-tripped through original MCAP. Resource rows are actual one-time
psutil measurements of the research process and the owned host API; they are
not a live process monitor or fabricated model-worker readings. The historical
run's zero-error headline does not describe the user's later phone session.

The [self-contained specimen](research/2026-11-04-telemetry-console/specimen.html)
includes the original uPlot bundle with its MIT license. It makes no requests to
the live phone app, sends no motion and does not stream a current camera. Additional
views: [667×375](research/2026-11-04-telemetry-console/proposed-telemetry-667.png),
[portrait](research/2026-11-04-telemetry-console/proposed-telemetry-390.png),
[desktop](research/2026-11-04-telemetry-console/proposed-telemetry-1440.png) and
[recorded events](research/2026-11-04-telemetry-console/proposed-events.png).

## Tools compared and actual reuse status

| Tool | Verified fit | Proposed role / what was actually executed |
| --- | --- | --- |
| [Foxglove Plot](https://docs.foxglove.dev/docs/visualization/panels/plot) and [State Transitions](https://docs.foxglove.dev/docs/visualization/panels/state-transitions) | Synchronized numeric/discrete timelines, topic/message inspection and playback | Workflow reference only. No Foxglove app/code integration executed. |
| [Foxglove embedding](https://docs.foxglove.dev/docs/embed) | Official TypeScript/React embedding documentation exists, marked Pro/Enterprise/Academic | Candidate external integration, not selected as a free drop-in component. The [Studio repository](https://github.com/foxglove/studio) is archived; it is not evidence that the current full client can be copied into this app. |
| [PlotJuggler](https://github.com/PlotJuggler/PlotJuggler) | Official 4.x repository documents interactive time-series/XY plots, recording comparison, transforms and MCAP/stream sources; MPL-2.0 | Useful desktop engineering companion and UX reference. Not installed, built or executed here. Do not confuse the 3.x ROS-plugin line with 4.x. |
| [uPlot](https://github.com/leeoniya/uPlot) | Framework-independent Canvas plotting, original cursor synchronization, data/size/lifecycle APIs, MIT | **Recommended embedded plotter.** Cloned/pinned author code, executed original sync-cursor demo and standalone specimen; no independent chart-algorithm rewrite. |
| [MCAP](https://github.com/foxglove/mcap) | Serialization-independent robotics recording format with original Python writer/reader, MIT | **Recommended recording interchange.** Ran original raw JSON writer/reader, then actual native telemetry round trip. Not yet an app recorder/export path. |
| [psutil](https://github.com/giampaolo/psutil) | Original cross-platform process/system APIs, BSD-3-Clause | **Recommended host resource collector.** Ran original meminfo example and real Process CPU/RSS/thread calls. No production sampler or Pi collector implemented. |

The recommendation is to retain existing Preact and SCOUT styling, call original
uPlot directly from a small lifecycle adapter, keep indexed session/history data
in the existing SQLite architecture, use the actual MCAP SDK for interchange,
and sample owned processes through actual psutil. This is an engineering proposal,
not a paper-backed inference method or a reason to migrate the entire app native.
Sources were verified from official docs/repos, not third-party feature lists.

## Actual source acquisition and execution

See [source/material manifest](research/2026-11-04-telemetry-console/manifest.json)
and [component results](research/2026-11-04-telemetry-console/probe-results.json).
Pinned workspace checkouts:

- `.upstream/telemetry-uplot`: `e9066c18f29593bf60e7b635fe08d271b434b42d`;
  package metadata 1.6.32. Original dist, type definitions, sync/touch demos and
  lifecycle APIs inspected. Author minified bundle measured 79,399 bytes,
  gzip 33,190 bytes in this probe; do not substitute a remembered bundle-size claim.
- `.upstream/telemetry-mcap`: `23d6c627a27ac089d418d9e7f8cdcef9ed86dac1`;
  original Python package reports 1.6.0. Writer/reader, raw examples, setup,
  message timestamp specification and license inspected.
- `.upstream/telemetry-psutil`: `1186ee265daba1d6f57139c2e39a0daf5e0cdb66`;
  built original package reports 8.0.0. Process sampling, CPU interval, RSS,
  examples and license inspected. These are inspected/tested checkout versions,
  not assertions that the latest production release should be adopted blindly.

Execution uses only
`runs/telemetry-console-research-2026-11-04/venv/`; existing application, model and
user environments are preserved. No production dependency declaration changed.

| Component probe | Result and limit |
| --- | --- |
| Original uPlot sync-cursor demo | Five actual charts; unchanged author example. An initial driver incorrectly expected six; preserved as driver failure, not an upstream failure. |
| Recorded-data uPlot specimen | Two charts, 134 actual reports; original constructor, shared cursor indices, `setData`, `setSize`, `destroy` executed. Shared cursor resolved the same index in both charts, and destroy removed both roots. |
| Small-scene render timing | About 15 ms for initial two-chart construction on host Chromium in one run. Not a mobile, 10,000-point, sustained-load or production performance gate. |
| Original MCAP raw examples | Actual writer output read by original reader: `sample_topic` containing the example JSON. |
| Native telemetry → MCAP → reader → plot data | **134/134 messages**, decoded JSON exactly matches input; output about 16 KiB. No model/image stream or durable app-history claim. |
| Original psutil | Meminfo example and two real process snapshots. A deprecated `Process.info` access warned in the exploratory sampler; freeze the supported snapshot API during implementation rather than copying that deprecation. |
| Layout | Both charts and controls inspected at 1440×900, 900×420, 667×375 and 390×844; no document overflow or JavaScript errors in final probe. Initial intrinsic-canvas overflow was corrected in the prototype. |

MCAP's specification requires unavailable publish time to equal log time. The
probe follows that convention **and explicitly records the alias provenance**;
it does not invent a synchronized phone publication timestamp. Log time retains
original host report receipt; client elapsed time remains a separate domain.
The [recorded MCAP file](research/2026-11-04-telemetry-console/recorded-native-telemetry.mcap)
is a component artifact, not evidence of a running application recorder.

Raw sources/materials/scripts/outputs remain in the ignored research directory.
No source patches or GPU/model/API calls. The temporary static server is stopped
after probes; the user's separate phone-control session remains untouched.

## Proposed app organization

Intent: the operator must locate a stall, compare command and result, then return
to controlling PuppyPi. Use the existing graphite/optical-black/amber palette,
Manrope/Barlow type, restrained separators, 4px spacing and 44px controls.

- **Drive:** keep the current compact stages and latency/FPS readouts. Opening a
  diagnostic workspace follows existing explicit Stop/navigation rules. Reading
  history never replays motion or grants a lease.
- **Signals:** choose a small number of series; shared time cursor/zoom; Live versus
  History, pause chart following, reset range and visible source/unit/clock labels.
  On a landscape phone, one bounded work area, not stacked full-page cards.
- **Events:** state transitions, rejected commands, ownership loss, worker/model
  errors and recorder gaps. Selecting an event aligns plots and its recorded frame
  reference. Missing original images say `Not recorded`; never show a newer frame
  as evidence of an older event.
- **Processes:** owned host API/camera/control process, model worker children and
  native container resource sources, PID + process start identity, CPU/RSS, thread
  count, heartbeat/job state and last error. Do not invent separate PIDs for
  camera/control threads. Pi/GPU/container metrics remain unavailable until an
  actual adapter/collector supplies them. No arbitrary process-kill interface.
- **Sessions:** durable run list, source/configuration manifests, gaps, chosen
  interval and export. Metadata, events and plots must refer to the same recording.

Opening/closing panels must not initialize models, start paid inference, alter a
camera backend, change compression or rearm motion. A worker heartbeat is not
model-quality qualification. Plotting a signal does not improve tracking or AI.

## Architecture, clocks and bounds proposed before implementation

1. Reuse the existing actual control traces, camera transfer counters, worker/job
   records and native motion observer. Acquire small immutable snapshots under
   their owning locks; do aggregation, disk and network work outside control locks.
2. Add a separate low-priority collector/recorder. Proposed resource sampling 1 Hz;
   user-visible scalar updates at most 4 Hz; one latest replaceable live snapshot
   per consumer. Bound clients, series and serialized packet size explicitly.
3. Keep ordered recording separate from live chart updates. Proposed archive
   admission capacity 4,096 events, finite batch/deadline/disk quota. Overload must
   count gaps and mark recording incomplete, never create a motion queue, block
   Stop or silently claim lossless history. Exact budgets require validation.
4. Add a new versioned SQLite migration for session index/events and a dedicated
   actual MCAP writer. Preserve existing image/evidence ownership and retention;
   protect referenced original frames independently of Replay cleanup.
5. Record runtime session, command generation, intent, camera session/frame,
   origin, unit, source/receive clocks and uncertainty. A phone elapsed timestamp
   is not a host UTC timestamp. A same-ID intent across rearm is not the same
   command lifetime; the actual phone pilot exposed that observability bug.
6. Read-only history queries are range/pagination bounded. Live buffers may replace
   old inputs; history must preserve/declare missing intervals. Downsampling must
   retain extrema and explicit error markers, not average away a 1-second spike.
7. Create uPlot once per mounted plot, call original `setData` on coalesced updates,
   `setSize` on resize and `destroy` on teardown. Inspect/use the author's touch
   interaction example for mobile gestures; the current pointer-hover prototype
   does not establish Android pinch/zoom acceptance.

Proposed browser limits: two visible plots initially, up to four series per plot,
60-second Live window and bounded history pages. Old telemetry may be retained
on disk, not in an ever-growing browser array. Source failures are unavailable /
failed states; no fabricated zero CPU, GPU memory, ACK, coordinate or FPS value.

## Implementation order and acceptance

1. Freeze data/event/clock schemas and session/generation semantics; test restart,
   duplicate/out-of-order reports and durable read-only history with explicit gaps.
2. Add the recorder and actual MCAP export/import path; pair original SDK output
   with app output and fail explicitly on missing/failed required components.
3. Implement the existing-theme Signals/Events workspace with original uPlot and
   recorded real data before wiring Live. Add psutil ownership-bound collection.
4. Measure collector/renderer resource use, slow readers, 15-minute recording,
   disconnect/reconnect, cancellation, storage exhaustion and retention. Compare
   control latency/Stop with telemetry off/on on the same phone/network. Proposed
   added-control-latency budget ≤10%, not a measured result.
5. Validate actual Android touch/resize/background and historical event-to-frame
   provenance. A source screenshot or standalone probe cannot pass this app gate.

This turn executes genuine component probes and prepares a concrete proposal.
Full dashboard, continuous recording, process-history collection and app MCAP
integration remain **NOT IMPLEMENTED**. The separate issue #1 implementation
and physical-phone pilot are recorded in
[its actual execution report](research/2026-11-04-teleoperation/report.md).
