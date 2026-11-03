# Mission Console: implementation and execution

2026-11-03 JST. This implements the next application slice of the accepted
[WonderPi comparison and proposal](../../design/2026-11-03-mission-console/research.md).
The interface is functional. **Continuous tracking on the new Gazebo imagery
still FAILS its freshness gate.** This is not completion of the entire proposal,
physical acceptance or evidence of superiority over WonderPi.

**Subsequent audit correction:** the 19 tracking outputs reported below include
one initialization anchor and **18** subsequent images. The original wording
“19 future-frame observations” overcounts future frames. Raw results are unchanged.
See the [startup audit and proposed repair](../../35-tracking-bootstrap-audit-and-proposal.md)
for the measured failure mechanism and a separate original-Cutie diagnostic.

## Actual interface

These are Chromium screenshots of the real app receiving native Gazebo RGB.
The furnished scene is authored; images below are neither imagegen output nor
physical-phone photos. The previous generated design exploration remains separate.

![Drive, 900 by 420 landscape, actual Gazebo camera](drive-landscape.png)

Drive has proportional joystick and button modes, a 20–60% command cap, explicit
Arm/Stop, capture, fullscreen, recording, Source and Health. The cap scales the
existing configured forward/turn limits; numbers are requested commands, not
measured velocity. Posture and action groups remain unavailable for this adapter.

![Portrait alternative, 390 by 844](drive-portrait.png)

![Replay desktop, persisted captured image and provenance](replay-desktop.png)

Replay reads recorded JPEGs, timestamps, accepted commands and provenance. It
cannot resend commands. Export currently produces metadata JSON; it is not a
portable video/image archive. Full synchronized robot/phone replay is still planned.

![Actual Mind Palace answer and source image](memory-desktop.png)

![Answer reading on a landscape viewport](memory-landscape.png)

## Feature and evidence boundaries

| Workspace | Implemented path | Evidence and remaining limits |
| --- | --- | --- |
| Drive | `DrivePad` → existing `useRobot` heartbeat → control gate → Gazebo relay | Actual accepted proportional command, release/Stop, capture and recording. No measured velocity or physical-phone latency claim. |
| Observe | Original SAM preview/Cutie processing, existing YOLOE/DINOv2 comparison UI, independent phone view | SAM/Cutie ran on Gazebo; temporal acceptance FAIL below. YOLOE identity/search on Gazebo remains explicitly blocked, with no substitute. |
| Missions | Existing station search and checklist services under contextual navigation | Prerequisites exposed. No new autonomous patrol, map reconstruction or Gazebo search qualification. |
| Memory | Saved capture → original recorded-memory service/worker → cited answer | Actual Gazebo image, one description and one question, eight API attempts. Labels for region/view are operator metadata; model answer is not independently verified truth. |
| Replay | Separate schema-v1 SQLite recorder → read-only sample/event viewer and JSON export | Persistence, bounded admission, restart, quota, ownership and failure tests. Not lossless continuous video or synchronized multi-camera replay. |
| Phone observer | Browser `getUserMedia` → bounded authenticated JPEG mailbox → independent view | Actual browser fake-camera API test, expiry/replay/ownership tests. Physical phone, capture-clock synchronization, calibration, inference and cross-camera identity remain unverified/unimplemented. |

The source/method disclosure remains reachable globally. English is the default.
Vietnamese translations are isolated in the optional locale resource. The graphite
instrument visual system is shared across all five workspaces; existing model
algorithms and the robot lease/watchdog are retained.

## Architecture and resource contracts

```mermaid
flowchart LR
  B[Phone browser / Preact] -->|latest direction + heartbeat| G[Existing control gate]
  G --> R[ROS / Gazebo relay]
  R --> C[Latest native RGB frame]
  C --> B
  C -->|immutable displayed capture| S[Separate recording SQLite]
  G -->|bounded nonblocking event mailbox| S
  S --> V[Read-only Replay]
  S -->|explicit selected capture| M[Memory service / Huey]
  M --> W[Original Mind Palace worker / API]
  W --> E[Cited evidence and answer]
  C --> T[Original SAM / Cutie CPU worker]
  T --> P[Mask paired with processed frame]
  X[Second phone camera] --> O[Independent expiring JPEG mailbox]
  O --> B
```

