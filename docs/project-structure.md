# Scout project structure

| Task | Start here |
| --- | --- |
| Verify a signed Android build against the hosted app | `mobile/android/` owns the native Launcher and WebView shell. `tests/acceptance/android/device.py` checks the selected ADB target and reads the installed APK. `connection.py` performs the UI walk. `evidence.py` checks its APK and screenshots during the matrix audit. The [Android charter](../tests/acceptance/android/README.md) defines the required device and host setup. |
| Find a browser workspace | `web/src/app/App.tsx` owns pairing and mounts `OperatorConsole.tsx` for the authenticated session. `WorkspaceTabs.tsx` renders tool navigation. Workspace code and styles live in `web/src/features/<workspace>/`. |
| Trace a drive command | Start at `web/src/features/drive/useRobot.ts`, follow `teach_and_find/mobile/routes/control.py` to `teach_and_find/mobile/runtime.py`, then follow the selected device adapter. |
| Trace camera pixels | `teach_and_find/mobile/media/camera_frames.py` owns the bounded live JPEG buffer, source validation and frozen windows. `runtime.py` coordinates frame publication with motion authority. In the browser, `web/src/features/camera/CameraView.tsx` renders frames and `web/src/shared/latestFrame.ts` bounds image reads. |
| Trace live Gazebo motion on Drive | `teach_and_find/sim/gazebo_device.py` owns the host motion deadline. `web/src/features/drive/useRobot.ts` retains the clock from the painted JPEG request and `DriveStatus.tsx` expires the diagnostic reading before display. The [hosted journey](../tests/acceptance/fleet/operator/drive/drive-motion-readout.md) includes real status delivery after expiry. |
| Diagnose a simulator clock fault | `robot_runtime/puppypi_sim/vendor_sdk.py` captures the fault's sampled simulated and wall intervals. The existing relay passes this record to `readiness.py` for the Compose probe and to `web/src/features/drive/DriveStatus.tsx` for the operator. The [hosted clock charter](../tests/acceptance/fleet/operator/recovery/simulator-clock.md) changes Gazebo's real physics update rate. |
| Change Phone Observer transport | `web/src/features/camera/usePhoneObserverPublisher.ts` owns local media, publishing and request deadlines. `usePhoneObserverFeed.ts` owns the viewer's source, bounded reads and decoded preview. The server mailbox and idle expiry live in `teach_and_find/mobile/media/observer.py`. |
| Change operator authentication | `teach_and_find/mobile/sessions.py` owns validation and session lifetime. `web/src/app/useOperatorSession.tsx` verifies the shared session for Fleet landing and robot pages. `App.tsx` closes the authenticated console on sign-out or revocation. Operator and Admin build separate session instances. |
| Change shared notebook reads | `web/src/app/useEvidenceNotebook.ts` refreshes objects, checklists and reports for the paired console and cancels its read batch on teardown. The Library grid lives in `web/src/features/library/ObjectLibrary.tsx`. |
| Change Admin inventory or controls | `web/src/admin/` owns the Admin UI. `teach_and_find/mobile/admin/` owns its API, inventory and model launch configuration. `worker_process.py` owns the common Admin process lifecycle and ownership pipe. |
| Trace Fleet health and lifecycle actions in Admin | `teach_and_find/mobile/admin/__main__.py` joins Scout's live inventory and the simulator supervisor's operation journal. `web/src/shared/usePolledSnapshot.ts` owns overview reads. `web/src/admin/inventoryRequests.ts` holds pending actions and diagnostics by resource in the authenticated view. `FleetAdmin.tsx` mounts the selected robot's Modules panel. That panel alone reads its inventory and reconciles acknowledgements for its own scope. |
| Resolve Fleet simulator profiles and network aliases | `teach_and_find/mobile/fleet/registry.py` validates the declared IDs and endpoints. `deployment/simulation/targets.py` supplies the Gazebo subset to the Compose supervisor and the operator launch instructions. `tests/acceptance/fleet/simulators.sh` owns the hosted runner's simulator preparation and Compose command. |
| Prepare the experimental bridge CPU placement | `scripts/gazebo_session.py prepare-compose` selects the option and `deployment/simulation/bridge_services.py` partitions the prepared service budget. `robot_runtime/entrypoint.sh` selects combined, world or bridge execution. `deployment/simulation/compose_services.py` validates the layout and counts all services in the Fleet budget. The [obstacle journey](../tests/acceptance/fleet/operator/drive/drive-obstacles.md#vary-only-alphas-software-render-workers) uses this entry point. |
| Change a recording or phone-camera operation | `teach_and_find/mobile/routes/evidence.py` handles transport. `teach_and_find/mobile/media/` owns the evidence operations. |
| Change Scout's live Capture workflow | `web/src/features/replay/useLiveCapture.ts` owns the console's pending acknowledgement and most recent saved capture. `CameraTools.tsx` uses it inline in Observe and inside `CameraToolsDialog.tsx`. The dialog owns its focus and close behavior. Memory selects its own recorded source independently. |
| Trace recording Start and Finish | `web/src/features/replay/useRecordingCommand.ts` owns the explicit command for the mounted robot console. Mounted Camera tools and Replay readers in `recordings.ts` reconcile from current inventory. The recorder in `teach_and_find/mobile/media/recordings.py` owns finalization and the persisted result. |
| Trace Replay selection and deletion | `web/src/features/replay/recordings.ts` polls the recording list. `ReplayConsole.tsx` selects a recording and `ReplaySession.tsx` owns its metadata, playback and deletion. Replay and Mind Palace share `useRecordedImage.ts` for the selected JPEG request, decode, deadline and retry. The [hosted recording scenarios](../tests/acceptance/compose/recording/replay-missing-image.md) exercise this path against the actual recorder. |
| Change checklist assessment or report export | `web/src/features/missions/Inspect.tsx` owns the operator workflow and `web/src/features/missions/inspection-report.css` owns the findings layout. `teach_and_find/mobile/routes/inspection.py` binds each observation to its camera frame and exposes the report API. `teach_and_find/inspection.py` owns the recorded-evidence rules and portable report. |
| Change the scripted demo data | `teach_and_find/sim/demo_evidence.py` owns the authored views and assertions. The `/demo` handler in `teach_and_find/mobile/api.py` admits the operation only in the explicit synthetic profile with an empty library. |
| Change camera registration | `teach_and_find/registration/` owns drafts, edit lineage and job execution. `teach_and_find/perception/sam_image.py` adapts the pinned original SAM predictor for registration and tracking. |
| Change Object comparison | `teach_and_find/mobile/routes/vision.py` owns HTTP admission. `teach_and_find/inference/vision/` owns snapshots, evidence and its worker entry point. The calibrated host composes the supported Admin worker in `teach_and_find/mobile/search_console.py`. |
| Change live tracking | `teach_and_find/mobile/routes/tracking.py` handles HTTP. In `teach_and_find/tracking/`, `feed.py` moves current camera images into the bounded inbox and `service.py` owns durable sessions and generation changes. `worker.py` owns the host process and heartbeat, `runner.py` executes the original SAM/Cutie stages, and `evidence.py` owns content-addressed RGB and mask storage. |
| Change tracking target selection | `web/src/features/tracking/TrackingConsole.tsx` owns the source, preview and approval state. `TrackingSelection.tsx` renders the frozen image and maps touch to source coordinates. `TrackingPromptTools.tsx` renders the mask choices and prompt controls. The [hosted charters](../tests/acceptance/tracking/README.md) exercise the real runtime. |
| Change calibrated station search | `teach_and_find/search/` owns its job service, worker, navigation, transport, verification and publication qualification. `teach_and_find/mobile/routes/search.py` translates operator HTTP requests into those application operations. |
| Change recorded memory or comparison jobs | `teach_and_find/inference/recorded_memory/` and `teach_and_find/inference/vision/` own feature execution. Both use the existing durable job transport in `teach_and_find/inference/queue.py`. |
| Change Room history presentation | `web/src/features/memory/RoomConsole.tsx` owns the overview, selected regions and workspace state. `AskRoom.tsx` owns the question draft, request and saved-answer selection. `RoomEvidence.tsx` renders recorded answers and their evidence timeline. |
| Change Mind Palace status in Scout | `web/src/features/memory/ResearchMemory.tsx` owns the recorded-memory form and result. It uses `web/src/shared/usePolledSnapshot.ts` for one bounded overview request and replaces the pending read after a successful mutation. |
| Change an object's Library history dialog | `web/src/features/library/ObjectHistoryDialog.tsx` owns evidence loading, retry, renaming and archiving for one selected object. The app owns the active gallery and refreshes it after changes. |
| Change reference uploads or Library endpoints | `web/src/features/library/ReferenceUpload.tsx` owns upload progress and the current dialog's feedback. `teach_and_find/mobile/routes/library.py` owns file admission, object routes and image delivery. `teach_and_find/model_sightings.py` reads the original stored model records. |
| Change Room and scene endpoints | `teach_and_find/mobile/routes/room.py` connects authenticated requests to `RoomService` and `SceneService`. The same router is used by Fleet and the single-robot console. |
| Change shared perception models | `teach_and_find/perception/` owns the YOLOE, DINOv2, LightGlue and SAM adapters. `perception/appearance/` owns the AnomalyDINO model, request adapter and separate worker entry point. |
| Change Telemetry collection or archive | `teach_and_find/telemetry/collectors.py` owns psutil sampling and read-only worker heartbeat inspection. Admin reads these adapters directly. `service.py` coordinates collection and recording, `live.py` owns current publication, and `store.py` and `mcap.py` own durable history and exchange. |
| Change archive actions in Scout | `web/src/features/telemetry/useTelemetrySession.ts` owns inventory freshness independently of Live. `useArchiveDelete.ts` checks the selected row at the host before confirmation and cancels a pending check on navigation. `teach_and_find/telemetry/store.py` owns the final mutation guard. |
| Trace fleet selection and switching | `web/src/app/FleetSelector.tsx` reads bounded inventory through `usePolledSnapshot.ts` and submits the selected generation. `teach_and_find/mobile/fleet/` owns the registry, stop-before-switch barrier and scoped private management API. |
| Attach a physical Pi to Fleet | `teach_and_find/mobile/fleet/runtimes.py` composes a physical entry with the existing relay adapter. `scripts/pi_relay.py` manages the per-kit SSH forwards, and `deployment/scout/compose.fleet-physical.yaml` mounts their sockets only in Scout. |
| Replay the streaming experiment | `scripts/experiments/streaming/` owns the synthetic stream host, benchmark, archived-answer launcher and report generator. The browser readback sits under `tests/acceptance/memory/`. |
| Reproduce an experiment | The [experiment index](../scripts/experiments/README.md) identifies entry points for calibrated Search, Object comparison, identity diagnostics, Gazebo and scripted baselines. The [migration charter](../tests/acceptance/experiment-layout.md) exercises the hosted paths. |
| Reproduce a research figure | `scripts/figures/` contains the entry points that read saved Search, matching and identity evidence. Each command preserves the original input requirements. |
| Start or check deployment | `deployment/scout/` builds and hosts the app. In `deployment/simulation/`, `compose_services.py` reads Docker service states, quotas and health, `supervisor.py` enforces lifecycle admission and zero confirmation, and `operations.py` preserves the operation journal and lock across supervisor restart. `deployment/registration/` supervises registration and tracking. The [browser acceptance entry point](../tests/acceptance/README.md#single-robot-compose-regression) launches its own deployments. |
| Change Gazebo preparation or the native launcher | `scripts/gazebo_session.py` owns the documented command and arguments. `deployment/simulation/runtime_container.py` owns image identity, preparation and container arguments. `operator_host.py` opens the store and serves Scout and Admin. `native_session.py` owns startup, child processes and cleanup for native Gazebo. The [layout charter](../tests/acceptance/gazebo-deployment-layout.md) covers both hosted paths. |
| Tear down a Compose simulator pair | `deployment/simulation/compose_teardown.py` verifies the project and prepared directory before running Compose down. `sdk_socket.py` uses the original guest's lifetime lock to reclaim the SDK socket after container removal. The [crash teardown charter](../tests/acceptance/compose/lifecycle/sdk-crash-teardown.md) stops the original SDK and checks scoped cleanup. |

```text
web/src/
  main.tsx                   Operator browser entry
  app/                       Operator composition and navigation
  admin/                     Host administration entry and features
  features/
    camera/                  Camera view and phone observer
    drive/                   Motion input, state and command feedback
    library/                 Object details, observation history and mutations
    memory/                  Room history and recorded memory
    missions/                Inspection, search and waypoint workspaces
    registration/            Camera registration and mask editing
    replay/                  Capture and replay
    telemetry/              Live telemetry, charts and archive
    tracking/               Target selection and tracking presentation
  shared/                    Browser API, locale, controls and image primitives
  vendor/                    Pinned third-party assets

teach_and_find/mobile/
  __main__.py                Local operator CLI
  api.py                     Operator application, lifespan and remaining feature routes
  requests.py, sessions.py   Validated request data and authentication
  runtime.py, devices.py     Camera/control lifecycle and device adapters
  routes/                    Operator protocol adapters
  admin/                     Admin API, inventory and managed processes
  fleet/                     Registry, target switching and scoped management
  media/                     Live camera evidence, recordings and phone camera operations

deployment/
  scout/                     Images and operator/Admin Compose services
    operator-runtime.yaml    Shared operator image, health and listener settings
    compose.single-robot.yaml Single operator and bundled Admin entry point
    compose.fleet*.yaml      Fleet entry point and independent service overlays
  simulation/                Gazebo/SDK Compose services and lifecycle supervisor
    runtime_container.py     Runtime build, identity and Compose pair preparation
    operator_host.py         Operator/Admin host and evidence-store ownership
    native_session.py        Native session lifetime, owned resources and teardown
    compose_teardown.py      Scoped Compose shutdown and release verification
    sdk_socket.py             Unix socket cleanup under the original guest lock
  registration/              Fleet supervisor for host inference workers
teach_and_find/registration/ Camera drafts, mask operations and worker entry
teach_and_find/tracking/     Bounded frame scheduling and temporal worker
teach_and_find/search/       Calibrated station navigation, verification and publication guard
teach_and_find/inference/    Recorded memory, visual comparison and shared Huey consumer lifecycle
teach_and_find/perception/   Shared model adapters and perception primitives
teach_and_find/telemetry/    Shared live telemetry and archive services
scripts/figures/             Plotting from previously recorded research evidence
scripts/provisioning/        Explicit model source, checkpoint and environment setup
scripts/experiments/streaming/ Bounded stream benchmark, readback and report
scripts/experiments/recorded_memory/ Recorded-memory replay, app evaluation and source audit
scripts/experiments/tracking/ Tracking browser workloads, upstream probe and reports
tests/acceptance/            Hosted charters and browser journeys grouped by workflow
  matrix.py                  Single-robot, Fleet and Native catalog entry point
  common/                    Matrix reports, deployment fingerprints, browser evidence and launcher setup
  compose/                   Single-robot catalog, Compose runner and browser journeys
    operator/                Pairing, camera, Drive, workspace tools and full walkthrough
    recordings/              Replay, capture deletion and recording storage faults
    telemetry/               Archive history, quota and collector recovery
    lifecycle/               Browser recovery and disposable Docker Engine ownership
    engine_restart.py        Compose outage orchestration and teardown receipts
  fleet/                     Fleet catalog, Compose runner and compatibility command
    admin/                   Simulator lifecycle, service faults and Admin ordering
    operator/
      drive/                 Directional input, authority loss and obstacle contact
        probes/              ROS/Gazebo evidence, original SDK probe and quota setup
        analysis/            Offline contact, joint and SDK timing reports
      selection/             Fleet handoff and concurrent selection
      sessions/              Independent pairing, expiry and logout
      recovery/              SDK timeout and Scout restart
      layout/                Landscape workspace and input bounds
    evidence/                Media, archives, checklists and recorded memory
    perception/              Registration, tracking and mixed model workloads
    physical/                Mixed Fleet and relay commissioning
    support/                 Shared browser, Admin lifecycle and measured-motion helpers
tests/application/           CLI, evidence records and application behavior
tests/operator/              Console, camera transport, control, memory and telemetry
tests/perception/            Registration, tracking and visual comparison
tests/navigation/            Search, qualification and waypoint contracts
tests/robot/                 Physical relay, vendor SDK and simulator contracts
```

Keep feature-specific code beside the feature. Share a component or service
after its contract has a second real caller. Route handlers validate and
translate HTTP/WebSocket data, while the runtime, adapter or evidence service
owns its behavior. Keep third-party device/model ownership and artifact paths
explicit at the boundary. Continue extracting other feature routes and
worker modules as their application boundaries emerge.

This structure applies the reader-load, boundary and real-behavior verification
principles from Lauren Tan's PStack, inspected locally at revision
`2d63484fd8cfee92618c79d2131d5e53822cb40f`. Folder names and package
boundaries are Scout's own design.
[PStack source and MIT license](https://github.com/cursor/plugins/tree/2d63484fd8cfee92618c79d2131d5e53822cb40f/pstack)

The December 4 pytest layout migration moved 40 files into the five
subsystem directories shown above. Collection before and after returned
the same 333 case identities. The full suite passed after the move.
The before/after inventories are in `runs/tests-layout-d5ScQs9v/`.
Hosted and lifecycle procedures retain their own test directories.

The figure entry points were moved to `scripts/figures/` with their input
and output contracts intact. All eight reproduced PNGs from recorded
evidence. The two before/after renders of the false-positive and identity
figures matched byte for byte. See `runs/figure-entrypoints-81aU8iPo/` for
the figures and SHA-256 record.

The six recorded-memory experiment files now live together under
`scripts/experiments/recorded_memory/`. The before and after source audits
in `runs/recorded-memory-layout-lNjoGCSm/` matched after sorting JSON keys.
Both executed the same nine original upstream entries using the explicit
offline control-flow probe. The seven transport tests also passed. The
paid app experiment and replay commands retain their separate opt-in
requirements. This move did not rerun paid inference.

The five tracking experiment files now live under
`scripts/experiments/tracking/`. The archived-run report reproduced both
PNG figures and the metrics and observations files byte for byte. The
two-page PDF matched after normalizing its creation date. The relocated
CPU probe executed the pinned SAM 2.1 and Cutie sources on the same
12 authored input frames and reproduced all 12 saved mask checksums.
The [hosted duration repeat](80-observation-acceptance.md#december-4-tracking-entry-point-repeat)
also used the relocated browser script and preserved its failed runtime
gate. Artifacts are in `runs/tracking-experiment-layout-dlznkLBv/`.

Model setup entry points now live in `scripts/provisioning/`. Enrollment,
Tracking, Search and Vision share the source-revision and checksum helpers
in `assets.py`. Mind Palace retains its own checkout validation. The five
existing Make setup targets ran before and after the move against the local
original sources, checkpoints and package cache. Their completion outputs
matched, and the shared helper implementations matched. See
`runs/provisioning-layout-PhT0xIt6/verification.json`. These executions
qualify the provisioning paths and do not evaluate inference.

## Hosted Fleet suite layout

The Fleet launcher, catalog and original matrix command stay in
`tests/acceptance/fleet/`. Each
browser journey sits beside its charter under `admin/`, `operator/`,
`evidence/`, `perception/` or `physical/`. Browser setup and measurements
used by more than one group live in `support/`.

`tests/acceptance/common/launcher_owner.py` owns the private run
directory, public launcher lifetime and terminal receipt for Fleet,
single-robot Compose, native tracking, and the calibrated Search and Vision
Admin charters. The calibrated charters share setup and teardown in
`tests/acceptance/common/calibrated-host.sh`. Each runner owns the chosen
deployment and browser entry point. `tests/acceptance/matrix.py` uses
`common/matrix_runner.py` for the Compose, Fleet, and Native catalogs. The
runner snapshots the selected catalog, its launcher files and the shared
owner before any case starts. It reads the browser evidence and teardown
receipt after the owning shell exits. The Native dispatcher delegates to
Tracking, Search and Vision. `common/deployment_fingerprints.py` records
the source and built bundles from each deployed host.
The detached owner receives the lifetime pipe closure when the public
launcher exits and waits for the owning shell to finish teardown.

`operator/drive/drive-loss.mjs` owns the browser journey and motion assertions.
`operator/drive/probes/gazebo-observer.mjs` owns the optional read-only ROS and
Gazebo observer processes and their sample streams. The contact observer
build happens before Fleet startup using Alpha's selected runtime image.
The obstacle journey's `fixtures/drive-obstacles.json` supplies the
browser placements and exact collision models. Its `probes/gazebo-contact-filter.cpp`
samples Gazebo's native contact manager at the physics update boundary.
`robot_runtime/puppypi_sim/world_assets.py` records the explicit observer
element in the generated acceptance world.

The operator layout migration moved 34 source and charter files into the
five workflow directories. The public catalog has the same 38 case names
and runtime profiles. Immediately after the path edits, source checksums
matched after reversing those edits, and all 34 relative JavaScript
imports resolved. The catalog comparison, source mapping and offline
diagnostic results are in
`runs/fleet-operator-layout-XOapTHIl/`. `make check` validates local links
inside the acceptance charters as well as the main project documentation.

The catalog inventories in `runs/fleet-suite-layout-hj3eQ9WX/` contain the
same 25 names and runtime profiles. All 29 relative JavaScript imports
resolved after the move. The [Fleet runner](../tests/acceptance/fleet/README.md#run-the-fleet-browser-matrix)
selects the same Compose layers and retains the existing evidence filenames.
The hosted migration run is `runs/acceptance-matrix-1iocxijm/matrix.json`.
It builds a separate runtime per case from the working tree. It spans the
simulator Stop fixes documented in the [Fleet acceptance report](79-fleet-acceptance.md#stop-followed-by-a-new-arm-before-the-next-sdk-tick).
Use each case's deployment and image fingerprints when attributing its
result to a particular build. The focused Stop reruns are separate entries
in that report.

An audit of the exported evidence found short-lived control challenges in
four journeys' JSON reports. The mixed-offline report now records only
the needed robot status observations. Admin SDK loss, tracking source
restart and concurrent workload reports use the shared Fleet report writer
to omit the challenge field when saving live status. Three archived reports
replayed through that writer retained all other fields. The mixed-offline
retest `runs/acceptance-fleet-EaW59E3m/` passed on a separate Compose
deployment and its report had zero challenge fields. The earlier report
had four. The retest recorded both offline Pi identities, their rejected
frame requests, the Admin outage response and recovered Gazebo readiness.
The before-and-after source digests and report replay are in
`runs/fleet-suite-layout-hj3eQ9WX/`.

The Fleet migration matrix was interrupted during `session-expiry`. The
runner returned 130 and eight case-owned containers remained. The case
inventory and scoped cleanup are recorded under
`runs/acceptance-fleet-SRKQArGD/`, with the final actions in
`recovered-cleanup.log`. The launcher now ignores repeated terminal signals
after teardown begins. The real mixed-Fleet lifecycle probe
`runs/lifecycle-fleet-interrupt-p6qf7_ni/` sent SIGINT during operation and
SIGTERM during teardown. It preserved exit code 130 and confirmed the
owned containers, networks, image tags and listeners were gone. The test
does not identify the sender of the interruption in the earlier run.

The interrupted and unrun cases were reselected in
`runs/acceptance-matrix-p4hbbuvw/matrix.json`. Its first `session-expiry`
attempt reached `Controller fault` before the Admin readiness check.
The next attempt, with the Admin fault details retained on divergence,
passed in `runs/acceptance-matrix-rx_jwl_r/matrix.json`. The exact run
preserved the expired Drive and Fleet picker screenshots, stopped the
held input, and recovered after explicit pairing and Arm. Its test
resources were released. The earlier controller fault remains archived.

All 25 cases in the migration catalog reached a terminal result after the resumed runs.
The [Fleet report](79-fleet-acceptance.md) and
[concurrent workload record](80-observation-acceptance.md#drive-tracking-and-recording-on-the-same-fleet)
retain the original failed journeys. The catalog subsequently added
`sdk-timeout-recovery`. Its separate hosted run passed with the original
SDK and Gazebo. The rollup in
`runs/fleet-suite-layout-hj3eQ9WX/current-acceptance.json` records each
attempt and the owned Docker resource checks. With the later standard-layout
concurrent workload repeat, the latest outcomes are 25 passes and one
failure across the 26 cases. The rollup keeps opt-in diagnostics and the
earlier workload failures separate from the latest catalog total.
