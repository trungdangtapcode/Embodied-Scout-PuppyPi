# Re-pair on the same Scout tab

Use the single-robot Compose launcher with its real Gazebo camera and
Hiwonder SDK. Pair once and share the paired session across two tabs.

1. Reload with the browser's first session request interrupted. The
   host must still recognize the cookie. Retry in the same document
   without entering the code, and confirm Drive stays disarmed.
2. Open Drive disarmed, save a capture through Camera tools, and note
   the frame and recording IDs. Open Console settings on the first tab.
3. Sign out through the second tab. Inspect the first tab as Scout returns
   to pairing. Compare the actual session route with the visible state.
4. Re-pair in the first tab without reloading. The validated Drive
   destination can persist. The old modal and transient saved-capture
   banner must be gone. Confirm the actual host has fresh Gazebo video
   and Drive is disarmed.
5. Open Replay and find the same persisted recording. Read the displayed
   JPEG and compare its digest. No step sends an Arm or nonzero command.

Save the first divergent screen and the authentication, motion and evidence
observations. Keep the code and cookie out of artifacts.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 SCOUT_OPERATOR_PORT=18671 SCOUT_ADMIN_PORT=18672 \
  bash tests/acceptance/compose/run.sh session-boundary
```
