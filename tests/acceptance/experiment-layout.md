# Experiment entry point migration

Move experiment entry points into feature-owned directories. Check that the
Search protocol runner, hosted experiment scripts, model workers and browser
drivers can still find their dependencies from the repository root. Preserve
historical run directories and source hashes. Freeze a new protocol with the
new fixture path. To re-audit a historical run, use its original source
snapshot and the protocol paired with that run. Keep the current auditor's
signature check in effect when evaluating new runs.

1. Build Scout into a new run directory. Freeze the same thirteen Search cases
   with the current paths and actual comparison evidence. Compare all semantic
   case inputs and gates to the existing protocol and keep the new source hashes.
2. Run the complete frozen set through the relocated runner. In the built
   browser, pair, enroll the fixture gallery and start a Search for each case.
   Audit actual scores, motion, capture identity and verdict from the new source
   snapshots. Record the separate historical audit using its original paths.
   Use the relocated publication launcher with one qualified gallery and reopen
   the recorded sighting in Library and Room after reload.
3. Run the relocated Object comparison experiment once and verify its original
   browser and reports. Start the existing Admin Object comparison journey
   using one of the completed Search galleries. Exercise Start, original
   inference, worker interruption and recovery. Check original frame lineage,
   durable result and resource teardown.
4. Run Scout with Gazebo and its original SDK using the documented Compose
   entry point. Verify the browser can pair, see actual camera frames, drive and
   stop. Record the measured pose and release of owned deployment resources.

The calibrated Search renderer and the Gazebo SDK have separate evidence.
Preserve first divergences and report a failed run without changing its gates.

## Execution evidence

The migration moved 26 files into feature directories. The top level now
has 27 Python files and one symbolic link for the archived independent
vision probe, down from 51 Python files. `make check` and the 12 focused
Search audit, process cleanup and operator integrity tests passed.

`runs/experiment-layout-SPy3lE7v/protocol-parity.json` records the same
thirteen fixture inputs, limits, scope and model environment. The current
auditor rejected the older application signature. Six signed application
files had changed before this migration. Re-running the historical auditor
from the paired source snapshot passed all thirteen original cases.
`historical-audit.json` and `historical-audit-with-original-source.json`
retain both outcomes. The new hosted run independently passed 13 of 13
known calibrated cases using the moved entry points and its new signature.
The new audit and per-case browser evidence are `qualification.json` and
`cases/` in the same run directory.

The first publication attempt received SIGTERM and closed its server. Its
worker recorded `SEARCH_WORKER_STOPPED`. The source of the signal was
unconfirmed. The isolated repeat completed real inference and added one
new sighting to the evaluated gallery. After reload, Library and the
Room last-seen answer returned the same record and original image bytes.
See `current-published/`, `publication-repeat/` and `publication-repeat.log`
in the migration run directory. `publication-responsive-review/`
reopened that exact sighting on the newer responsive operator build at
844 × 390 with the worker off, preserving the original frame hash and job ID.

The moved Vision launcher ran all nine synthetic camera windows through
the actual browser and original CPU YOLOE, DINOv2 and ByteTrack path. It
processed 12 frames per scene and preserved eight required-component
failure records. The same-visible-appearance scene still produced 12
false accepts, so the identity gate stays failed. `standalone-vision/`
contains the run manifest, `quality.json` and actual browser screenshots.
The moved report renderer independently regenerated a PDF and 16 figures
from historical observations. The relocated Gazebo report reader also
regenerated its plot from the previous measured poses.

The separate Admin journey `runs/acceptance-vision-admin-2lwDjWz4/` passed
original inference, worker transitions, an abrupt host kill during active
inference and same-store restart. The interrupted job kept a terminal
error and no result. The completed job reopened with its original pixels
after fresh pairing. See `admin-vision.json`, `host-restart.json` and
`host-teardown.txt`.

The single-robot Compose pass in `runs/acceptance-compose-e22d24815ac8/`
paired a browser, measured 13.20 cm of forward Gazebo motion, observed
the zero acknowledgement and recovered after the original SDK process
was killed. The analysis is in `exploratory-result.json`. The motion check
is independent of the calibrated Search results above.
