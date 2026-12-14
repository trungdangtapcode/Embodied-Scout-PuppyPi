# Exploration settings

Open **Drive → Console settings → Exploration settings** on the selected robot.
The sliders icon in the top bar opens Console settings. The editor opens on
**VLA limits**. A paired operator can edit the profile with the workers off.
Saving writes a configuration revision to Scout. It never starts a worker,
issues a motion command, adds a robot or initiates a mission.

[Settings entry](research/2026-12-14-exploration-settings/entry.png) ·
[Desktop after saving](research/2026-12-14-exploration-settings/desktop-saved.png) ·
[Landscape phone](research/2026-12-14-exploration-settings/landscape-vi.png) ·
[Portrait phone](research/2026-12-14-exploration-settings/portrait-vi.png)

## What takes effect

The VLA panel groups the four limits that can end or pace an explicitly
started Follow run. The readout shows the largest possible number of calls
for one target and identifies which limit applies. It updates as the operator
types. A short landscape screen uses two columns. Portrait uses a top section
selector. The content scrolls independently of Save and Reset.

| Control | Default | Accepted values | Consumer |
| --- | ---: | --- | --- |
| Max VLA loops | 500 | 1–100,000 | Total attempted calls per robot per Follow run |
| Loops per target | 30 | 1–100,000 | Calls for the current instruction |
| Inference rate limit | 2 Hz | 0.1–10 Hz in 0.1 Hz increments | Maximum call start rate |
| Run time limit | 600 s | 1–86,400 s | Monotonic Follow deadline including frame waits |
| Mapping → Map stream rate | 4 Hz by default | 0.01–120 Hz in 0.01 Hz increments | Next start or resume of the local 3D World stream |

The first call may start immediately. The displayed upper bound is
`min(max_loops, max_loops_per_target, ceil(max_duration_s × inference_hz))`.
One explicit Follow instruction is currently one target and one run.
With the defaults the first target therefore has a budget of 30 calls.
To permit more than 30, raise the per-target value too. A new explicit run
gets its own budget. There is no rolling budget across separate instructions.
The ceiling is a limit, never a promise of model speed or a progress reading.

The host reads a revision before acquiring Follow control. A run keeps that
snapshot even if an operator saves a new one. The current loop reads the
latest camera ID, waits on a repeat of its last input, and charges each
admission immediately before calling the configured model transport.
An error consumes a call and ends the run. Only one request is in flight.
There is no queue of missed calls. Stop or expiry revokes the run's grant.
An in-flight transport can still finish, so a replacement waits for the prior
thread to retire or reports busy. The runtime reports the captured revision,
attempt count, limit and stop reason. The manual single-frame preview and
the separate Hiwonder Follow runner do not use this budget.

The map stream retains its active rate and revision. Calling Start again on
the same already-streaming agent keeps that snapshot. The next fresh start
or resume captures the saved rate. The initial and reset rate comes from
`PUPPYPI_WORLD_MODEL_STREAM_HZ`. A rate is a sampling ceiling. The actual
camera cadence, input quality and worker time still limit integration.

## Plan only

The following preferences round-trip through the same store. They have no
execution path in an autonomous room explorer. The editor labels them
**Plan only** at the point of use.

| Section | Stored preferences | Execution gap |
| --- | --- | --- |
| VLA limits → Model preferences | LightNav-0.5 or MiniCPM-RobotTrack, preserve history, 0–10 retries | Deployment still selects the worker. No history or retry scheduler is started. |
| Mission | Coverage 1–100% (stored as a fraction), 1–1,000 frontiers, 1–3,600 s without progress, return to start | No coverage measurement, frontier planner, reroute policy or return controller |
| Mapping | Save interval 1–86,400 s | No scheduled checkpoints. ARTDECO is the only accepted backend. |
| Team | Enable team planning, 2–16 robots, shared map preference | No spawning, multi-robot coordination or automatic map merging |

## Storage and conflicts

The authenticated routes are `GET` and `PUT /api/exploration/settings`.
The fleet path is `/api/robots/<id>/exploration/settings`. Each robot needs
its own data directory. Paired clients of the same robot share one record
in `exploration.sqlite3`. The first read initializes database version 1.
Revision zero represents defaults until the first successful save.

The read includes the stored settings, current defaults, numeric ranges and
host feature flags. A write submits only `schema_version` (1), `revision`
and the complete `settings` object. A transaction checks the revision and
replaces the record atomically. SQLite waits up to two seconds for a lock.
Unpaired requests fail with 401, malformed profiles with 422 and unsupported
storage or invalid deployment defaults with 503. A stale writer gets 409 and
keeps its draft until the operator chooses to discard and reload.

The editor reads once when opened. It admits a single request at a time
with a ten-second client timeout and no offline queue. A lost acknowledgement
leaves the save unconfirmed. Retrying with the old revision cannot overwrite
a committed update. Reset replaces the draft, then Save commits it. Closing
the editor with a dirty draft prompts for confirmation. Closing during a
pending save waits for the request to settle. Browser reload discards drafts.

## Execution record

The [test charter](../tests/acceptance/exploration/README.md) covers the
operator task and the separate runtime boundaries. The production browser
path runs through [the editor](../web/src/features/missions/exploration/ExplorationSettings.tsx),
[the authenticated router](../teach_and_find/mobile/routes/exploration.py)
and [SQLite storage](../teach_and_find/mobile/exploration_settings.py).
The consumers are [Follow](../teach_and_find/waypoints.py) with its
[captured budget](../teach_and_find/inference/follow_budget.py) and
[the live stream](../teach_and_find/world_model/live_stream.py).

Three isolated Gazebo launches reused the same test data directory. The
[Chromium walkthrough](../tests/acceptance/exploration/gazebo.mjs) paired,
waited for distinct painted Gazebo frames, opened the settings, saved the
four sections, reloaded and explicitly restored defaults. The final launch
used `hiwonder_sdk_qemu_v1`, `joystick-autogait`, `furnished_room_v1`,
a 1.5 Hz camera setting and a drop every fifth frame. The simulation
supplied the RGB stream. The VLA and mapping workers were disabled.

| Launch | Initial revision | Saved | Restored |
| --- | ---: | ---: | ---: |
| 20261214-215158-dcbf6473 | 0 | 1 | 2 |
| 20261214-215808-60faa9d7 | 2 | 3 | 4 |
| 20261214-220216-c4e12ec0 | 4 | 5 | 6 |

The test entered 84 calls, 22 per target, 1.5 Hz and 10 seconds. The UI
showed the time-limited 15 calls. The server also returned coverage 0.88,
map rate 2.5 Hz and team size 3. The observed writes during editing were
two settings PUTs after excluding passive control diagnostics. Control was
disarmed at all three sampled transitions. The screenshots show the saved
test draft on desktop and the restored defaults on the phone viewports.

Local reports are under `runs/exploration-settings-ihaXcCRq/g{1,2,3}-out/report.json`.
The [Python integration tests](../tests/operator/test_exploration_settings.py)
exercise real routing and SQLite. The [scheduling tests](../tests/operator/test_exploration_limits.py)
use controlled transports to exercise failure, Stop, expiry and snapshot
behavior. None of these runs evaluated GPU inference, navigation quality,
mapping accuracy, a physical phone or a PuppyPi walk.
