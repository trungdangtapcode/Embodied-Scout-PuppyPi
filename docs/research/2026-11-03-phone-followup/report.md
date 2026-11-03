# Physical-phone follow-up: the public route still rejects movement

Date: 2026-11-03. Status: **physical-phone movement FAIL; quality-50 phone experiment also FAIL.** The previous short same-host Chromium passes did
not establish phone acceptance. Preserve their results and their scope.

## Actual phone counterexample

The user restarted the host into `runs/gazebo/20261103-180419-79c9a70d` and reported
that Arm became Disarm, but holding an arrow still did not move. The supplied
phone screenshot shows a displayed-age estimate of 661 ms, final Arm/zero-command
state, and a real Gazebo room image. The host's actual state confirmed a fresh
camera, control readiness, no simulation fault, a successful Arm event and later
`invalid_or_stale_command` disarm.

The user supplied these exact server diagnostics:

```text
frame_rejected code=STALE_FRAME frame_id=3b2d8467-ea73-4051-89e6-9cb451b8af0c:1210 age_s=1.011 max_age_s=1.000 verified=True
control_rejected action=drive code=STALE_FRAME
control_rejected action=drive code=NOT_CONTROLLER
```

The driving frame exceeded its gate by 11 ms on receipt. The first rejection
revokes authority; a subsequent already-sent drive gets `NOT_CONTROLLER`. This
is not proof of a broken pointer handler or gait, and the new log identifies a
different point of failure from unsuccessful Arm. The UI age is a lower bound,
not an authoritative server-age-at-return estimate. Never claim that 661 ms
means another 339 ms of usable movement budget on this phone route.

## Current bounded diagnostic experiment

The source remains genuine 960×720 Gazebo RGB with original robot assets/physics,
project classical gait/KDL, latest-at-HTTP-arrival selection, existing frame IDs,
1-second displayed-evidence gate and unchanged control/robot watchdogs. No
threshold or authority rule is relaxed.

One actual current JPEG was 54,986 bytes. Re-encoding that same decoded image gave
55,023 / 48,662 / 31,254 / 29,646 bytes at quality 80 / 65 / 50 / 40. This probe
shows codec payload sizes, not network latency or perception quality. The
selected diagnostic quality 50 saves approximately 43% in that probe, introduces
lossy artifacts and remains at 960×720. Original model/identity/quality results
are not inherited by this encoding profile.

A separate app/store on 18082 reads the user's existing real Gazebo relay on
18767. Its actual camera metadata records JPEG 50, 960×720; a live API response
was 32,671 bytes. Captures use that same runtime JPEG payload, preserving the
exact displayed-byte/capture association. Original camera frames/model workers
are not replaced with a mock or another renderer. No new Docker container,
paid API or GPU worker is used. Default JPEG quality stays 80; this is an
explicitly selected diagnostic profile, not an automatic failure fallback.

The real launcher now accepts an explicit quality parameter:

```bash
.venv-dev/bin/python scripts/gazebo_session.py run --tunnel --jpeg-quality 50
```

The user was given the separate temporary URL and instructed to reuse their
existing pairing code for this isolated simulator-only test. The user reported it still did not work. The owned app's actual log confirms:

```text
drive STALE_FRAME age_s=1.098; drive STALE_FRAME age_s=1.024
arm STALE_FRAME age_s=1.163; arm STALE_FRAME age_s=1.041
```

Thus quality 50 is **FAIL on the actual phone**, not an accepted workaround.
Both owned app and tunnel were stopped after preserving the failed log. The
user's main session was preserved. A smaller JPEG did not pass phone acceptance.

An initial selected-profile configuration attempt still encoded JPEG 80: the
outer `replace(cfg, ...)` evaluated its mobile defaults from the old cfg before
assigning the new Gazebo config. That diagnostic failed; it was corrected by
building the selected Gazebo profile first. The new regression exercises the
supported host-setup function against a complete actual profile and verifies
quality 50 while preserving source width and the 1-second gate. Actual JPEG
metadata/body size were then checked separately. The failed launch log is
preserved, not relabeled as quality-50 execution.

Each successful encoded frame now records its actual codec/quality/dimensions in
provenance. Rejected drives preserve their exact error code in the stop reason
and bounded event history, rather than collapsing all failures into a generic
`invalid_or_stale_command` reason. These improve diagnosis; they do not prove
physical-phone control.

## Acceptance and next decision

The next concrete proposed method is a
[separate bounded binary camera WebSocket](../../38-camera-stream-revision-proposal.md).
It is a proposal awaiting agreement, not implemented streaming or a promised
latency gain. Keep HTTP/codec failures visible and retain all original gates.


Any revised transport needs a new actual-phone run. Record whether Arm remains active,
actual sustained drive is accepted, actual Gazebo pose changes, Stop works and
Capture succeeds. An isolated momentary success is not a sustained-network or
physical-robot qualification. If this profile still fails, retain its frame ages,
codec provenance and rejected actions. Research a concrete transport/budget
revision and obtain agreement before replacing the supported method; do not
increase age/lease limits simply to hide the failure.

Raw code, logs, original state and codec-size probe remain in
`runs/phone-control-followup-2026-11-03/`. User phone screenshots are the original
untracked `image1.png` and `image2.png`; they are not republished as generated or
independently instrumented phone measurements.

Verification of the limited changes: 188 Python tests and 22 browser tests pass;
frontend and package builds pass. These results do not override the physical
phone FAIL. The first new host-profile unit fixture omitted required profile
fields and failed; the fixture was corrected to use the complete actual profile,
and the failed log is preserved. An initial upstream Starlette binary-test
attempt in `.venv-dev` failed on missing `httpx2`; its separate component
environment/result is recorded independently, never substituted for phone evidence.
