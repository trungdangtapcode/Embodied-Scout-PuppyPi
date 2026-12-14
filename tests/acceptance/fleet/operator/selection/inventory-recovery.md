# Recover Fleet inventory after a stalled read

Run Scout and the three Gazebo/SDK targets through the Fleet Compose
launcher. Keep Drive disarmed. Open two Chromium tabs in the same paired
browser context. Hold genuine inventory responses without changing their
JSON, and read host state independently of the affected tab.

1. Pair on Fleet landing while holding the first inventory response.
   Observe the disabled picker, then the timeout and Retry control.
   Retry while the old reply is held. Confirm the real targets appear in
   that document. Release the original reply and select Alpha.
2. With Alpha open, hold the next inventory read. Select Bravo from the
   other tab and confirm the newer selection at the host. Once the old
   read expires, confirm Alpha's last list is visible but unavailable for
   switching. Wait for the regular polling cycle to recover without a
   Retry click, even while the old response remains held.
3. Release the older Alpha inventory and verify that the updated tab still
   reports the selection in the other tab. Choose Charlie. Confirm that
   the browser submits the latest host generation, then receives a fresh
   Charlie camera with Drive disarmed.
4. Open Fleet landing in the peer tab and sign out through Charlie's
   Settings. Confirm the landing page returns to pairing after its next
   real inventory request receives 401.

If the old build stalls indefinitely, preserve the observed timeout
failure before releasing the held response for later test phases.
No step supplies an authored inventory or a synthetic motion result.

```bash
python3 tests/acceptance/matrix.py --suite fleet inventory-recovery
```

## Observed first failure and repair

The original run `runs/acceptance-fleet-cb2ab622d0b0/` held both
genuine inventory reads past the observation deadline. Fleet landing
stayed on an empty disabled picker. The Alpha page kept three options
enabled after Bravo was selected in the peer tab. Neither view showed
timeout feedback or Retry. Releasing the held responses let the older
build resume its polling and complete the remaining actions.
[Original landing screen](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-cb2ab622d0b0/landing-inventory-timeout.png)

Fleet selection now uses the shared snapshot poller with a four-second
deadline. It polls again two seconds after the previous read settles;
Retry starts a new read immediately. The last confirmed list remains
visible during failure but cannot start a switch. A superseded reply
cannot publish into the newer read. A real 401 still ends the paired
view. Inventory recovery and motion authority remain separate.

## Hosted repeat

Chromium passed both stalled-read journeys against the Fleet Compose
stack. On landing, Retry populated the list in the same document while
the first response was held. On Alpha, the three cached options stayed
visible but disabled. Automatic polling recovered after the other tab
selected Bravo, before delivery of the earlier Alpha response. That
response was then released and the next operator action submitted the
host's current generation (2) for Charlie. The Charlie camera displayed
a fresh frame with Drive disarmed. Signing out returned the landing
tab to pairing after a real HTTP 401.
[Browser findings](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-d74561deacc3/inventory-recovery.json)
[Landing timeout screen](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-d74561deacc3/landing-inventory-timeout.png)
[Alpha timeout screen](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-d74561deacc3/selected-inventory-timeout.png)

The first repaired build showed a low-contrast alert on landing. The
final run uses the existing light and dark theme error colors and
passed the full inventory scenario again. The hosted selection race
and Admin lifecycle ordering passed before that color change.
The five test deployments were removed. Docker inventory, management
sockets and the four allocated TCP ports were checked after teardown.
[First repaired build's landing timeout](../../../../../docs/research/2026-12-15-evidence/acceptance/fleet/fleet-8614e1f5760a/landing-inventory-timeout.png)
[Selection race](../../../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-6_avvfxp/matrix.json)
[Admin ordering](../../../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-cm45jphi/matrix.json)
[Cleanup verification](../../../../../docs/research/2026-12-15-evidence/acceptance/matrix/matrix-fg14wzp7/cleanup-verification.json)