Host Python uses `.venv-dev`; model workers use the existing isolated
`.venv-memory` and `.venv-tracking`. ROS Noetic, Gazebo and rendering stay in the
existing Docker profile. This change adds no model to the camera/control process.
The app is still Preact/TypeScript + FastAPI; it does not require a native rewrite.

| Boundary | Capacity, timing and failure policy |
| --- | --- |
| Joystick | One pointer owner; movement replaces the latest direction. Existing 120 ms heartbeat emits it; release/cancel emits zero. No pointer-move command backlog. Switching workspaces/utility dialogs retains Stop behavior. |
| Recorder | One active session, 32 retained records, 256 MiB logical payload quota, 180 s/session, 1,200 sample ceiling. Samples at nominal 5 Hz; slow writes skip elapsed periods without catch-up. JPEGs are deduplicated for repeated frame IDs. |
| Accepted-command events | 256-entry nonblocking mailbox with explicit dropped count; recording never owns motion authority. Stop/finalization closes admission and drains pending events. Storage failure ends recording, not robot stop handling. |
| Replay | Read-only stored observations; the play button advances samples at nominal cadence. Original timestamps retain gaps; playback is not a timing-faithful video reconstruction. Export has no motion authority. |
| Phone upload | One upload/processing request admitted, 1 MiB/JPEG, at most 1280×720 pixels, 3 s body deadline, strict session/sequence, 5 s expiry. Browser uploads one frame at a time then waits 500 ms; no retry backlog. |
| Phone clocks | Phone capture timestamp retained; host offset/uncertainty and calibration unknown. UI shows receipt age, not synchronized source age. Camera stops on hide/leave; expired sessions require explicit restart. |
| Existing AI | Explicit opt-in only. Required model/source failures remain terminal; outputs retain original frame/mask pairing and evidence limits. |

Host record retention is explicit: delete old evidence in Replay to free admission.
There is no silent automatic deletion. The byte limit counts logical sample payload,
not SQLite filesystem allocation. SQLite may retain free pages for reuse.

## Actual memory run: PASS for this recorded-image workflow

Native session: `runs/gazebo/20261103-042900-4fc92e6d`.
Execution artifacts: `runs/mission-console-2026-11-03` (ignored).
Selected evidence and source revisions: [results](results.json), [hash manifest](manifest.json).

1. Browser requested a bounded forward command through the real Gazebo adapter,
   released it, then requested Stop. Recording retained accepted-command events.
2. Capture pinned the displayed frame as an immutable JPEG with original frame ID,
   capture time and Gazebo provenance. [The exact saved image](saved-gazebo.jpg).
3. Replay reopened that capture; “Use capture in memory” carried its ID into Memory.
4. Original `MindPalaceAdapter` invoked the pinned author implementation. One image
   description succeeded; one question succeeded with that capture as its citation.
5. The durable global budget recorded **8 attempts of the authorized maximum 10**:
   one description and seven question stages. Requested and returned model names
   were `gpt-6-luna`. No second paid run was made.

The question asked which furniture and colored objects were visible in the recorded
image. The answer described a bookcase, sofa, low table/cabinet, blue/red-orange
blocks and books/art, with the actual capture ID. Citation membership was validated;
this single result does not establish general factual accuracy, current room state,
object identity, geometric mapping or a predictive world model.

Mind Palace source revision is `b59be261f9508c3a355a8afa0d495eeba0417d68`.
Existing source acquisition, original invocation and paired integration evidence
remain in [the recorded-memory implementation](../../22-mind-palace-app.md).
No research algorithm was rewritten for this UI slice.

## Actual tracking run: execution exists; freshness acceptance FAIL

![Actual model mask during the repeated run; already delayed](tracking-running.png)

![Same run after the explicit temporal failure](tracking-failure.png)

Original SAM 2.1 tiny and Cutie base-mega executed on CPU using the existing profile
and pinned source/checkpoints. Source revisions are recorded in the manifest;
[the integration design](../../26-interactive-target-tracking.md) records upstream
entry points and checkpoint provenance. Operator box coordinates are manual prompts,
not inferred identity or simulator ground truth.

