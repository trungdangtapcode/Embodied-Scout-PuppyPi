# Search qualification on the hosted operator console

Use the [Admin worker charter](admin-worker.md) for the separate
Start/Stop/Start exercise on the same calibrated simulator.

Repeat the accepted [thirteen frozen Search v4 cases](../../../docs/research/2026-11-02-geometry-fix/protocol-v4-repeat.json)
against the current source layout. This is a repeat of known scenes and
appearance seeds. Keep the original verdicts, regions, view budgets and
upstream evidence requirements. Simulated truth belongs to the auditor.
Check the original model stages in the existing `search-sim` fixture
through real browser actions on a fresh operator bundle and disposable
data store. The fixture uses a calibrated kinematic renderer. Gazebo and
physical PuppyPi have separate acceptance tracks.

1. Freeze the current profile using environment evidence from a completed
   development run, then confirm that all thirteen inputs and acceptance
   criteria are identical to the historical repeat. Confirm that the
   current profile rejects the historical qualification.
2. Launch all thirteen cases with the existing bounded runner and the
   original CPU assets. Open the operator, pair, enroll the authored
   reference gallery and submit a search from Missions for each case.
   Retain browser output, actual motion and model evidence, environment,
   process outcomes and source snapshots. Leave automatic publication
   disabled throughout this run.
3. Audit all outcomes using the original auditor. Retain failures with
   their first divergent checkpoint. A confirmation on a negative or
   ambiguous case is an identity failure. A transport, model or browser
   failure stays separate from the learned verdict.
4. After a passing current qualification, use the existing publication
   harness on the exact evaluated gallery. Run fresh inference and verify
   that the resulting sighting survives reload and appears in Library and
   Room historical lookup. Check that a gallery outside the certificate
   still cannot publish. Keep the default publication setting disabled.

