# Concurrent Fleet workload charter

Use an isolated deployment of the regular three-robot Fleet. Use
original Gazebo and Hiwonder SDK, and the opt-in original CPU SAM/Cutie
profile. Pair independent browser contexts to Alpha Drive, Bravo Observe,
Charlie Telemetry and the separate Admin. Keep the actual configured
camera cadence, model gap checks, SDK deadlines and control lease.

The tracking overlay prepares WAL evidence stores on the host-local
bind mount before it starts accepting browser requests. Record the
actual SQLite versions, journal mode and synchronous setting in the
deployment artifacts. The controlled
[`sqlite_concurrency.py`](sqlite_concurrency.py) probe confirms how a
held container read snapshot affects a host writer in both modes and
checks online backup, competing-writer behavior and recovery after
the host writer is killed during an open transaction. Setting
`PUPPYPI_EVIDENCE_WAL=0` uses the database's existing journal mode.
The end-to-end charter still requires the live model, camera, motion
and archive path.

1. Verify all three camera sessions are distinct. Keep Charlie's real
   Telemetry archive recording, with a committed source JPEG. Open the
   tracking worker on Bravo through its visible Admin action with the
   details still collapsed, and pin a Bravo source image.
2. Hold a short Alpha Forward gesture while another operator requests
   the Bravo SAM preview. Record overlapping intervals using the
   accepted preview job and Alpha's live command and SDK samples.
   Verify the model selection, original model asset hashes, the actual
   Alpha body shift, explicit release/STOP and zero receipt. Verify that
   Bravo and Charlie's SDK motion counters stay unchanged.
3. Start another Alpha Forward gesture and approve the pinned Bravo
   preview during measured movement. Record Cutie's first genuine
   tracked output or its actual temporal failure. Match the painted
   JPEG and mask to persisted model evidence if it publishes. Require a
   tracked observation with foreground and fresh Alpha world-pose
   samples bracketing that inference inside the held gesture. Verify
   the forward displacement between those samples. Read at least one
   Charlie camera sample committed to its archive with a receipt
   timestamp inside that same inference interval. Keep request overlap,
   measured motion, and tracking quality separate.
4. While Alpha responds to another independent Drive gesture, stop
   Bravo's worker from the same collapsed Admin row. Confirm a zero command after release,
   worker exit, a terminal tracking session and a closed input slot.
   Verify all cameras keep their session IDs. Open a newly written
   Charlie archive JPEG from the same recording and compare its bytes
   with the archived hash. Require `TRACKING_WORKER_STOPPED` to
   qualify interruption of a still-running session. Retain worker exit
   and peer isolation evidence if tracking already failed.

During the overlapping stages, record host-side and browser timing
separately. A worker marked Ready does not establish concurrent inference.
The operator's short gestures on this Gazebo-only test are bounded by
the scripted input release as well as the normal control lease.
This charter leaves sustained 5 FPS tracking and physical stopping
distance as separate gates.

### Live worker timing regression

Use the same source, Compose profiles, acceptance limits and operator
sequence to compare against the retained December 3 failure. For every
pair of consecutive published Cutie observations, compare the previous
publication time with the next inference start. Report source gaps,
model step time and terminal code independently.

The worker should check for an already pending frame immediately after
publishing a live observation, including the handoff that enters live.
Keep the existing idle poll interval when there is no claim. The
producer and inbox each still keep at most one
pending live frame, the worker owns at most one claim, and all existing
source age, gap, generation, cancellation and stop checks still apply.
Report an earlier tracking failure as a failure of the Admin
interruption step even if peer isolation and worker exit pass.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 bash tests/acceptance/fleet/run.sh workload-isolation
```

### FP32 layout diagnostic

Repeat the same browser journey with the existing opt-in
`channels_last_interleaved` layout. Record the layout reported by the
original worker and its source-bound evidence. Keep the same checkpoints,
CPU thread count, frame size, rate, source-gap limit and browser criteria.
Compare the sequence of painted observations and the source gap, model
step and Stop submission times with the recorded-layout run. The
[native comparison](../../../../docs/80-observation-acceptance.md#hosted-result-with-the-combined-storage-layout)
qualified this as an experiment. This run leaves the default layout
and the sustained 5 FPS gate in place.

```bash
PUPPYPI_TRACKING_CPU_LAYOUT=channels_last_interleaved \
  python3 tests/acceptance/fleet/matrix.py workload-isolation
```

### December 5 default-profile result

In `runs/acceptance-fleet-162ec0e256ad/`, browser evidence matched Cutie
observation 15 to the painted camera image and mask. The original CPU
inference took 393 ms. Two fresh Alpha pose samples bracketing that
inference and taken during the same held Forward input measured 7.40 cm
of displacement. Charlie's archive retained a host record tied to its
own camera, received 180 ms into that same inference. That record's
receipt time is distinct from the later JPEG read and digest check.

Admin stopped Bravo's worker from the collapsed module row and the
active tracking session ended with `TRACKING_WORKER_STOPPED`. All three
cameras continued in their original sessions. Bravo and Charlie's SDK
motion counters stayed unchanged, all robots finished disarmed, and
the final Charlie JPEG matched its archived hash. The matrix verified
the run's deployment fingerprint, browser report and teardown. This
result covers measured workload overlap and isolation. Tracking at
5 FPS for 300 seconds remains a separate failed gate.
