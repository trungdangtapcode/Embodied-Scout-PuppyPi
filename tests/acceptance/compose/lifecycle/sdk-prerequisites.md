# Launch with missing or changed SDK inputs

Use a disposable checkout and the original Hiwonder SDK profile. Choose
unused loopback ports and retain the launcher's teardown receipt. Keep
the authorized source and QEMU inputs in the local setup.

1. Withhold the original board source from this checkout. Launch the
   Single-robot, Fleet and native tracking charters through their public
   matrix entry points. Check that they fail before building a browser or
   container image or starting a service. Read the actual error and verify
   that it names the missing file and how to provision it.
2. Restore the original bytes, then change only the local copy of the
   driver. Verify that launch stops at the digest check before executing the
   changed code. Restore the matching driver and withhold the QEMU executable.
   Verify that launch reports the missing userspace and the setup command.
   Repeat with the correct QEMU bytes and no execute permission, and with
   the Python dependency directory withheld.
3. Restore the original inputs. Repeat each public entry point with its
   normal operator browser journey. Verify that the real SDK and Gazebo
   run, the journeys reach their observable outcomes, and each launcher
   cleans up its owned resources.

Record the first failing path, the matrix, deployment fingerprints and
launch/teardown receipts. A missing or modified input leaves these
scenarios failed before browser execution.

## Hosted result

`runs/sdk-launch-acceptance-Hp0mEmsY/rejected-launches.json` records nine
actual rejected launches. Withholding the board source stopped the
Single-robot, Fleet, native and private Engine entry points before
build. The separate driver, QEMU and Python dependency cases reached
their matching diagnostics. The launchers recorded failure and
successful teardown for all nine.

After the original inputs were restored, `camera-replacement` and
`engine-restart` passed in `acceptance-matrix-1rtb4als/` under the
disposable checkout. The separate native `tracking-source-clock` run
passed in `runs/acceptance-matrix-c9fn70n0/`. Its browser exercised the
real Gazebo camera and saved a new capture after recovery. The first
Fleet attempt passed SDK preflight and then exposed the
[long management-socket pathname](../../fleet/admin/admin-ordering.md#work-from-a-deeply-nested-checkout).
After that repair, `admin-ordering` and `checklists` passed from the
same checkout. The consolidated receipt records all five browser
results and the final scan of containers, networks, image tags,
management sockets and listeners. That scan found no test-owned resources.
[Verification receipt](../../../../docs/research/2026-12-15-evidence/acceptance/fleet/sdk-launch-acceptance-Hp0mEmsY/verification.json)
