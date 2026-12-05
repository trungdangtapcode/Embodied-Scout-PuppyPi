# Telemetry Console implementation contract

Date: 2026-11-04. The user approved implementing document 43. This record freezes
the operational details before coding; execution evidence will be recorded separately.

- Keep Preact/SCOUT, original pinned uPlot, original MCAP Python SDK and psutil.
  No change to camera/control transport, safety limits or motion authority.
- Health opens a full viewport Telemetry Console with Signals, Events, Processes,
  Sessions and the existing connection diagnostics. Opening still explicitly stops;
  closing, import, history, zoom and export never arm or replay commands.
- One host telemetry session starts per app lifespan. A separate 4 Hz collector
  acquires a small runtime snapshot with a 3 ms lock deadline. Missing a deadline
  produces an explicit gap, never waits indefinitely or sends a control command.
  Read original psutil once per second, at most 16 owned descendant processes;
  preserve PID/start identity and a null CPU value until a second sample exists.
- Producer admission is nonblocking, FIFO capacity 4,096, item cap 256 KiB, JPEG
  cap 1 MiB. Rejections count gaps and mark recording incomplete. Writer batches
  at most 64 items. No disk, hashing, resource enumeration or network under the
  control lock. Live reads return one current snapshot; no per-client spool.
- Separate SQLite WAL store `telemetry.sqlite3`, append-only schema migrations;
  64 MiB logical archive quota, 96 MiB SQLite page limit, 32 sessions. Quota/storage
  failures are visible and disable archive admission; independent Stop remains.
  Old sessions survive restart, interrupted sessions remain explicitly interrupted.
  Explicit deletion only for inactive sessions; no automatic evidence deletion.
- Preserve exact sampled JPEGs in this store with source IDs/capture times and
  SHA-256. Event frame references are the latest source known at event receipt,
  not proof of event causality. Missing originals say Not recorded. Replay cleanup
  cannot delete telemetry-owned bytes. Do not relabel a later image as an old event.
- History uses ordinal cursors, limit <= 1,000, time range <= 1 hour, response cap
  2 MiB. UI holds <= 1,000 records in one page and <= 240 live samples. No silent
  averaging/downsampling: raw page boundaries and gaps remain visible.
- Export <= 16 MiB, <= 10,000 records through actual MCAP Writer. Export is an
  explicit selected range/snapshot, not a claim of lossless continuous video.
  Import accepts this versioned, unchunked MCAP profile through original reader;
  validate bounded lengths/record count and reject compression before decoding.
  Imported sessions are isolated history, never current runtime state or authority.
- Retain host receipt nanoseconds, client monotonic durations, connection/command
  generation, source frame/session and uncertainty separately. Never subtract phone
  and host wall clocks. Events/measurements do not establish AI quality or physical
  motion. No fake zero metrics for absent Pi/GPU/container collectors.
- Poll console <= 4 Hz, one request in flight, 2 s abort; skip hidden/background
  tabs. Failures stay visible with explicit retry. Unmount aborts requests, destroys
  original uPlot and removes observers/listeners. Pause freezes the viewed data,
  not recording or control. Shared cursor, original drag selection and touch cursor
  plus accessible range controls; no claim of untested Android pinch gestures.

Required validation: persistence/restart; generation and clock provenance; original
MCAP round trip/import rejection; exact historical image after Replay deletion;
missing framework failure; bounded overload/slow writer/client, cancellation and
quota; app browser navigation/resize/English/default states; isolated 15-minute
recording and resource bounds. Same-phone telemetry off/on <=10% added control
latency and actual Android touch/background acceptance remain operator gates until
measured. The existing phone trial stays running unchanged during implementation.

## Subsequent execution

The [actual application report](research/2026-11-05-telemetry-app/report.md) records
implementation, native runs, preserved failures, sustained recorder evidence and
unverified phone gates. Final admission also reserves at most 8 MiB including the
writer batch. Live reads jump to the latest raw page, with view omissions separate
from durable archive gaps. Pages default to 500 with an explicit 100–1,000 control.
The original contract above remains the pre-implementation record.

## Using the integrated app

After deliberately ending the retained phone trial, build the host console with
`make app-build`, then run
`make phone-gazebo GAZEBO_ARGS="--jpeg-quality 50 --relay-port 18768 --data-dir data/gazebo-registration"`.
Open Health in the existing APK; no APK rebuild is required. Do not run the build
or restart against the explicitly retained session while it is still being tested.
Telemetry is enabled by default; `PUPPYPI_TELEMETRY_ENABLED=0` explicitly disables
it without changing camera/control. It does not reconstruct activity from the old
phone v1 session. Data lives in the selected store's `telemetry.sqlite3`.
If storage/session quota prevents a new recorder, delete an inactive session and
restart the host deliberately; no hidden recorder restart or control rearm occurs.

## Admin archive controls

On 2026-12-03 the Gazebo admin gained explicit **Start recording** and
**Stop recording** controls for the current telemetry archive. Live collection,
camera and motion authority have separate lifecycles. Stopping drains the
bounded archive writer and ends the session. Starting creates a new session
while the current Live stream keeps its identity.

**Keep archive & start recording** is available after active storage or session
quota failure while the single retained slot is free. It checkpoints and closes
SQLite, then atomically moves the closed database to
`telemetry-retained/telemetry.sqlite3` in the same store and initializes a new
active database. The retained sessions and original images stay readable and
exportable through the same telemetry API. They are read-only. A second retained
database would exceed this operation's fixed storage budget and is refused.
The active database keeps its 64 MiB logical, 96 MiB page and 32-session limits.

Chromium exercised the deployed action against the existing full Gazebo archive.
All four prior sessions retained their IDs and outcomes, a prior JPEG matched
its original SHA-256, and the new archive received real samples with Drive
disarmed. The isolated Gazebo trial also exercised stop/start and verified that
Live timestamps advance while archive recording is stopped. Evidence is under
`runs/2026-12-03-telemetry-admin/`.

## Camera interruption during Live collection

The [Fleet Telemetry interruption charter](../tests/acceptance/fleet/evidence/telemetry-camera-restart.md)
exercises Admin Stop and Start while Live and recording remain active.
Periodic host samples have no camera age, frame ID or JPEG while the
runtime reports it disconnected. The host receipt and process sampling
remain current. The disconnect event retains its labelled last-known
frame for historical inspection. The new Gazebo camera session joins
the same Telemetry archive and the genuine MCAP export preserves the
camera gaps and both sources.
