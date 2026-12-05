# One full Telemetry archive in Fleet

Run a disposable three-robot Fleet with its actual Gazebo cameras,
separate operator and Admin browser sessions, and a 1 MiB logical
archive quota per robot. Keep all controls disarmed.

1. Pause Alpha and Charlie recording through Admin while their archives
   are active. Record the three camera session IDs and the stopped
   archive IDs. Leave Bravo's production writer running until its own
   quota fills.
2. Open Bravo's Telemetry module in Admin. Read the archive fault code,
   current Live status and available recovery action. Read the saved
   Bravo JPEG through Scout and compare its SHA-256 with the archive.
   Observe newer images on Bravo's same Live stream while its archive
   is unavailable.
3. Start recording on Alpha and Charlie while Bravo is still full.
   Verify the peers use distinct new archive IDs and commit camera
   JPEGs after Bravo's fault, with the original camera sessions. A
   Bravo archive ID must not resolve in Alpha's API.
4. On Bravo, use **Keep archive & start recording**. Confirm the old
   archive moved to retention with the same JPEG bytes and a replacement
   archive accepts new samples. Verify that the peers' recording IDs
   and all three Live streams survive the Bravo recovery.

Evaluate diagnostics, Live, archive state and peer isolation against
the browser and the corresponding scoped API responses. This exercises
the writer's real logical quota and avoids filling the host filesystem.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 bash tests/acceptance/fleet/run.sh archive-isolation
```
