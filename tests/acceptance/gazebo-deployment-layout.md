# Gazebo deployment entry points after separation

Move the owned native session, runtime image and Compose preparation, and
operator host wiring out of the Gazebo CLI. Keep its documented command,
profile validation, image identity, route behavior, port mapping and
cleanup budgets. Keep the original Hiwonder SDK selected on both hosted
paths.

1. With an isolated runtime image tag and evidence root, save the original
   CLI help and generate a real Compose pair from the original CLI.
   Repeat the command after the move. Compare the complete emitted
   `profile.json` and `services.json` after normalizing the private
   directory names. Use the same built runtime and resolved SDK assets.
2. Build and host the actual single-robot Scout Compose deployment. In
   Chromium, pair, open Drive with real camera data, measure signed Gazebo
   travel, stop, use Capture and reopen an original image in Replay.
   Exercise the existing Admin and SDK recovery journey. Check the source
   fingerprint includes the shipped operator host module and confirm teardown.
3. Run the native Scout lifecycle suite using the documented CLI. Exercise
   launcher interruption during SDK startup and live operation, duplicate
   evidence-store ownership, SDK loss, and same-port room switching while
   driving and recording. Verify actual camera, measured pose, persisted
   JPEGs and release of owned Docker resources.
4. Submit the recorded `final-guard-smoke/request.json` from the November 16
   calibration run through `scripts/run_calibration_gazebo.py`. Verify the
   relocated image and container helpers start the real SDK and Gazebo,
   the response retains measured poses and original JPEGs, and the run
   releases its private relay and containers. This checks the migration of
   the runner's dependencies, separate from physical calibration quality.

```bash
python3 tests/acceptance/matrix.py --suite compose operator
uv run --locked --extra dev --extra app python tests/lifecycle/scout_probe.py
```

## Hosted execution on December 5

`runs/gazebo-deployment-layout-tuuvtgPd/` contains both real preparations
against the same Gazebo image and SDK inputs. CLI help matched byte for
byte. Normalizing the private paths and generated container names left
identical profiles, Compose service overlays and SDK manifests.
`parity.json` records their normalized hashes.

The single-robot run `runs/acceptance-compose-d95a66e178fa/` passed the
operator journey. Chromium paired, saw the actual SDK/Gazebo camera,
measured 12.55 cm of signed forward movement and observed Stop ACK.
The journey reopened its capture after a simulator restart and recovered
from original SDK loss. `deployment-fingerprints.json` matches the deployed
files to both relocated modules. Compose teardown passed.

The first native run `runs/lifecycle-scout-806328bc5f/` failed two Replay
checks after successful measured motion and Stop. Its browser assertion
used the API URL as the displayed image `src`. The current Replay view
published the correct source URL separately and decoded its JPEG into a
blob URL. The repeat checks the source attribute and hashes the bytes
of the decoded image against the capture saved before switching or
restarting. Both failures retain their original logs and screenshots.

The repeat `runs/lifecycle-scout-acc28c9980/` passed all ten native
scenarios. Killing the ready launcher released owned resources in 1.48 s.
Killing it during SDK startup released them in 3.41 s. In the room switch
journey, the interrupted recording for A closed with `host_shutdown` and
five samples. B advanced 11.66 cm, then A advanced 13.47 cm after
returning. Both stopped with acknowledgements and Replay rendered the
original capture bytes for each room. `scout-results.json` records zero
remaining owned containers and listeners.

The separate post-run inventory found a stale `vendor-sdk.sock` after
each real SDK kill, even though both containers and the relay listener
were gone. `verification-before-socket-repair.json` records those paths.
The native SDK owner now removes its Unix socket after stopping the
owned container. The focused test first observes the stale path after
the kill, then requires its removal by normal teardown and verifies
that the next session can start. The full suite now reports residual SDK
sockets separately from containers and TCP listeners.

The focused repeat `runs/lifecycle-scout-0a0013b767/` passed both capture
and error recovery. It observed the stale socket after the real SDK
crash, then verified its removal by normal teardown. Capture was still
readable after restart. The final scoped inventory in
`runs/gazebo-deployment-layout-tuuvtgPd/verification.json` recorded no
remaining containers, networks, images, volumes, sockets or listeners.

The recorded calibration input also ran through the relocated helper.
Both trials returned poses from the actual Gazebo model-state API and
six original JPEGs. Its response and resource receipt are under
`runs/gazebo-deployment-layout-tuuvtgPd/calibration/`.
