# Telemetry at the default archive quota

Host the product with the original Gazebo renderer and vendor SDK. Start
recording at the unmodified 64 MiB quota. Keep Chromium on Telemetry Live in
the foreground. Pair Admin separately. The operator stays disarmed.

1. Wait for the production writer to retain actual camera records. Save
   the active session, its first retained JPEG checksum and the live
   stream identity. Sample the stored bytes, elapsed time, producer and
   browser sample timestamps, archive queue and resource counters during
   the real wall-clock run. Observe stalls, resource faults and losses.
2. When the writer stops, read the actual cause and inspect the browser.
   The expired archive must remain readable. Live must keep advancing on
   the same stream after the archive stops. Capture the first fault screen
   and compare stored and downloaded JPEG checksums.
3. Use the normal Admin action to retain the archive and start a different
   one. Explicitly select the retained ID in History, inspect the record
   pane, and confirm Sessions identifies the retained archive as read-only
   and offers export without Delete. Send an authenticated DELETE attempt
   only to this retained disposable archive and verify `TELEMETRY_RETAINED`.
   Then return to advancing Live. Compare the previous source bytes again.
   The separate small-quota charter covers the second fill with the retention
   slot occupied.

Record the actual time to quota, logical byte growth, physical storage and
gaps. Observe one default-sized fill within an 80-minute measurement window.
The test owns its host, containers, evidence directory and ports. It does
not increase the capture rate, alter retention or seed the archive.

## Read back the duration evidence

Summarize the real browser checkpoint without contacting the host or
changing the running archive. Compare the recorded writer lifetime, logical
and allocated bytes, dropped samples and Live advancement with a completed
default run. On an incomplete checkpoint, report the actual measured
extent and any remaining-time estimate separately from the verdict. Reader
output cannot substitute for the final browser and teardown receipts.

For future runs, publish each browser checkpoint atomically using the same
artifact writer as Fleet. Reopen a complete checkpoint with the analysis
command and preserve the original evidence.

```bash
python3 tests/acceptance/compose/telemetry/analyze_archive_duration.py \
  runs/acceptance-compose-9d1c9115345f/archive-duration-results.json
```

The readback of `acceptance-compose-9d1c9115345f` reproduced the 1,866.34 s
writer interval, 67,097,021 committed bytes, two drops at closure and the
retained JPEG checksum match. Both the host and browser Live sample
advanced in each of its 124 observed intervals.

A concurrent readback alternated the complete old checkpoint with a
checkpoint from the live default repeat. Direct writes produced 16
unreadable JSON reads out of 150. The shared atomic writer published 150
complete reads of the two checkpoints. The original reports stayed
intact. See `runs/archive-observation-cDg4CTWL/checkpoint-write-review.json`.

## Delayed inventory during retention

Use the short-quota recovery charter with the real writer and two
independently paired operator windows. Confirm both windows have seen the
failed archive as deletable before Admin keeps it. Leave one window on
Sessions and the other on Signals. Hold delivery of the first authoritative
post-retention inventory response and then open Sessions from Signals.
History and export should stay available while destructive actions wait
for the fresh list. The retained archive then appears read-only.

In the window already on Sessions, try its cached Delete action while
the new inventory response is still held. The operator must see the
current read-only result without a confirmation prompt or a DELETE
request. Release the inventory responses and confirm normal archive
navigation and preservation of the original JPEG. The separate
archive-history charter verifies successful deletion of ordinary archives.

The baseline in `runs/acceptance-compose-15340e6599d9/` exposed an
enabled Delete when Sessions opened on the still-cached inventory. The
operator already in Sessions also received a confirmation prompt and sent
a DELETE against the retained archive.

The corrected deployment `runs/acceptance-compose-7cfd884e123b/` kept
History and Export available while disabling archive deletion until the
new inventory arrived. The other browser clicked its cached action and
received current read-only status through the server's session detail.
It showed zero confirmations and sent zero deletion requests. An
independent authenticated DELETE still returned HTTP 422 and
`TELEMETRY_RETAINED`. The original JPEG digest matched after retention,
and the same Live camera stream advanced.

Opening Sessions requests an independent inventory refresh. Each Delete
attempt checks the actual session before asking for confirmation. The
browser limits checks to one active action, two seconds for the read and
five seconds for the confirmed DELETE. Leaving Sessions cancels its
pending browser work. The server keeps the final read-only check in the
serialized store operation. This repeat used the 1 MiB test quota.

