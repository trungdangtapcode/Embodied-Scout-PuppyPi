# Dedicated phone console: implemented release and actual execution

**Later operational counterexample:** the phone's live camera masked a latched
locomotion deadline fault and disabled Arm. The [case and subsequent repair](review/2026-11-05-latched-gazebo-control-fault.md)
preserve that FAIL and distinguish the replacement's short public-browser pass
from pending sustained/device acceptance. The original results below remain
historical evidence, not a long-running availability qualification.

Date: 2026-11-05. The user authorized implementing/deploying
[the visual/workflow proposal](46-native-feel-console-plan.md).
[The execution contract](47-console-implementation-contract.md) preceded the code.
**Implemented and deployed software/native-Gazebo subset. Actual Android UX is
still unverified; this is not a physical PuppyPi or full feature-quality pass.**

## Actual app, not the design specimen

![Actual native Gazebo Drive after the acceptance movement and acknowledged Stop](research/2026-11-05-console-release/native-drive-900.png)

![Actual native Gazebo Observe with the shared task panel](research/2026-11-05-console-release/native-observe-900.png)

![Actual Room memory UI in the deployed profile: the separate memory worker is disabled](research/2026-11-05-console-release/native-memory-667.png)

![Actual independent Live diagnostics while the preserved archive is full](research/2026-11-05-console-release/native-telemetry-900.png)

These images are real app captures with Gazebo-rendered input. The room is an
authored fixture, the robot assets are Hiwonder's, and gait/KDL control is the
existing project implementation. They are not Hiwonder's walking SDK, a physical
camera, an RL policy or generated UI mockups. The earlier design specimen remains
separate. Raw native observations, geometry and method limits are in
[the results](research/2026-11-05-console-release/native-results.json) and
[the source manifest](research/2026-11-05-console-release/manifest.json).

## What is integrated

The application uses its existing Preact rendering and actual adapters. The
Connection screen remains Capacitor; the remote console remains a separate
same-origin native Android WebView. No competing controller source, Ionic,
Flutter or alternative model/transport was substituted.

- A fixed viewport shell and shared camera/task workspace own layout. Drive,
  Observe, station search and Room memory reuse it; Checklists, Library, Replay,
  tracking, perception and Phone Observer have explicit bounded scroll regions.
  These are the actual features and failures, not prototype placeholder routes.
  Root height alone is not acceptance: camera rectangles/actions are checked.
- Drive retains original held-input/cancel behavior, explicit Arm/Stop and
  authoritative freshness checks. Command stages are expandable; a compact
  readout stays with the exact whole camera image. Camera tools and language/
  sign-out settings have real dialogs. No repeated hero/document header is used.
- Observe leads with camera registration and reuses the real SAM selection
  workflow. Room memory separates Capture, Ask and Execution history instead of
  displaying both forms in sequence. Setup and provenance remain accessible.
  Names/viewpoint grouping remain operator assertions; no identity/world-model
  claim is created by these presentation changes.
- A typed navigation owner holds one overlay and validated workspace/tool
  preferences. Only those enum preferences persist. No dialog, image, selected
  target, prompt, credential, held input or authority is restored from them.
  Late object-history replies are generation-checked. Modal cleanup cannot close
  a replacement overlay through a queued close callback.
- APK 0.2.0 adds a narrow exact-origin/main-frame navigation protocol, independent
  of Capacitor's launcher bridge. A page generation/request ID, one outstanding
  Back and a 750 ms acknowledgement bound prevent late responses navigating a
  replacement page. Timeout produces an explicit recovery/exit choice. Keyboard
  dismissal, tool/overlay exit, Drive and Connection form the proposed hierarchy.
  Back clears input independently; background still destroys the control page.
  Resize is explicit and UI context restoration never restores Arm.

## Live is independent; durable recording still FAILS

The current archive reached its original 64 MiB quota. **It remains full and is
not recording.** No quota, image retention policy or existing evidence was changed
or deleted. This release repairs the incorrect dependency that turned monitoring
into History when recording failed; it does not claim to repair recording capacity.

`/api/telemetry/live` reads a separate collector-owned ring, never SQLite. Admission
is metadata-only and nonblocking, 32 items with conservative bounded structural
validation before retention; serialization stays on the collector. The ring has
both a 1,000-record and 4 MiB bound. It counts admission drops, replacements and
viewer omissions separately. Each stream has its own epoch: an old browser cursor
cannot wait for a restarted host's sequence to catch up. History uses the original
SQLite/MCAP path; Live does not fabricate retained source images or export archive
records using unrelated in-memory ordinals.

Live and archive have separate HTTP admission gates and browser requests. Each
channel has at most one browser request in flight and a 2-second deadline; Live
polls at 250 ms, archive overview at 2 seconds. Current diagnostics show their
sample age/staleness; recorder/collector warnings remain visible. Historical
image lookup and MCAP export remain available through an explicitly selected
History session. Archive saturation/slow reads cannot grant authority or block Stop.

The native release actually runs against the preserved full store. Both native
runs show fresh Live timestamps and an explicit recording failure. Isolated tests
also fail archive reads and quota writes, bound memory/admission, validate restart
cursor replacement and retain original MCAP/image behavior. These are distinct
from a long-duration physical-phone monitoring qualification.

## Acceptance evidence and its limits

