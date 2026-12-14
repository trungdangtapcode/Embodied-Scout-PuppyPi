# Keep host Telemetry current across a Fleet camera interruption

Use the hosted three-robot Fleet and the separately paired Scout and Admin
consoles. Leave Drive disarmed. Record samples from real Gazebo and the
original Hiwonder SDK.

1. Open Bravo's Live Telemetry. Verify actual host and psutil sampling
   and record the camera, Live stream and telemetry archive identities.
   Preserve one retained JPEG hash.
2. Stop Bravo in Admin. Keep Scout open and wait for later host and process
   samples while its camera is absent. Live must stay current and identify
   the camera interruption. Disconnected host samples must have no
   camera age, frame reference or JPEG.
3. Start Bravo from Admin. Verify that the new camera session publishes
   into the same Live stream and recording after reconnect. Alpha and
   Charlie must keep their original and advancing camera sessions.
4. Open the saved interval in Telemetry History. Verify the original
   disconnected event still identifies its last-known frame as historical
   context. Check that the prior retained image bytes match. Export the
   displayed page using the browser and inspect the original MCAP
   records for the gap and both camera sources.

The camera outage comes from the supported simulator lifecycle control.
No request, camera or archive result is substituted.

```bash
python3 tests/acceptance/matrix.py --suite fleet telemetry-camera-restart
```

## Original failure

The hosted run `runs/acceptance-fleet-e153886a5ff5/` kept sampling real
process and host state while Bravo was stopped. Its browser showed
**Current** and the camera age plotted a rising line from the cached
frame. The exported MCAP contained 88 disconnected host samples with
the same previous frame reference. The same run kept its historical
disconnect event and recovered with a new camera in the original archive.
[Original dashboard](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-e153886a5ff5/telemetry-during-outage.png)

The host sampler now omits the camera source and JPEG from disconnected
host samples while still recording host time, resources and control
state. Camera age plots leave those samples blank in Live and History.
The view passes these values as null to the existing uPlot gap handling.
The disconnect event's separately labelled last-known frame remains
available as historical context. No existing archive rows are rewritten.

## Hosted repeat

The repaired run `runs/acceptance-fleet-110f609d7671/` passed. Live
continued to report current host samples, psutil advanced during the
outage, and Scout displayed the camera-specific notice. The original MCAP
reader found 85 disconnected host samples without an image reference.
The export retained both camera sources and matched the original JPEG
hash. History still displayed the disconnect event's last-known source
frame. Bravo recovered on the same Live stream and archive, and Alpha
and Charlie kept their original camera sessions.
[Live during the interruption](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-110f609d7671/telemetry-during-outage.png)
[Original frame in History](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-110f609d7671/telemetry-history-disconnect.png)

Replay across a simulator restart and the single-robot Archive History
journey also passed. The post-run inventory found no test listeners,
containers, networks, image tags or management sockets remaining.
[Cleanup and case results](../../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-6njh9uca/cleanup-verification.json)
