# Room diagnosis and improvement plan

The operator asks whether the previous failed room instruction, invalid
motion and manual comparison can be improved. Preserve the original failures
in runs/room-signal-UK0cyYhU. Use fresh and isolated simulator, data, GPU,
and UI processes for any motion. The live 18087 and 18091 trials are reserved.

## Independent corrections and diagnostics

1. Verify all archived frame digests, commands, pose provenance, configuration,
   and the retained failure before any change. Check actual joystick thresholds
   against the backed up kit Python and the active entry point. Record cases
   where the model path and the joystick input differ.
2. Audit the two actual NavGrids. For each marker independently measure cell
   status, membership in the indicated free/unknown boundary, connectivity to
   the mapped camera through 4-neighbor free cells and obstacle inflation.
   Report estimates and the source's limits separately. No command may be
   inferred from a disconnected marker or supplied Gazebo truth. Review real
   upstream approaches before proposing a method.
3. In Memory / 3D World scope the readout to the actual depth-valid pixels
   of one rendered view, with no claim of room completion. Keep current map
   identity. In Missions / Waypoints distinguish a rejected control from a
   failed capture and show its code. Existing successful capture results and
   control failures must remain inspectable. The status view must update even
   during a slow backend health check. No stale response may overwrite a
   newer stop, switched task or newer operation. Simulate UI timing failures
   on the disposable host. Inspect desktop and small phone layouts.
4. Use real, isolated Scout in Chromium to capture the operator flow, compare
   a manual session with the VLA query, retain proposed, submitted, actual
   accepted motion and measured body positions separately. Verify zero
   release, Stop during inference and final disarm. Verify the operator's
   limits and explicit failures, including blocked worker or unavailable map.
   No real PuppyPi, local GPU or automatic movement in an operator session.
   Stop all trial services and verify exact identities, containers and ports.

## Method decisions

Keep navigation policy, actuation meaning, control deadlines and autonomous
exploration untouched until a method is selected. Explicitly isolated
diagnostics may replay and compare candidate adaptations. A successful
manual move or accepted action cannot qualify a room route.
