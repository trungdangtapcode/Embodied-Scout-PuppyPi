# Walking maps and network tests

**Physical walk remains open.** The board was unavailable for this round.
The requirement is to build a map while the actual PuppyPi advances on
foot. New commissioning software, a recorded camera replay, Gazebo walking
and physical walking have separate results. No autonomous control is involved.
The [scenario record](../tests/acceptance/world_model/README.md) contains
the original gates and the additional counterexamples investigated in order.

## Reading the evidence

The private run directory is `runs/2026-12-13-physical-world/`. Open
`field-examples.html` for ten selected runs, including the interrupted
Reverse. Open `gazebo-review.html` for the 67 trials in the six named
series below. Both work offline. The browser check selected all 67 trials
and decoded 266 captures without external requests. The smaller review
contains 48 captures. Each has a matching JSON export. Earlier diagnostic
runs remain in their own directories. Keep all exports private.

The full review includes 50 passes and 17 failures across revisions.
This is a development record. The trials deliberately mix positive tests,
interruption tests, and older layouts. The aggregate is unsuitable for
estimating a deployment success rate. Compare the trials by scenario.

* All ten `field` trials in this review completed both directions with
  1.09–1.20 distinct browser images/s. The maps integrated 159 images in
  total, including 80 captured during the measured motion intervals.
  The two impaired links reported 376 and 160 dropped packets respectively.
* Five of six `variable` trials completed all four gestures. One stopped
  early during Reverse. The largest pointer-up to zero ACK interval with
  an independent motion join in the review was 1.639 s. The simulated
  body moved another 21.75 cm through the end of that observation.
* At sustained severe loss, only one of four `edge` and three of five
  `extreme` trials completed. Each of the five `measured` trials passed
  the narrower recorded camera-stall exercise.
* All four final idle camera interruptions passed at their respective
  screen sizes. The widget can become temporarily unavailable while
  the image is stale. UI stability does not guarantee uninterrupted motion.

## Source to screen

1. The camera-only profile in `scripts/start_physical_cluster.sh --world-model`
   packages the current Scout, its static UI and relay with checksums in a
   private run directory. It leaves other Scout hosts alone. The optional
   `--manual-drive` profile selects the Hiwonder control path. Starting that
   profile can change posture. Only offline packaging of that variant was
   requested while the robot was absent.
