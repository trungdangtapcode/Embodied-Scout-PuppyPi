# Hosted readback of an archived Mind Palace answer

Use the original stream run store with a completed paid answer as a
read-only source. Host the current Scout UI against a private copy.
Neither the host nor the browser starts a model worker or submits a new
question.

1. Pair in real Chromium. Open Memory, Room memory, then Runs. Locate the
   recorded question supplied by the archived database.
2. Compare the opened answer with the original stored text. Decode the
   cited image, verify that the bytes served through the actual UI link
   match the archive's SHA-256 and save the visible result.
3. Reopen the result in a fresh landscape viewport after reloading the
   host page. Confirm that prior evidence survives and that the hosted
   database has the same count of stored jobs.
4. Preserve any first divergent interaction. Tear down the isolated host
   and retain the report, logs and screenshots.

Run the [readback launcher](../../../scripts/experiments/streaming/readback.py)
with a current built app, a completed stream-run directory and an unused
loopback port. This qualifies readback of the selected historical model
output. A new inference run and hardware observation are separate cases.
