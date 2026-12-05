# Recording when the filesystem runs out of space

Run the built Scout console with the original Gazebo renderer and Hiwonder
SDK. The Compose test override mounts a private 32 MiB tmpfs at the normal
Scout data path. This produces an actual Linux ENOSPC on the recorder's
filesystem. Keep the browser disarmed and leave existing deployments alone.

1. Pair in Chromium and make a normal recording. Finish it, open Replay,
   export the metadata and hash the first saved JPEG.
2. Start a second recording and wait for committed camera samples. Fill the
   private mount with one test-owned file. Confirm the mount has no available
   blocks and an attempted write reports ENOSPC. Keep the filler in place
   while observing the recorder status, camera pixels and any false success
   messages. Check the old JPEG and metadata remain readable.
3. While the mount is full, attempt Capture from the visible camera tools.
   Check the operator gets an explicit result and the session count has not
   grown. Preserve the returned error and the visible message. Open
   Telemetry too. The archive and recorder use the same filesystem, so
   distinguish the two failed writers from the bounded Live stream.
4. Remove the filler and observe whether the recording stops retrying and
   persists its failed terminal state with its committed samples. Start and
   finish a third recording from the UI. Reload Replay, compare the first
   JPEG and export again, and verify the saved data and recording IDs.
   Restart the Telemetry archive through Admin and verify that the previous
   archive is terminal, its saved JPEG is unchanged, and Live advances on
   the same stream.

Preserve the first divergence, exact SQLite integrity result and UI evidence.
Save the recording database before tearing down the disposable mount. The
charter exercises filesystem exhaustion on a shared app data mount. It
does not measure filesystem corruption, device loss or physical capture.

[Docker tmpfs mount behavior](https://docs.docker.com/engine/storage/tmpfs/)

## Reload regression

In `runs/acceptance-compose-9ebc7276be84/`, the recorder recovered and the
SQLite integrity check passed. Chromium showed Drive after the immediate
Replay reload, leaving no visible recording buttons. The screenshot and
original failed result are preserved in that run. The workspace state
used a deferred effect, which could lose a selection at reload. The fix
persists the committed navigation before the browser paints and retains
the immediate reload step and both recovery checkpoints.

The corrected run in `runs/acceptance-compose-18ad3f5869b8/` kept Replay
selected after reload. It reopened the exact previous JPEG and metadata,
confirmed SQLite integrity, and restarted Telemetry from Admin. The
original archive remained readable and Live kept the same stream ID.