2. The Noetic relay in `scripts/puppypi_ros1_relay.py` pairs the original RGB
   exposure with CameraInfo by exact acquisition stamp and optical frame.
   The mailbox retains one latest image and up to eight metadata records.
   At most 30 ms is allowed for a late pair for an exposure. A late calibration
   must not change an already published image. Keep raw size, K, D, frame,
   source time and relay identity together. See the pinned
   [ROS CameraInfo definition](https://github.com/ros/common_msgs/blob/092bc230c8153dd4cfee0c84c9796cc7e6b09fdb/sensor_msgs/msg/CameraInfo.msg)
   and [usb_cam publisher](https://github.com/ros-drivers/usb_cam/blob/addab4a65fdf65c460fec2cc3eee8fab94699370/nodes/usb_cam_node.cpp).
3. `teach_and_find/world_model/camera_input.py` checks provenance and
   calibration against the session. A raw stream requires the supported
   plumb-bob calibration. Missing, conflicting or incompatible metadata
   prevents mapping. RGB can remain visible. The checked-in head camera
   profile belongs to the simulator and replay. Only live data can establish
   which camera the physical robot is using.
4. `LiveMapStream` samples the newest evidence on a monotonic schedule
   (4 Hz target), one upload at a time, skipping missed ticks. It checks
   source continuity and counts exact repeats and near-static views. Static,
   dark, blurred, LOST and integrated outcomes have distinct meanings.
   The static filter is project logic. The negotiated `jpeg-v1` route sends
   the original JPEG and verifies the hash and session on return. Older
   workers use their declared JSON interface. Unknown protocols fail.
5. A dedicated CUDA worker runs the existing
   [ARTDECO integration](https://github.com/InternRobotics/ARTDECO/tree/bb654395826e50ac9e4671682d901377115a24ce)
   in `teach_and_find/world_model/gpu_worker.py`. Its input is camera
   evidence. The observer reads Gazebo body poses separately for evaluation.
   Visual map units have no independently verified physical metric scale.
6. In **Memory → 3D World**, create a new map and start streaming. Switch
   to **Drive**, then return and use **Pause → 3DGS View → Snap to robot**.
   The view exposes the current session, frame counters and losses. Depth
   image, range and sequence belong to the same worker result. An unchanged
   depth request returns 204 and a mismatched session returns 409. A stale
   response cannot populate a later session. The live RGB view has its own
   clock. `/api/world-model/stream/receipts` records source identity, time,
   upload, age at result, outcome and the accepted pose where available.
   **Map average** divides acknowledged integrated frames by the active
   streaming time for this session. It includes waits, failed frames and
   skips, freezes on pause and resumes with the same session. **Worker
   compute** uses the worker's own processing measurement. Neither rate
   measures the image refresh rate in Drive.

## Repeat the experiments

For an interactive local trial run `make gazebo-field`. It starts
Drive on the low-fps profile without a GPU. Select a different link with
`make gazebo-field FIELD_PROFILE=low-fps-severe`. For mapping use
`make gazebo-field FIELD_PROFILE=field FIELD_WORKER="runs/world-model/$worker_id"`
with the dedicated worker described below. Regular `make gazebo-vendor-sdk`
and its phone variant read the same operator timing values from
`deployment/scout/physical-cluster.env` without adding link impairments.

Use the repo root and a fresh evidence directory for each campaign. The
commands below use a private run and no physical board. No host network
settings change. The graphical tests need the actual Chromium installation
from the web project, the Gazebo runtime and the vendor SDK guest.

```bash
export CUDA_VISIBLE_DEVICES=-1
root="runs/walking-map-$(date -u +%Y%m%d%H%M%S)"
make app-build APP_BUILD_DIR="$root/static"
suite=tests/acceptance/world_model
"$suite/run.sh" "$root" --drive-only low-fps local-01
"$suite/run.sh" "$root" --drive-only display-gap local-02
"$suite/run.sh" "$root" --drive-only idle-gap local-03
"$suite/run.sh" "$root" --drive-only silent local-04
FIELD_VIEWPORT=667x375 "$suite/run.sh" "$root" --drive-only idle-gap local-05
FIELD_VIEWPORT=896x414 "$suite/run.sh" "$root" --drive-only idle-gap local-06
FIELD_VIEWPORT=640x360 "$suite/run.sh" "$root" --drive-only idle-gap local-07
python3 "$suite/report.py" "$root"/gazebo/local-*
```

For interactive Drive append `--serve` after a fresh trial name. Use the
printed pairing file and the printed loopback URL. With the operator link
enabled, `http://127.0.0.1:18087` traverses it. Port 18086 is the direct
host and bypasses those impairments. End the foreground process with Ctrl+C.
The ordinary Gazebo launcher stays clean unless explicit fault options are set.

For mapping, start an **isolated** GPU worker in a separate terminal with
`SCOUT_WORLD_DIAGNOSTIC=1 deployment/scout/world_model/worker.sh`.
Use the exact worker run directory it prints. The project, results and
loopback port 18576 are separate from the normal active map. The runner
checks container identity and the specific diagnostic tunnel and holds an
exclusive lock. Only run one owner at a time. A missing worker fails the
mapping scenario. The Drive-only command never qualifies as mapping.

```bash
worker="runs/world-model/$worker_id"
"$suite/run.sh" "$root" "$worker" clean baseline
"$suite/run.sh" "$root" "$worker" field field-01
"$suite/run.sh" "$root" "$worker" edge edge-01
"$suite/run.sh" "$root" "$worker" measured transfer-01
"$suite/run.sh" "$root" "$worker" mixed mixed-01
"$suite/run.sh" "$root" "$worker" extreme extreme-01
"$suite/run.sh" "$root" "$worker" disconnect disconnected-01
"$suite/run.sh" "$root" "$worker" outage gpu-loss-01
"$suite/run.sh" "$root" "$worker" wall wall-01
"$suite/run.sh" "$root" "$worker" wall-field wall-02
"$suite/run.sh" "$root" "$worker" variable variable-01
FIELD_VIEWPORT=896x414 "$suite/run.sh" "$root" "$worker" field phone-01
FIELD_VIEWPORT=667x375 "$suite/run.sh" "$root" "$worker" field phone-02
FIELD_VIEWPORT=667x375 "$suite/run.sh" "$root" "$worker" variable phone-03
python3 "$suite/report.py" "$root"/gazebo/*/ --json
python3 "$suite/report.py" "$root"/gazebo/*/ --html "$root/browser-review.html"
```

The optional HTML export embeds the original screenshots, including any
visible camera data. Keep it private. Open the file in a browser to switch
between trials and screenshots. Each timeline shows operator presses, the
first paint per image ID and acquisition time for each map receipt. The
callback and paint rates use only the common host observation interval.
The timeline also includes startup and inspection outside that interval.
The live receipt buffer holds 64 records. The report joins overlapping
reads from the same session up to the last selected receipt. It rejects
conflicting frame IDs. Receipts can be fewer than submissions when an
upload is outstanding or interrupted. Violet marks an accepted exposure
after successful relocalization. The exporter refuses to overwrite an
existing file.

The relay is private on 18769. Each network link runs Linux `tc netem`
on loopback in its own isolated Docker namespace with a 1500-byte MTU.
The bridges move bytes through Unix sockets. Delay and random packet loss
act on both TCP directions and can cause retransmissions. The extra GPU
link on 18577 sits in front of the actual SSH forward. The following values
are per direction, on top of existing transport and compute time.

| Profile | Sensor Hz | Omit each 5th callback | Browser | GPU |
|---|---:|---|---|---|
| clean | 10 | no | direct | direct |
| slow | 3 | no | direct | direct |
| omissions | 3 | yes | direct | direct |
| moderate, severe | 3 | yes | named link | direct |
| low-fps, low-fps-severe | 1.5 | yes | moderate, severe respectively | direct |
| worker | 3 | yes | direct | remote |
| mixed, extreme | 3 | yes | moderate, severe respectively | remote |
| field, edge | 1.5 | yes | moderate, severe respectively | remote |
| disconnect | 3 | yes | moderate with interruption | direct |
| outage | 3 | yes | direct | remote with interruption |
| display-gap | 3 | yes | moderate, JPEG requests aborted | disabled |
| idle-gap | 3 | yes | same after acknowledged neutral | disabled |
| silent | 3 | yes | moderate, suspend the link while neutral | disabled |
| measured | 3 | yes | Chromium JPEG transfer delays | direct |
| wall, wall-field | 3, 1.5 | yes | direct, moderate respectively | direct, remote respectively |
| variable | 1.5 | yes | moderate → severe → moderate in one Arm | remote |

Moderate adds 150 ± 40 ms and 1% packet loss. Severe adds 400 ± 100 ms and
2%. Remote adds 90 ± 30 ms and 1%. Sensor omission happens before pairing
with the simulator clock. At 1.5 Hz this leaves a nominal 1.2 Hz before
transport. Actual browser paint cadence varies. Packet drops, omitted
images, client-side request failure, socket loss and SLAM LOST are different
measurements. None of these distributions was fitted to a recorded Pi link.

The separate `measured` experiment reads the sparse operator export from
`runs/2026-12-10-lightnav-physical/offboard-control-diagnostics.json` or
`FIELD_OBSERVATIONS`. There were 26 samples for 25 painted IDs, including
a repeated ID. Chromium applies minimum response latency only to the real
camera GETs. It uses the median transfer time (196.65 ms) before motion,
the maximum (2,620.3 ms) after the first accepted Forward command, and
the median again on release. The test requires a completed delayed JPEG.
This challenges the app with a stall observed in the field. A sparse export
cannot reconstruct the original packets, clock offsets or radio conditions.
Use the automated runner for this and the interruption scenarios. They rely
on the test observer to trigger and end each interruption.

For the packaged rehearsal use a separate foreground terminal for
`tests/acceptance/world_model/replay.sh "$root/ros" kit`, then run
`"$suite/ros/kit.sh" "$root/ros" "$worker" "$root/packaged"`. The real
kit launcher verifies checksums and starts the relay and Scout in a
temporary home. A bridge connects the isolated ROS namespace to the test
host on 18768. The test uses 18083 for the browser. Stop the replay and
worker after testing. Keep private run directories and pairing files out
of version control.

## What changed and why

The run names below are relative to `runs/2026-12-13-physical-world/`.
Gazebo trials live in `gazebo/<trial>`. Keep these directories private.
They include exact camera evidence, network counters and session details.

* **Calibration and identity.** A raw exposure cannot safely inherit the
  last CameraInfo seen. The relay pairs before publication and carries the
  calibration with the exact JPEG. Scout binds the optical model and source
  session at stream start. Late callbacks cannot rewrite a published frame
  or fill a new session with an old result. The replay checks missing and
  conflicting values, changes during streaming and a mismatched checkpoint.
* **Render contention.** In `base-01` the map reached 22 integrated frames
  but two renders returned 409 during the Drive to World transition. The
  worker client now reserves one upload and one operator action, with three
  concurrent reads and up to four waiting. It retires idle connections at
  45 s on the worker with a 60 s keep-alive. A transport failure closes
  the connection. A POST with unknown outcome is never automatically retried.
  The receipt separates write, response wait and read times. The slower
  `combined-13` and `jpeg-01` ingests took 1,989 and 2,884 ms respectively.
  A short worker computation alone does not establish fast delivery.
* **Map resets.** The diagnostic worker in `loss-08` hit its 24 GiB
  container limit after repeated initialization. The new worker retains
  the loaded ARTDECO retrieval components and creates a fresh index,
  keyframe association and map state each time. In `populated-jpeg.jsonl`,
  25 maps with five inputs each completed under the same limit. See
  `populated-before.jsonl` for the earlier growth. Container anonymous
  memory, total cgroup peak and CUDA allocation have different meanings.
* **Operator transport.** The severe-link run in `clean-02` accumulated
  over 13 s of status lag. A browser that acknowledges status now has
  at most three unacknowledged compact snapshots per socket once negotiated.
  Later sends sample current state. A status receipt has no motion authority.
  HTTP retains the full diagnostic. Legacy sockets still get the full status.
* **Camera and controls.** In `drive-03`, 25 of 67 responses duplicated
  an exposure. Two bounded reads can now identify their peer and skip a
  duplicate. A decoded, strictly newer same-session JPEG can retire an
  older transfer. Status alone cannot. An idle visible preview also checks
  for new evidence when notifications stall. The browser budgets the full
  HTTP interval, host age and local dwell for the pixels actually shown.
  It schedules readiness changes even between status packets. A held
  continuous command whose lease already covers the full exposure lifetime
  need not resend that same direction and ID on each status. A new press
  can reuse a still-valid ID. Release and STOP remain independent.
* **Neutral recovery and layout.** In `idle-01` an image read failure
  revoked control after zero had already been acknowledged. A confirmed
  neutral owner can now wait for a new image. No held input gets replayed.
  `screen-06` and `budget-05` showed 44 and about 119 px of camera movement
  from changing notices. Drive now reserves the feedback area and puts the
  specific recovery action in the control panel. A real fault remains
  visible, including its cause and time.

The operator values for camera age, lease and challenge remain **4 s** in
`deployment/scout/physical-cluster.env`. Local SDK RPC and simulation step
deadlines remain 50 and 80 ms respectively. The RPC in `combined-12`
exceeded 50 ms and the joint error in `recover-02` exceeded 0.04 rad.
Those failures remain on record. A successful run cannot rule out
occasional simulator or network stalls.

## Instrumented campaign

These are consecutive attempts with Playwright Chromium 156.0.8078.4,
`hiwonder_sdk_qemu_v1`, the ARM64 joystick-autogait SDK (SHA-256
`00d6c7b31d7e9e1dd688f945d0f550b80a71479382afff384fa2f6c5cac4ff12`),
1 ms Python switch interval and `PUPPYPI_SDK_RPC_TRACE=1`. Each used a
fresh Gazebo session and a fresh map on the isolated remote CUDA worker
`scout-world-20261213165721-e23a370d`. No other navigation model or
motion planner participated. Each trial's `session`, `identities`,
`assets.sha256` and `gpu-worker` bind those components to the evidence.

The first column expands to `gazebo/qualify-NN`. Drops are actual netem
packet counts on the browser and GPU links. A dash means the link was
direct or a movement did not complete. Signed centimetres measure the
simulated body from before pressing through the post-STOP observation.
Numbers in parentheses count different integrated images during accepted
motion. The two interruption tests only evaluate the named recovery path.

| ID | Profile | Drops browser / GPU | Forward cm | Reverse cm | Integrated | Keyframes | Outcome |
|---|---|---:|---:|---:|---:|---:|---|
| 01 | field | 37 / 10 | +59.3 (5) | −50.2 (3) | 17 | 3 | PASS |
| 02 | measured | — / — | +56.5 (8) | −48.6 (6) | 23 | 3 | PASS, stalled response 2,622.9 ms |
| 03 | edge | 48 / 7 | — | — | 3 | 1 | FAIL, early release |
| 04 | extreme | 93 / 16 | +52.3 (4) | −49.7 (4) | 15 | 3 | PASS |
| 05 | disconnect | 31 / — | interrupted | −49.0 (6) | 16 | 2 | PASS, 5.561 s operator outage |
| 06 | outage | — / 20 | +52.4 (1) | — | 4 | 2 | PASS, 6.774 s GPU link outage |
| 07 | clean | — / — | +55.4 (8) | — | 19 | 2 | FAIL, SDK timeout in Reverse |
| 08 | mixed | 36 / 15 | +53.5 (4) | −45.5 (4) | 15 | 2 | PASS |
| 09 | extreme | 39 / 7 | — | — | 4 | 1 | FAIL, early release |
| 10 | field | 33 / 11 | +48.3 (5) | −48.9 (4) | 18 | 3 | PASS |
| 11 | edge | 32 / 4 | — | — | 3 | 1 | FAIL, early release |
| 12 | extreme | 82 / 16 | +55.1 (5) | −52.1 (5) | 18 | 3 | PASS |

Six of ten two-way traversals met all gates. Both interruption tests
met their own gates. All 12 sampled Drive layouts had 0 px vertical
camera shift. In particular, this measures geometry in Chromium. The
enabled state can still change as images expire. This test does not
measure a physical display or guarantee continuous controls.

* In 01, 42 callbacks minus 9 deliberate omissions produced 33 distinct
  browser images in 28.533 s (1.16 Hz). The map integrated 17 exposures
  and averaged 0.75 FPS during streaming. Worker compute showed 26.36
  FPS. In 10 the browser displayed 31 unique images in 27.272 s (1.14 Hz).
  The map integrated 18, averaging 0.78 FPS. Across these two field walks,
  the first observation of acknowledged zero came 381–405 ms after the
  release. This timing includes the independent observer's polling delay.
* The six complete traversals provided 57 integrated exposures during
  motion. Each had a ModelStates observation within 14 ms of acquisition.
  Compare positions over the same first and last matched exposure, since
  the camera rarely samples the full motion. In 01 the body advanced
  49.98 cm between the paired exposures and the visual map advanced 0.755
  map units. Reverse gave −20.58 cm and −0.333 units. With the existing
  floor estimate and an assumed 0.12 m camera height these become +49.08
  and −21.69 cm. The greatest absolute difference across the 12 paired
  legs was 3.20 cm (10, Forward, +39.33 vs +36.13 cm). This is a
  simulator-specific check with an assumed height. True scale, drift
  and geometry on a walking PuppyPi still need independent measurements.
* In 03 the first drive used exposure 34. Chromium released the hold at
  +1.708 s before exposure 36 painted at +1.888 s. In 09 it released at
  +2.613 s. Exposure 80 took 2.776 s to transfer and carried another
  0.484 s at the host. In 11 one request took 2.85 s and its peer hit
  the four-second deadline. Both edge attempts failed. A later recovery
  cannot make an interrupted four-second gesture a pass.
* The unmodified local deadline failed once with a 50.202 ms response
  at decode, even on the direct browser path (07). Step time was 20 ms,
  joint age 4.53 ms. The matching ARM guest record spent about 20 ms
  between host send and header read, then about 29 ms until send returned.
  This trace does not isolate the scheduling cause.
* In 05 loss while holding triggered a stop. After reconnect a new Arm
  and a new gesture were required. In 06 the stream stopped with an
  explicit worker error while Drive, release and STOP remained available.
  The test restored transport and explicitly restarted mapping. The one
  matched image in that interrupted leg is insufficient for a walk pass.

For reproduction run `python3 tests/acceptance/world_model/report.py
runs/2026-12-13-physical-world/gazebo/qualify-?? --json`. Per-run
`walk/` contains the gestures, WebSocket timeline, HTTP durations,
painted IDs and ages, map receipts, independent body poses, UI screenshots
and completion or failure. The report preserves the first failure.
Random packet losses vary between repetitions.

## Deployment logging and slow links

The nine following attempts used the same SDK hash, profile, 1 ms switch
interval and four-second operator windows with the default
`PUPPYPI_SDK_RPC_TRACE=0`. To repeat the instrumented series set this
variable to 1 before starting the runner. Each row starts a fresh map.
The paint rate counts distinct image IDs during the observation interval.
The last two columns refer to the full session and include startup.

| Trial | Link | Browser / GPU drops | Paint Hz | Forward cm (images) | Reverse cm (images) | Integrated | Result |
|---|---|---:|---:|---:|---:|---:|---|
| normal-01 | clean | — / — | 6.26 | +56.4 (9) | −49.5 (11) | 36 | PASS |
| normal-02 | field | 43 / 15 | 1.17 | +58.3 (5) | −51.9 (3) | 17 | PASS |
| normal-03 | edge | 72 / 15 | 0.83 | +56.7 (5) | −40.9 (3) | 23 | PASS |
| normal-04 | extreme | 37 / 4 | 0.77 | — | — | 2 | FAIL, Forward ended early |
| normal-05 | clean | — / — | 6.36 | +55.6 (9) | −52.2 (7) | 27 | PASS |
| normal-06 | mixed | 56 / 16 | 1.66 | +60.8 (6) | −50.0 (5) | 20 | PASS |
| normal-07 | edge | 38 / 6 | 0.71 | — | — | 3 | FAIL, Forward ended early |
| normal-08 | clean | — / — | 6.41 | +55.8 (9) | −47.7 (7) | 29 | PASS |
| normal-09 | extreme | 68 / 15 | 1.01 | +48.0 (4) | −44.6 (4) | 16 | PASS |

Seven traversals completed. All three clean trials passed. The highest
observed SDK RPC time in the nine trials was 41.10 ms. This does not
establish why the earlier 50.202 ms overrun occurred. The seven complete
walks had 87 integrated exposures during motion and a maximum pairing
gap of 13.63 ms. All 14 paired legs agreed in direction. The mean absolute
difference between floor-scaled estimates and measured displacement over
each paired interval was 1.99 cm, with a maximum of 5.22 cm in
`normal-08` Reverse. This is a short-range check in one simulated room.
It cannot establish accuracy on another floor, with other camera heights,
or during long trajectories.

Both severe settings had one completion and one interruption. In
`normal-04` the next two reads took 3.154 and 2.859 s. The hold ended
1.103 s after pointer-down. The next paint arrived at 1.319 s. In
`normal-07` the corresponding instants were 2.210 and 2.339 s. Image
age includes time before the press. These failures remain open even
though all nine sampled Drive layouts had 0 px vertical camera shift.

The Drive-only series addresses different boundaries. In `boundary-01`
and `boundary-04` the browser link was silent for 2.809 and 2.908 s.
The UI withheld input while stale. Holding across restoration did not
submit a queued gesture. In `boundary-02` and `boundary-05`, aborting 35
JPEG requests while neutral allowed a fresh press after recovery on the
same Arm. In `boundary-03`, aborting 25 during a hold stopped the command
without replay. In `boundary-06`, low FPS with severe packet impairment
permitted +37.8 cm before the subsequent Reverse gesture ended early.
This last test failed. None of these six ran a mapping worker.

## Losing sight of the room

Use `wall` and `wall-field` only in the isolated simulated room. Chromium
issues two right turns and three forward presses, releases input and uses
STOP. It inspects the wall and the map for another five seconds. It then
backs out in three presses and turns left twice. The test observes visual
recovery for at least four seconds before pausing the same map. It does
not issue a manual alignment or relocalization request. The worker can
still invoke its own immediate retrieval on a miss.

The first probe `visual-01` reported a failed assertion. It expected the
session state to change to LOST. An ACTIVE session actually keeps taking
images while its tracking fields can report loss. At the wall there were
25 consecutive misses without a match. The original map marker still said
ACTIVE and the test never drove back. The revised marker and 3DGS action
identify the last known pose while tracking is lost. The badge clears on
a fresh estimate. Raw session state stays available in the API.

| Trial | Link | First loss seen after | Wall → paused integrated | Wall → paused Gaussians | Tracker misses / unmatched | Result |
|---|---|---|---|---|---:|---|
| visual-02 | wall | Forward 3 | 32 → 51 | 128,092 → 167,892 | 6 / 5 | PASS |
| visual-03 | wall-field | Right 2 | 10 → 27 | 70,469 → 117,733 | 35 / 34 | PASS |
| visual-04 | wall | Forward 2 | 32 → 56 | 143,621 → 187,264 | 7 / 6 | PASS |
| visual-05 | wall-field | Right 2 | 12 → 28 | 83,090 → 116,337 | 31 / 30 | PASS |

The first-loss column refers to the first post-gesture sample with a
nonzero loss streak. Both slower trials lost tracking during a turn and
recovered on the first left turn back toward mapped features. All four
held their integrated and Gaussian counts at the wall. Recovery means
renewed integration. It cannot establish the absolute pose after return.

Each run had one more initial tracker failure than final unmatched
submission. In `visual-02`, exposure 140 had `relocalized=true` and
`outcome=INTEGRATED`. The initial dashboard called both counts lost.
The later two runs checked the distinct labels against the full receipt
history. **Tracker misses** counts initial registration failures,
**Unmatched** counts failed submissions after relocalization and the
red **Lost** indicator reports the current run of unresolved misses.
For `visual-05`, 73 JPEG submissions yielded 28 integrations, 30
unmatched images and 15 sharpness rejections. The quality filter's
`MOTION_BLUR` can also trigger on a featureless wall. The 30 unmatched
receipts carried no pose or keyframe. The returning 896 × 414 view
also kept the agent row inside its container. See
`walk/wall-history.json`, `wall-still.png`, `back.png` and
`recovered-compact.png` in the last two trials.

Walking checks repeated after each label change. In `result-01` and
`result-03`, the field link delivered 1.14 and 1.18 distinct paints/s.
Forward and Reverse measured +55.3/−52.5 and +55.5/−48.8 cm. Both
passed. Under the transfer durations from the historical client export,
`result-02` and `result-04` each completed a delayed JPEG in about
2.624 s. Both passed, measuring +58.3/−50.6 and +58.5/−49.5 cm
respectively. The measured profile isolates browser JPEG delay. It
does not also impair the GPU or command socket.

## Changing reception while the robot walks

In the `variable` scenario a single Chromium session controls the original
Hiwonder SDK in Gazebo, with a real ARTDECO stream throughout. Start at
1.5 Hz with every fifth callback omitted. Change the browser link from
moderate to severe during Forward and back to moderate during Reverse,
then repeat both movements. The GPU link stays impaired independently.
There is one Arm, a separate release for each press, a neutral interval
longer than five seconds between pairs, and one final STOP. In the table,
travel is the signed Gazebo body displacement in cm including the
post-release observation, and drops are actual packet counters.

| Trial | Severe s | Drops browser / GPU | Paints/s | First pair | Second pair | Integrated / receipts |
|---|---:|---:|---:|---:|---:|---:|
| variable-01 | 7.491 | 51 / 27 | 1.13 | +58.94 / −57.44 | +56.25 / −60.35 | 28 / 28 |
| variable-02 | 7.579 | 47 / 15 | 1.10 | +59.56 / −56.89 | +58.57 / −61.85 | 28 / 28 |
| variable-03 | 8.161 | 42 / 28 | 1.13 | +69.13 / −56.52 | +55.42 / −63.43 | 32 / 32 |
| variable-04 | 8.343 | 45 / 21 | 1.03 | +71.49 / −56.71 | +49.93 / −56.96 | 31 / 31 |

The first three desktop sessions completed the four gestures. The first exposed a UI issue.
The hint appeared for about 250 ms, vanished, and appeared again for
roughly 700 ms. Drive now holds one explanation while continuous control
is armed. Direction availability can still change immediately. The next
two runs sampled one hint and 0 px vertical travel for the image and
Arm button. Neither sampled a disabled direction while armed. The
independent idle interruption below exercises that transition.

**A successful hold can still end late.** In `variable-03` Forward 1,
Chromium recorded pointer-up at 1797185775265 ms. Playwright observed
the outgoing release 4 ms later. Scout recorded a zero command
acknowledgement 1,264 ms after pointer-up. The first independent poll
showing it arrived another 50 ms later. The simulated body moved +15.55 cm
between pointer-up and the observation at +3,157 ms. This is a projection
onto the heading at release, using the closest independent ModelStates
samples within 50 ms. The ACK measures command handling. It cannot
establish when the body stopped or isolate an individual TCP retransmission.
See `gestures.json`, `wire.jsonl`, `result.json` and `variable-poses.jsonl`
in the trial's `walk/` directory.

The fourth run used the updated layout at 896 × 414. Forward was dimmed
for approximately 900 ms after release. Its hint stayed visible and the
button and image had zero vertical travel. All four gestures completed on
one Arm with 7, 5, 5 and 5 paired integrations. The final map contained
four keyframes and 64,496 Gaussians. In Forward 1 Playwright observed
release at +12 ms but the zero ACK followed at +1,639 ms. Measured travel
in the 3,575 ms after pointer-up was **+21.75 cm**. This used two independent
pose samples within 10.32 ms of the requested times. The other three zero
ACKs arrived after 131, 342 and 383 ms. The intermittent delay remains open.
The separate 896 × 414 `result-11` field trial produced +55.67 and −49.69 cm
with 14 integrated frames, seven of them matched during the two holds.

`variable-05` **failed** on the first Reverse in the 667 × 375 viewport.
The browser had painted exposure 22 about 922 ms before the press, with a
conservative age of 2,410 ms at paint. That left about 668 ms of usable
image time. The outgoing release was observed at +673 ms. Exposure 24
painted at +1,046 ms. The observer saw zero at +1,213 ms while Playwright
was still holding the button. The browser link was still severe. The map
had 10 integrations, 11 submissions and no unmatched frames at failure.
No UI layout shift was sampled. The transport failure interrupted the
scenario before the remaining gestures and render check.

In the repeat `variable-06` the severe interval lasted 6.993 s.
The two links lost 58 and 22 packets. The same viewport completed
+57.76, −58.23, +55.89 and −61.13 cm, with 5, 4, 5 and 4 paired images.
The map integrated 29 frames across five keyframes and 63,656 Gaussians.
These links use independent random loss, so the repeat does not erase
the earlier failure.

In `variable-04` and `result-11` the map panel opened with part of the
3DGS result below the fold. In the next two `field` trials Chromium
scrolled the render into view, checked that the decoded image fit, selected
Top-Down, scrolled the canvas into view and checked the whole legend.
Both passed. On 896 × 414, `result-12` measured +55.65 and −49.04 cm
with four and three integrations during the holds. On 667 × 375,
`result-13` measured +55.23 and −49.14 cm with five and three integrations.
Both had 14 integrated frames overall. Inspect `walk/render.png` and
`walk/top-down.png`. The Target marker represents the UI placement.
Neither the sampled scene points nor the render coverage percentage
measure how much of the actual room was mapped.

The separate `result-05` and `result-09` field trials integrated 18 and
16 frames, with 1.20 and 1.15 distinct paints/s. The measured camera stall
in `result-06` and `result-10` still allowed both walks, with 26 and 25
integrations. In `result-07` a 5.544 s browser outage interrupted the
first walk. Reverse after explicit rearming travelled −53.69 cm. In
`result-08` the 6.770 s GPU outage left Drive responsive. The body
advanced +56.72 cm but **zero integrated images were paired with this
motion**. Three receipts were integrated overall. That trial qualifies
the interruption and explicit restart path only.

## Small screens and interrupted video

These trials use only the real Gazebo Drive stack, the moderate operator
link, a 3 Hz sensor and one deliberately omitted callback in five.
The `idle-gap` case aborts new browser JPEG requests. It waits for any
in-flight response to drain, then uses Space for Forward and the mouse for
Reverse on a single still-valid image, with confirmed zero between presses.
Keep the operator connection live and the video offline for over six seconds
after release. The directions must dim, the exact last image must remain
visible and the existing neutral owner must be able to drive again after
new pixels arrive. Restoration must leave the command count unchanged.
The test then presses STOP and waits for a fresh zero acknowledgement.

* `boundary-07` and `boundary-08` found the hint missing on both landscape
  layouts. The desktop control `boundary-09` passed. The first compact fix
  showed the hint but shifted Arm vertically by 3.1875 px in `boundary-10`.
  The next revision still moved it 2 px in `boundary-15` and
  `boundary-16`. In `boundary-15` the longer text after STOP also moved
  the image down 15.1875 px. `boundary-17` passed on desktop. At
  640 × 360, `boundary-18` exposed only 99.59% of Disarm.
* Two other failures occurred before the full UI check. In `boundary-11`
  the last available image had an age bound of 2,914 ms at paint.
  The second direction was unavailable after Forward and release.
  In `boundary-12` the local QEMU SDK response header exceeded its 50 ms
  limit at 50.328 ms. Neither run proves the layout worked.
* `boundary-13` suspended the operator link for 2.410 s while neutral.
  In `boundary-14` Chromium blocked 21 camera reads during a hold.
  The tester observed zero after 3.742 s and restored reads after 6.415 s.
  Both interruption scenarios passed their own checks.

The compact layout now reserves a 44 px target shared by Disarm and its
guidance. The label and explanation occupy separate lines. The camera
header reserves space for a two-line source and acknowledgement on the
narrowest displays. The acceptance suite measures the actual label
and hint rectangles and checks which button receives a tap on the hint.
It requires full visibility of all four directions, Disarm and STOP,
one stable explanation while armed, and under 1 px of image and Arm
movement. These are Chromium CSS pixels.

All four consecutive runs on the revised layout passed. Each used a single
Arm, sent two releases, temporarily dimmed the directions, kept a single
visible hint, and regained the controls with zero speed without another
Arm. The three shared targets passed hit testing on the guidance itself.
The desktop layout keeps the hint below the button.

| Trial | Viewport | Blocked JPEG requests | Neutral gap measured | Arm / image shift |
|---|---|---:|---:|---:|
| boundary-19 | 667 × 375 | 29 | 6.286 s | 0 / 0 px |
| boundary-20 | 896 × 414 | 31 | 6.312 s | 0 / 0 px |
| boundary-21 | 640 × 360 | 31 | 6.247 s | 0 / 0 px |
| boundary-22 | 1440 × 990 | 31 | 6.306 s | 0 / 0 px |

See each trial's `walk/idle-gap.json`, `idle-gap.png`, `idle-restored.png`,
`controls.json` and `wire.jsonl`. These results do not measure a handset,
an APK or a real camera outage at the robot.

## Kit rehearsal and lifecycle

Run `scripts/start_physical_cluster.sh --world-model --check` to build
and validate the camera kit offline. Adding `--manual-drive` also checks
the optional motion package. Both assembly checks passed. The following
rehearsal ran the **camera-only** package on x86-64 Linux with a real
isolated ROS 1 Noetic publisher, the packaged relay and Scout, Playwright
Chromium and a dedicated ARTDECO GPU worker. The real Pi was unavailable.

* `ros-kit-05/sources.sha256` identifies the files and `replay.jsonl`
  records issued samples. The raw still came from
  `runs/2026-12-11-lightnav-tracking-probe/pi_frame.jpg` paired for this
  test with the backed-up `head_camera.yaml`. Replay published the actual
  pixels under `/usb_cam/image_raw` and metadata on `/usb_cam/camera_info`
  with newly generated ROS acquisition stamps. No physical timestamp,
  synchronization or onboard camera calibration is established by this.
* `packaged-06/browser/raw-paused.json` recorded two initialization
  exposures of the same still and 65 subsequent static skips in 17.27 s
  including warmup. The 15 s stationary observation showed no continued
  integration. The dashboard measured 0.116 integrated FPS while the
  worker reported 25.634 FPS. The injected dark frame and four blurred
  frames were counted separately. Depth requests for the correct, already
  seen and incorrect sessions returned 200, 204 and 409 respectively.
* Eight malformed inputs were rejected during map creation. They covered
  absent CameraInfo, different stamp, different optical frame, uncalibrated
  camera, mismatched dimensions, unsupported ROI, unsupported distortion
  and conflicting CameraInfo. A camera source stop and a calibration
  change during capture each stopped the stream with a visible error.
* `puppypi_sample` and `gazebo_scan` came from
  `runs/2026-12-11-artdeco-trial` with their own intrinsics. Each run
  integrated 13 replay exposures from 12 distinct filenames with zero
  unresolved losses. Each sequence's first two inputs used the same file
  at distinct ROS stamps. The former ended with one keyframe and 36,751
  Gaussians. The latter reached seven keyframes and 196,819 Gaussians.
  The latter render, save, reload and mismatched-camera rejection passed.
  The phone-sized viewport is Chromium at 896 × 414. No Android hardware
  was tested. See `packaged-06/browser/` for the full joins, depth
  responses, checkpoint, render and layout screenshots.

The subsequent `ros-kit-06` and `packaged-07` run used the final layout
and the full render and Top-Down checks. Chromium completed the suite
with zero page errors. The still gave two integrated frames and 64
static skips in 16.88 s. The two replay sequences integrated 12 and
14 exposures from 11 and 13 distinct filenames. See the original ROS
stamp joins in `packaged-07/browser/*-sources.json`. The second sequence
restored seven keyframes and 186,100 Gaussians after reload. Independent
camera and manual assembly checks in `kit-26-camera.log` and
`kit-26-manual.log` made no connection to a robot.

The dedicated GPU service uses a run-scoped Compose project, owner
identity and SSH lifetime. It shuts down when the owning connection
ends or no pulse arrives for 30 s. The local worker lifecycle cases
in `worker-cleanup/` used a real CPU-only container to check ownership,
EOF, hangup, worker exit and a silent open link. They exercise teardown
only. The independent live tunnel interruption in
`runs/world-model/scout-world-20261213165645-712a9e12/` recorded the
failing launcher's exit, final state, logs and removal. It left no
matching container or Compose network. The normal map was outside that
project.

On Linux the field launcher uses `setpriv` from util-linux to pass
parent loss to each resource owner. To repeat the interactive exit test
run `python3 tests/acceptance/world_model/network/lifecycle.py
"$root/field-lifecycle"`. After a successful HTTP request through
18087, the harness kills only its own Make process or trial runner.
In `field-lifecycle-01` the exact three containers and three listeners
were gone after 1.967 s and 1.842 s respectively. A new
`make gazebo-field` passed the Chromium Drive-only sequence
(`interactive-2-walk`, +57.6 cm and −51.8 cm). Ctrl+C recorded trial
exit 0 and cleared its listeners. GNU Make itself exited nonzero on
the terminal interrupt.

## Regression checks and shutdown

The `static-26` UI build ran 13 Node checks and 98 Playwright tests
successfully (`app-26.log`). This regression suite uses the browser test
host. The Gazebo and packaged Noetic runs above use separate entry points.
`make test` passed 382 Python tests with one Starlette TestClient
deprecation warning (`test-26.log`). `make build`, `make check`, and
ShellCheck on the deployment and acceptance scripts also passed.

The replay and private GPU launcher were stopped after the last test.
The diagnostic GPU project had no remaining matching containers or
Compose network. The local check matched none of the recorded test
container IDs and found no listeners on 18083, 18086, 18087, 18576,
18577, 18766, 18768 or 18769. Existing unrelated services were left alone.
