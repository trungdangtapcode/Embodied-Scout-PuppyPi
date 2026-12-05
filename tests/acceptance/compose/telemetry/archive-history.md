# Telemetry history during a delayed deletion

Pair Scout and Admin independently on a disposable single-robot Compose
deployment. Use the original Hiwonder SDK and Gazebo camera. Keep Drive
disarmed throughout this journey.

1. In Admin, stop the initial archive, start a replacement, and stop it
   after it retains actual camera samples. Record both archive IDs and a
   retained JPEG digest from the replacement. Live remains active in Scout.
2. In Scout, open the first archive in Telemetry History. Confirm Delete
   for that selected archive and hold only the successful response in
   Chromium after the actual server has committed the deletion. Verify the
   first archive is absent from Scout's live inventory.
3. While the acknowledgement is held, select the second archive from the
   Telemetry picker and wait for its page. Release the first archive's
   acknowledgement. Its row must disappear from the inventory. The second
   archive must stay selected with its export enabled. Download the page
   in Scout and use the original MCAP reader to verify the second archive
   ID and the retained JPEG's source identity and checksum in the file.
4. Pair a second operator browser and use its Sessions panel to delete
   the second archive while the first browser is still reviewing it.
   Bring the viewer to the foreground and wait for its refreshed list.
   The removed archive's page and export action must be unavailable. Scout
   must report the change and show advancing Live on the original stream.
5. Create and stop a third archive through Admin. Attempt Delete from
   Sessions, hold the real permission read, and leave the tab for Signals
   before delivering the response. Check that no confirmation or DELETE
   occurs. Return to Sessions and explicitly delete the same archive.
   Verify the normal return to Live and that the operator never acquired
   motion authority.

Keep the selected IDs, responses, downloaded MCAP and failure screenshot.
Run on localhost without changing the archive quota or seeding records.

The original application failed in `runs/acceptance-matrix-0exsmvb4/`.
Archive A was deleted, the picker showed B, and the late acknowledgement
moved the picker to Live. The first two launcher attempts were interrupted
before a terminal browser observation. The
terminal reproduction in `runs/acceptance-compose-f9f1b60319f3/` includes
the actual delete status, both selected IDs and a screenshot.

The corrected build passed in `runs/acceptance-compose-6a356956e2bf/` with
an independently paired Admin and a 900 × 420 Chromium operator. The
acknowledgement left B selected and did not send another request for B's
records. The browser download contained ten records from B. The original
MCAP reader verified a retained JPEG's checksum. Deleting the selected B
returned to the same advancing Live stream while Drive stayed disarmed.

Archive recovery, collector recovery and the shared-filesystem recording
fault passed alongside this case in `runs/acceptance-matrix-a74jtclm/`.
Fleet module ordering and archive isolation passed in
`runs/acceptance-matrix-_d74im_v/`. The single-robot matrix directory also
contains the cleanup inventory for both suites and the interrupted runs.

## Deletion by a second operator

The baseline in `runs/acceptance-compose-1b0923f156d1/` recorded a
successful deletion from the second browser. The original browser removed
the archive from its picker but still showed History and offered export.

The corrected build passed in `runs/acceptance-compose-28d2fca6c131/`.
The viewing browser returned to advancing Live on the same camera stream
after it received the refreshed archive inventory. It showed the removal
notice and disabled the export action for the removed page. A late
acknowledgement still left a different selected archive open. A separate
deletion from the viewing browser also returned to Live.

The pending-action repeat in `runs/acceptance-compose-adb0f7168a16/`
held a real HTTP 200 session-detail response. After the viewer left
Sessions, releasing the response did not open a confirmation or send
DELETE. Returning and explicitly deleting the same archive succeeded.
The original cross-tab deletion, late acknowledgement and MCAP
checksum checks passed in the same deployment.

```bash
python3 tests/acceptance/matrix.py --suite compose archive-history
```