Preserved attempts:

- First: the worker used an absolute source path while the app stored a relative
  path. Exact profile validation rejected it with `TRACKING_PROFILE_MISMATCH`.
  The browser could not finish selection after that terminal rejection. The fix
  was identical source configuration for both processes, without weakening validation.
- Second: an old box location no longer covered the intended object as the native
  camera view changed. This was an invalid prompt placement, not a quality success.
  The actual output and `TRACKING_CATCHUP_EXCEEDED` failure are retained.
- Repeat: after inspecting the current real camera image, an operator box selected
  the orange object. SAM preview and **19 future-frame observations** were produced.
  Processing steps ranged from approximately **0.325 to 0.653 seconds**. The original
  bootstrap phase did not catch up before its deadline and stopped with
  `TRACKING_CATCHUP_EXCEEDED`. No threshold, input rate or scheduler was changed.

The runs establish real model execution and visible failure handling. They do not
establish 5 FPS, sustained fresh tracking, held-out segmentation/identity quality,
physical following or a completed tracking feature. The final repeat overlapped
other host checks and is not a clean performance benchmark. Diagnose bootstrap
service time and scheduling under controlled paired load before proposing a method
revision; a prettier UI or GPU assumption cannot close this gate.

## Verification and cleanup

- `make check`: PASS.
- `make test`: **172 passed**, one existing Starlette/httpx deprecation warning.
- `make app-build`: PASS; TypeScript and Vite.
- `make app-test`: **16 passed** on the disposable synthetic server.
- `make build`: wheel and source distribution built successfully.
- Added API tests cover capture persistence, worker-offline queued memory without
  invented answers, event ownership, bounded queue, quota/restart, injected slow
  and failed disk writes with Stop responsiveness, phone expiry/sequence/ownership,
  and Gazebo opt-in with identity/search still rejected.
- Browser tests exercise joystick cap/cancel/navigation, recorded capture transfer,
  read-only Replay/reload and fake-camera upload/leave cleanup. Desktop, 900×420,
  667×375 and portrait screenshots were inspected; these are browser viewports.
- Test-owned workers, native app/relay and Gazebo container were stopped/removed.
  The existing reusable Docker image, model environments, checkpoints and evidence
  were retained. Unrelated Docker services and the earlier user's phone session
  were preserved. No public tunnel or physical hardware was used in this slice.

## Reproduce and operate

Normal remote-only Gazebo remains `make app-build && make gazebo`. Pair with the
code printed by that local session. Drive/Observe provide Capture and Record;
Replay provides inspection, metadata export and deletion. Memory/Track require
their optional environments and explicit workers, as documented separately.

For the experimental Gazebo observation profile, launch from the repository root:

```bash
PUPPYPI_MEMORY_ENABLED=1 PUPPYPI_TRACKING_ENABLED=1 \
PUPPYPI_TRACKING_SOURCES=runs/interactive-tracking-research-2026-11-02 \
.venv-dev/bin/python scripts/gazebo_session.py run --observation-experiments
```

In the worker terminals, set `TEACH_FIND_DATA_DIR` to that newly printed run's
`store` directory. Use **exactly the same tracking configuration strings** in the
host and worker. `CUDA_VISIBLE_DEVICES=-1 make tracking-worker` starts the CPU
worker with those exported settings. Prepare dependencies through `make
tracking-setup` / `make memory-setup` if not already present; do not overwrite the
existing environments. `make memory-worker` also requires the configured API key.
Set `PUPPYPI_MEMORY_BUDGET_FILE` to a durable ledger and
`PUPPYPI_MEMORY_GLOBAL_CALL_BUDGET` to the explicitly authorized cap. Starting a
worker is separate from authorizing a new paid experiment; the existing eight-call
ledger must not be reset to extend this turn's authorization.

This opt-in permits recorded-memory/tracking experiments only; it does not unlock
Gazebo identity search or qualify the imagery. Stop the workers and native session
when finished. Physical-phone/tunnel acceptance, posture/actions, synchronized
phone fusion, complete patrol and the tracking temporal failure remain open.