The historical report gives the [existing commands and intended scope](../../../docs/research/2026-11-02-geometry-fix/report.md#reproduction-and-limits).
Run the isolated evaluation with the prepared CPU sources and checkpoints.
Use separate output directories and unused loopback ports. Preserve the
frozen protocol, its checksum, the process result file and the auditor's
per-case result even when a run fails.

## Reproduce the repeat

Run from the repository root. Use a new directory in `runs/` and the
`app-result.json` from an actual development run of the same models as
environment evidence.

```bash
run_dir="$PWD/runs/search-v4-acceptance-repeat"
environment_evidence="$PWD/runs/acceptance-search-perception-layout-20261203/app-result.json"
mkdir "$run_dir"
make app-build APP_BUILD_DIR="$run_dir/operator-static"
export PUPPYPI_APP_STATIC_DIR="$run_dir/operator-static"
export CUDA_VISIBLE_DEVICES=-1
export PYTHONPATH=.

.venv-dev/bin/python scripts/experiments/search/qualification.py freeze \
  --protocol "$run_dir/protocol.json" --environment-evidence "$environment_evidence" \
  --seed-offset 30000 --appearance-seed-offset 100000 \
  --evaluation-kind repeat_same_frozen_cases_after_current_layout_changes_no_retuning
.venv-dev/bin/python scripts/experiments/search/protocol.py \
  --protocol "$run_dir/protocol.json" --output "$run_dir/cases" --base-port 19050 \
  --workers 3
.venv-dev/bin/python scripts/experiments/search/qualification.py audit \
  --protocol "$run_dir/protocol.json" --runs "$run_dir/cases" --output "$run_dir/qualification.json"
```

After the audit passes, reproduce fresh publication from an evaluated
gallery and rejection from a different gallery with the same certificate.
The negative input below previously yielded a confirmed diagnostic. Its
gallery has different reference image hashes.

```bash
.venv-dev/bin/python scripts/experiments/search/publication.py \
  --run "$run_dir/cases/single-target-30404" --qualification "$run_dir/qualification.json" \
  --output "$run_dir/current-published" --port 19071
.venv-dev/bin/python scripts/experiments/search/publication.py \
  --run runs/acceptance-search-perception-layout-20261203 \
  --qualification "$run_dir/qualification.json" --expect-reference-rejection \
  --output "$run_dir/out-of-scope-gallery" --port 19074
```

For a historical review, pass `--review` and the directory containing an
actual completed publication. The launcher reads the original SQLite
store in read-only mode. It opens a copy with original evidence pixels and
checks the full browser query without executing a new search.

## Interrupt the disposable publication launcher

Start an evaluated gallery in a new store and wait for the fresh search to
record at least one frame inference. Send SIGTERM to the Python launcher
while the browser session and worker are active. Verify the command exits
with its signal status and the simulator writes its shutdown trace, then
check that the port is released and no owned non-zombie process remains.
Use a separate repeat and preserve interruption evidence. Do not interrupt
an operator's session or publish from a partially executed run.

```bash
.venv-dev/bin/python tests/acceptance/search/interrupt_launcher.py \
  --run "$run_dir/cases/single-target-30404" --qualification "$run_dir/qualification.json" \
  --output "$run_dir/interrupt-during-inference" --port 19075
```

## Interrupt an active search through both controls

In separate browser sessions on the hosted `search-sim` fixture, start a
search with an enrolled target and wait for actual nonzero commanded motion.
Use **Cancel and stop** in the first run and the top-bar **STOP** in the
second. Record the browser action, issued search ID, durable terminal state,
live camera and measured command trace. Confirm that the old run stays
cancelled, no motion command is accepted during its teardown and no
automatic sighting appears. Preserve the two runs independently of the
thirteen-case qualification. The fixture reports kinematic motion only.
After acknowledged zero, observe the host for five seconds, exceeding the
0.45-second control lease. Check that the camera advances during that
interval, the old run stays cancelled, the command stays zero and the
renderer receives no later nonzero command within the observed window.

```bash
PUPPYPI_SEARCH_EVAL_ACTION=cancel .venv-dev/bin/python scripts/experiments/search/app.py \
  --scenario hidden --seed 30202 --appearance-seed 100001 --readout-only \
  --output "$run_dir/cancel-observation" --port 19072
PUPPYPI_SEARCH_EVAL_ACTION=stop .venv-dev/bin/python scripts/experiments/search/app.py \
  --scenario hidden --seed 30202 --appearance-seed 100001 --readout-only \
  --output "$run_dir/stop-observation" --port 19073
```

## Sign out while the managed worker owns a search segment

Pair an independent observer before starting the real CPU Search worker's
calibrated navigation. Once it issues actual motion, sign the observer
out through Settings. The still-paired author must see the same job
running and fresh camera frames while the worker continues to command
motion. Pair the observer again. During an active segment, sign out the
search author. Inspect the job through the independent pairing. Require
a new zero acknowledgement, `operator_signed_out`, a cancelled run
and an advancing camera during the existing five-second stop observation.
This charter verifies ownership and cancellation on the calibrated
kinematic fixture. Learned verdicts and publication have separate gates.

```bash
make app-build APP_BUILD_DIR="$run_dir/operator-static"
export PUPPYPI_APP_STATIC_DIR="$run_dir/operator-static"
PUPPYPI_SEARCH_EVAL_ACTION=sign-out .venv-dev/bin/python scripts/experiments/search/app.py \
  --scenario hidden --seed 30202 --appearance-seed 100001 --readout-only \
  --output "$run_dir/search-sign-out" --port 19078
```

The repeat in `runs/search-owner-current-sMIo7J2v/case/` used a freshly
built operator bundle. The observer's logout left the same Search run
active and its camera advanced by a frame while the worker commanded
6 cm/s. Logout by the search author yielded a new zero acknowledgement
and durable `SEARCH_CANCELLED` with reason `operator_signed_out`.
The stop observation records 24 camera and host samples over 4.81
seconds with an advancing camera and zero command. The job had no
published sighting. This is motion-admission and lifecycle evidence on
the calibrated fixture.

The earlier attempt `runs/search-owner-sign-out-cDdHBgki/case/` loaded
the older default operator bundle. That UI sent the legacy global
Stop while signing out and the database recorded `operator_stop`.
Use the fresh operator bundle and current server together for the
session-ownership charter.

The explicit STOP repeat `runs/search-global-stop-52iHlLTI/case/`
passed with that same bundle. It accepted STOP while the worker was
commanding motion, recorded a new zero acknowledgement, and cancelled
the run with reason `operator_stop`.

## Author pairing expiry during a moving segment

Set a short host pairing lifetime for this disposable run. Pair the author
and stage a real Search in Missions, then pair an independent observer
and submit shortly before the author's session ends. Verify actual motion
in the calibrated simulator before expiry. Observe the host rejecting the
original author session on `/api/session` and the author's browser returning
to pairing without a logout gesture. The later observer must still be
paired and see a new zero acknowledgement, the terminal Search reason and
an advancing camera. Record host command samples around expiry, including
any nonzero acknowledgement issued after expiry was observed. If motion
never overlaps the deadline, preserve the samples as an inconclusive
attempt and use them to adjust the test lead time.
Expect no automatic sighting. This exercises time-bounded delegated motion
in the local Search profile with its genuine worker and kinematic fixture.

```bash
make app-build APP_BUILD_DIR="$run_dir/operator-static"
PUPPYPI_APP_STATIC_DIR="$run_dir/operator-static" \
PUPPYPI_OPERATOR_SESSION_SECONDS=26 PUPPYPI_SEARCH_EVAL_ACTION=expire-author \
.venv-dev/bin/python scripts/experiments/search/app.py \
  --scenario hidden --seed 30202 --appearance-seed 100001 --readout-only \
  --expect-error SEARCH_OWNER_SESSION_ENDED --output "$run_dir/search-expiry" --port 19081
```

### Observed behavior

The first attempt with 3.8 seconds of lead time reached expiry before
the worker connected. It is preserved in
`runs/search-author-expiry-before-TPqnLhJ3/case/`. The subsequent
reproduction used 17 seconds of lead time for first-job startup and the
same local browser bundle, worker, calibration, references and seed in the
before and after cases.

| Hosted Chromium case | Host and application evidence |
| --- | --- |
| Before, `runs/search-author-expiry-before-fC3xZAWi/case/` | Author returned to pairing and its original session received HTTP 401. A later-paired browser still observed Search armed and renewed simulator acknowledgements at 6 cm/s. The last observed positive acknowledgement was 1.48 seconds after the first observed 401. No expiry stop was observed before ending the case. |
| After, `runs/search-author-expiry-after-W0xMTPwV/case/` | The worker was moving at 6 cm/s before expiry. The motion acknowledgement sampled alongside the first 401 was the last pre-expiry acknowledgement. The next sample, 45 ms later, recorded acknowledged zero with reason `search_owner_session_ended`. All 24 samples over 4.85 seconds showed zero and an advancing camera. Search recorded `SEARCH_OWNER_SESSION_ENDED` and no sighting was published. |

The operator session's monotonic deadline is bound to the motion grant at
Arm. Both motion admission and the independent command sender enforce
it. A timed stop uses the existing zero acknowledgement and invalidates
the Search motion generation. Logout and explicit Stop continue to act
through their existing paths. The case output includes `author-expiry.json`,
`stop-observation.json`, app screenshots and the source manifest. The
45 ms figure is the gap between observer samples on localhost. This case
measures Search authority and adapter acknowledgement in the calibrated
kinematic fixture. Physical displacement and learned identity quality
have their own acceptance gates.

### Expiry before the worker can arm

Run the same charter with `PUPPYPI_SEARCH_EVAL_ACTION=expire-author-before-arm`
to submit while the author is paired but leave only 3.8 seconds of its
session for first-job startup. Require HTTP 401 and a return to the pairing
screen, an independent view that stays connected, and a durable
`SEARCH_OWNER_SESSION_ENDED` from the denied Arm. The runtime must stay
disarmed with an advancing camera, without any movement acknowledgement.

The final runtime repeat in `runs/search-session-final-c1gsESbV/`
passed both expiry cases. In `expire-author-before-arm/`, the host
logged rejection of the actual worker Arm and the simulator recorded
no commands. In `expire-author/`, the host already reported a new
zero acknowledgement in the first sample that observed HTTP 401. It
also explicitly rejected a later worker Drive and the browser exposed
the same error in the Search evidence pane. Twenty-four additional
observations over 4.82 seconds saw zero and advancing camera frames.
The `sign-out/` run in the same directory passed the independent observer
and author logout regression under the default pairing lifetime. The
observer's logout preserved the in-flight run. The author's logout
produced a new zero acknowledgement and `SEARCH_CANCELLED` with reason
`operator_signed_out`.
