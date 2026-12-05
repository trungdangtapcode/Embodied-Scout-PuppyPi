# Revoke a prepared Drive command before relay dispatch

Run this charter on the original Gazebo/SDK Fleet, with motion restricted
to the disposable Alpha simulator. Use the actual browser Drive pad and
the visible STOP control. A read-only packet observer records successful
command writes. A test-only barrier pauses the first nonzero command
after the actual Gazebo RPC body is serialized, before its relay write. Neither probe
replaces the relay, Gazebo, SDK, command body or acknowledgement.

1. Pair, select Alpha, and explicitly Arm. Hold Forward and observe the
   serialized nonzero command at the barrier. Verify that the relay has
   received no write for it.
2. While Forward is still held, activate STOP by keyboard. Require the
   genuine HTTP response and revoked authority while the old command
   remains paused. Open the test barrier only after that response.
3. Inspect actual socket writes. The staged Forward must never reach the
   relay. Require a new zero acknowledgement and confirm disarm. Release
   the old pointer input and verify that no motion resumes.
4. Explicitly Arm a new epoch. Observe actual signed Gazebo travel and an
   incremented SDK command counter, then issue a new STOP and require
   a fresh zero acknowledgement. Confirm that the test-owned Fleet and
   observer were torn down.

This charter isolates unsent work. A command already claimed for I/O
retains the existing ordered Stop and acknowledgement behavior.

```bash
python3 tests/acceptance/matrix.py --suite fleet drive-dispatch
```