| Dimension | Actual result | Remaining limit |
| --- | --- | --- |
| Python | 233 tests pass, including Live failure/overload/restart and bounded startup RPC cases | Synthetic/unit evidence is not robot quality |
| Browser | 42 app tests and 8 scheduler tests pass | Chromium/browser bridge fixtures are not Android hardware |
| Android artifact | 5 Java unit tests, real Gradle APK assembly/signature check; version 0.2.0/code 2 | No device attached in `adb devices`; installation, Back/IME/picker/rotation/background require a phone trial |
| Layout | 30 actual app workspace observations at 900×420, 667×375, 390×844; no root overflow or JS errors; source camera rectangles remain inside the viewport | The matrix includes authored synthetic fixtures; screenshots alone do not qualify every busy/model/error state |
| Primary camera | Production Drive/Observe browser tests meet ≥30% RGB at 900×420 and ≥25% at 667×375; actual native Observe is 35.2%, retaining 960×720 | No source crop; Android usable viewport still needs measurement |
| Native execution | Two fresh normal starts after the startup repair; original Gazebo/ROS path, actual frames and command/Stop | Not exhaustive startup reliability or physical acceptance |
| Native control | First short run moves 3.71 cm, second 3.82 cm; both acknowledge Stop, 0 command rejections/JS errors | Second run separately observes release → zero command while still armed; ACK is not physical stopping |
| Brief displayed rate | Native loopback client samples span 7.2–9.8 FPS across the two short runs | Not sustained FPS, a percentile, mobile-network latency or a physical-phone measurement; no SAM selection inference load |
| Source/artifact delivery | Public HTTPS HTML/JS bytes match the built app; downloaded APK digest/MIME match local artifact; final wheel assets match | HTTPS readiness alone does not establish phone operation |
| SAM registration | Existing original SAM 2.1 tiny CPU worker initializes and reports ready in the deployed profile | No new segmentation/identity quality claim; this release did not run a new SAM selection evaluation |

[Workspace geometry](research/2026-11-05-console-release/workspace-geometry.json)
records scroll ownership, not a claim that all forms need zero panel scrolling.
Global Stop and primary Drive actions remain in the viewport; lists/forms scroll
inside their own regions. Default English, existing optional Vietnamese resources
and original semantic controls/font/icon licenses are preserved.

## Preserved failures and repairs

The first app suite had 15 failures: actual Arm/scene-area geometry defects plus
selectors needing the newly explicit Camera tools/History path. One test also
matched the substring `0 records` inside `500 records`; its assertion was repaired
without changing data. Later suites were 41/42 because Search's child camera still
extended to y=504 despite a clamped root. Fixing the grid item's inherited auto
margin/height and checking its rectangle resolves that defect; no camera was hidden.
The initial Java build also caught a callback referencing an uninitialized final
field; construction was corrected before the verified APK. All failed logs/traces
remain under `runs/2026-11-05-console-implementation/`.

The first deployed native attempt failed before receiving a camera: the world
remained paused while controller readiness waited for physics. Preserve
[the startup case, missing final-log evidence and concrete repair](review/2026-11-05-gazebo-startup-order.md).
The repaired bridge waits for loaded services, unpauses the loaded model and
observes actual feedback before listing controllers. Genuine startup RPCs have
an explicit deadline; a failed startup never selects another renderer. Container
logs are streamed and the exact owned container is removed only after capture.
Two later normal startups pass their recorded subset, without manual unpause.

## Build, deployment and handoff

```bash
make app-build
make app-test
make check
make test
make build
make apk
make phone-gazebo-register GAZEBO_ARGS='--jpeg-quality 50 --relay-port 18768 --data-dir data/gazebo-registration'
```

`make gazebo-setup` is required once after pulling the startup/runtime change;
the run command intentionally rejects a source/image mismatch. The existing
APK build script and environment example now default to version 0.2.0/code 2.
APK checksum: `d6d2345bba1b0ed2cb19cb61ae83b9624d7c79cac4cf6053ac61e653ee14b05e`.
It is debug-signed and requires installation for the new native Back/resize code.
Host-only UI changes use the newly served bundle. URL changes alone need no rebuild.

The current manager is intentionally detached for the user; private URL/pairing/
PID/run metadata lives at `runs/2026-11-05-console-implementation/phone-ready.json`.
The final API/control runtime loaded revision `ca2ab7c`; the later small UI header
correction and exact served asset are separately recorded in the manifest. No
agent motion is sent after user invitation. User data, the older unrelated
18767 simulator and environments remain. Failed/validation containers are gone;
only the final user container and the preserved older simulator remain.

The live static directory temporarily serves the verified APK for phone download.
That ignored copy is not in the Python wheel or Git; a later frontend rebuild
removes it. The persistent artifact is `dist/android/embodied-scout-debug.apk`.
Keep APK download copying after package build, rather than embedding it in wheels.

Recorded-memory API calls, live tracking, identity/search qualification, autonomous
navigation, a learned world model and physical PuppyPi performance were not added
or upgraded by this UI release. The broader critical review and phone issue #1
remain OPEN until their own acceptance gates pass.

The user has now been invited to install and test the current APK. No additional
agent motion/Stop, restart or static rebuild is authorized during that trial;
read-only diagnostics and documentation work may continue. Actual phone feedback
is pending, never inferred from readiness or software tests.
