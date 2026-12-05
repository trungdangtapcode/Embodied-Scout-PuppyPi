# Mind Palace overview during a delayed response

Use the hosted Fleet with the Memory overlay and the worker stopped.
Remove provider credentials from the test environment. Pair Scout, save
an actual Alpha Gazebo frame from Drive and open it in Memory. Register a
viewpoint and episode through the UI, then queue the saved capture.
Verify the job ID, recorded snapshot ID, camera frame ID and the
committed Memory image digest. No worker execution or provider request
is needed for this journey.

Hold a genuine overview response that shows the job queued. Cancel the
same job in Scout and verify its persisted cancellation and current
visible state. Release the older response and observe the result
through another successful poll. The visible job must stay cancelled.

Hold the next overview response longer than its four-second deadline.
Keep the current job visible and report the read failure while the
request is withheld. The next poll must restore the overview and clear
the warning before the old response is released. Monitor browser
request completion and ensure no more than one overview request is
active in Scout. Compare robot camera source IDs and keep Drive
disarmed throughout the journey.

Retain measured statuses, the stored capture provenance and screenshots.
Tear down the owned deployment without starting a model worker.

The December 5 deployment `runs/acceptance-fleet-8f07ecc94e91/` passed.
The screen remained `cancelled` after the older queued response arrived.
The stalled read surfaced its warning and a subsequent poll recovered the
same view. The browser observed a peak of one overview request. The job
was bound to the saved Alpha capture, and the worker remained stopped.
The audit verified the hosted report and teardown.