## Resource collector recovery

In a separate disposable deployment, briefly reserve the actual worker
heartbeat SQLite database with an exclusive transaction. This blocks the
read-only worker snapshot on ordinary rollback-journal storage. Leave the
Telemetry archive database, camera and command links alone. Observe the
Live warning, active archive ID and continued camera advancement. Release
the reservation and wait for a fresh resource sample. Its warning must
clear automatically. Preserve the recorded collector error and gap.

## Retained archive actions

The focused recovery runs used a 1 MiB archive quota to exercise the
retention transition with real camera records. The baseline in
`runs/acceptance-compose-4357353bc335/` continued to offer Delete after
the retained archive appeared in the refreshed list. The server refused
that request with HTTP 422 and `TELEMETRY_RETAINED`.

The corrected build passed in `runs/acceptance-compose-144d79d8b102/`.
The cached list briefly offered Delete until the inventory refresh.
After the refresh the retained row displayed its read-only label, offered
export and no longer offered Delete. The server refused a direct delete
with the same error and the stored JPEG checksum matched. The browser
returned to advancing Live on the same stream. The run directory contains
the retained-row screenshot and the original observations. The 64 MiB
duration charter was not rerun on this build.

## Default 64 MiB hosted repeat

The full-duration repeat passed in `runs/acceptance-compose-9d1c9115345f/`.
The production writer closed after 1,866.34 seconds at 67,097,021
logical bytes (63.989 MiB). The archive counter showed no drops in the
polls before quota and counted two at closure. Across 125 polls, the max
recorded queue depth was four. SQLite occupied 69,472,256 allocated bytes
at the final quota poll. Live kept the same stream and displayed advancing
samples through the recorder failure and the Admin recovery.

Admin kept the failed archive and issued a new recording ID. History
reopened the retained archive with its original JPEG digest, an enabled
export and the read-only label. A cached inventory briefly showed Delete
before the refreshed row removed it. The server refused deletion
throughout the retained state with HTTP 422 and `TELEMETRY_RETAINED`.
The archived run includes the original observations, both screenshots
and the separate teardown receipt. Its derived metrics are in
`duration-summary.json`.

This deployment was built before the subsequent synthetic-demo source
and notebook-copy changes. Its scope is the Telemetry behavior and
quota of the fingerprinted build.

## Verified default-quota run on December 5

Chromium and the original Gazebo/SDK deployment in
`runs/acceptance-compose-70a26ce2303e/` passed. The real writer reached
quota after 1,856.29 seconds. It committed 67,107,595 of 67,108,864
logical bytes. The archive SQLite file occupied 69,632,000 allocated bytes
at the last poll. The queue peaked at two entries. No drops were recorded
before closure and one was recorded at closure. Every one of the 124
sampled intervals advanced both the produced and painted Live samples on
the same stream. The final archive error remained separate from Live.

The Admin recovery opened a new recording ID. The old archive remained
available in History and its retained JPEG matched the initial SHA-256.
Sessions offered Export and showed no Delete button. A direct authorized
Delete returned HTTP 422 with `TELEMETRY_RETAINED`. The active Live stream
advanced again after recovery. The screenshots are in the deployment
directory. The audit verified the fingerprint, JSON, owner and teardown
record in `runs/acceptance-matrix-44cxnawm/matrix.json` and the scoped
resource inventory was empty after teardown.

The browser had started before the atomic checkpoint writer was introduced
and carried its original reporter through completion. The production writer
does not consume the test checkpoint. The readback is in
`runs/archive-observation-cDg4CTWL/current-complete.json`.

The follow-up 1 MiB recovery run in `runs/acceptance-compose-1bc6990c441c/`
passed with the atomic browser report writer. The real archive reached its
quota in 29.03 seconds with one drop at closure. The two operator windows
exercised the held inventory response. The window opening Sessions kept
Export available. The already-open window presented no confirmation and
sent no Delete. The retained JPEG digest
matched and the new recording had a distinct ID. The host and browser
advanced on the same Live source. Both matrix receipts now verify, and the
listeners and other owned resources were released. The readback and scoped
inventory are in `runs/archive-observation-cDg4CTWL/`.
