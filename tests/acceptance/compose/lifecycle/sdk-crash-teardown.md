# Tear down a Compose simulator after SDK process loss

Start a new single-robot Compose deployment with the original Hiwonder
SDK and Gazebo. Pair Scout in Chromium. Keep Drive disarmed and save a
camera capture through Camera tools. Record the saved JPEG checksum.

1. Kill only the running SDK service. In the original browser tab, wait
   for the actual controller fault and disabled Arm. Confirm the live
   Gazebo frame ID advances on the existing camera source and the SDK's
   bound pathname still exists as a Unix socket. Record the fault and the
   browser screenshot. Read the captured JPEG again.
2. End this run without restarting the simulator. Allow the regular
   production teardown command to remove the stopped project. Observe
   containers, network, image tags, owned TCP listeners and the SDK
   socket before any rescue step. Keep the profile, camera evidence, SDK
   startup record and saved Capture for inspection.
3. Re-run against the changed teardown and compare both results. Verify that
   socket cleanup uses the same exclusive lifetime lock as the original SDK
   guest. A guest that still owns the lock must retain its socket. A regular
   file or symlink at the SDK socket path must remain untouched.

Capture and simulator evidence come from the running app. The induced
service crash is a Docker operation against the disposable SDK project.

```bash
python3 tests/acceptance/matrix.py --suite compose sdk-crash-teardown
```

## December 5 baseline

The first browser run in `runs/acceptance-compose-bb1c0f0fb4fe/`
waited for Close after Capture had already dismissed its dialog. It
failed before the SDK kill. The browser check now observes the dialog
closing and retains a screenshot if another stage diverges.

The unmodified teardown in `runs/acceptance-compose-8ca440fac857/`
returned zero. The real browser observed the controller fault and new
camera frames, and the saved JPEG checksum persisted. The SDK socket
remained on the host after the associated containers were gone. This was
a cleanup failure for that run despite the zero teardown exit code.

## December 5 hosted repeat

The rebuilt run in `runs/acceptance-compose-d6a738972db5/` attempted socket
cleanup while the real SDK was live. The guest lock denied the removal,
and the same browser remained ready to Arm. After `SIGKILL`, the stopped
SDK left its socket and Drive stayed locked while the camera advanced.
The supported Compose command removed the project and reclaimed the
socket before any new simulator start. `cleanup.log` records a successful
reclaim. The post-teardown SQLite read matched the exact Capture checksum
and `PRAGMA quick_check` returned `ok`. See
`runs/compose-sdk-teardown-review-b1wxw9bj/retained-capture.json`.

The ordinary operator run in `runs/acceptance-compose-8252b630b5f0/` passed
Drive, Capture, Replay and restart after SDK loss. It measured 12.88 cm of
forward Gazebo travel and acknowledged Stop. Its healthy shutdown found
no stale socket to reclaim.

The supported command recovered the already-stopped baseline directory
and left its evidence intact. A second call found no socket and succeeded.
Both checks are recorded beside the baseline browser report.

Fleet `sdk-loss` passed in `runs/acceptance-fleet-36355f0521fc/`. Admin
Stop retained the maintenance hold without an SDK zero receipt. Admin
Start restored Bravo, confirmed zero and enabled explicit Drive. The
browser measured motion and acknowledged Stop after recovery. All three
simulator teardown commands returned success.

The native `--sdk-loss-only` run in `runs/lifecycle-scout-1c46f73909/`
also passed while using the same reclaim helper. It removed the crashed
SDK socket and preserved the Capture through restart. The inventory in
`runs/compose-sdk-teardown-review-b1wxw9bj/verification.json` found no
remaining test containers, networks, image tags, volumes, sockets or TCP
listeners.
